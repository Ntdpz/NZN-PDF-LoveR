use super::*;

struct Sandbox(PathBuf);

impl Sandbox {
    fn new() -> Self {
        Self(create_run_dir(&env::temp_dir()).unwrap())
    }
}

impl Drop for Sandbox {
    fn drop(&mut self) {
        if let Ok(path) = self.0.canonicalize() {
            let parent = env::temp_dir().canonicalize().unwrap();
            if path.parent() == Some(parent.as_path()) {
                let _ = fs::remove_dir_all(path);
            }
        }
    }
}

fn command(name: &str, script: &str) -> (PathBuf, Step) {
    if cfg!(windows) {
        ("cmd.exe".into(), Step::new(name, &["/D", "/C", script]))
    } else {
        ("sh".into(), Step::new(name, &["-c", script]))
    }
}

#[test]
fn chooses_suite_and_interpreter() {
    let options = parse_args(
        ["--ui", "editor", "rotate", "--python", "py path"]
            .into_iter()
            .map(OsString::from),
    )
    .unwrap()
    .unwrap();
    assert_eq!(options.python, "py path");
    assert_eq!(
        options.mode,
        Mode::Ui(vec!["editor".into(), "rotate".into()])
    );
    assert!(parse_args(["--ui", "unknown"].into_iter().map(OsString::from)).is_err());
    assert!(parse_args(
        ["--unit-only", "--ui", "editor"]
            .into_iter()
            .map(OsString::from)
    )
    .is_err());
    assert_eq!(steps_for(Mode::UnitOnly).len(), 3);
    assert_eq!(steps_for(Mode::Full).len(), 3 + UI_CASES.len());
}

#[test]
fn success_keeps_child_output_off_console() {
    let sandbox = Sandbox::new();
    let (shell, step) = command("example", "echo verbose-child-detail");
    let mut console = Vec::new();
    assert!(run_checks(&[step], &shell, &sandbox.0, &sandbox.0, &mut console).unwrap());
    let console = String::from_utf8(console).unwrap();
    assert_eq!(console.lines().count(), 2);
    assert!(!console.contains("verbose-child-detail"));
    assert!(console.contains("PASS 1/1"));
    assert!(fs::read_to_string(sandbox.0.join("01-example.log"))
        .unwrap()
        .contains("verbose-child-detail"));
    assert!(fs::read_to_string(sandbox.0.join("summary.json"))
        .unwrap()
        .contains("\"passed\": true"));
}

#[test]
fn failure_records_exit_code_and_stops_at_the_failed_step() {
    let sandbox = Sandbox::new();
    let failure = if cfg!(windows) {
        "echo last-error & exit /b 7"
    } else {
        "echo last-error; exit 7"
    };
    let (shell, first) = command("failure", failure);
    let (_, later) = command("unreached", "echo should-not-run");
    let mut console = Vec::new();
    assert!(!run_checks(
        &[first, later],
        &shell,
        &sandbox.0,
        &sandbox.0,
        &mut console
    )
    .unwrap());
    let report = fs::read_to_string(sandbox.0.join("summary.json")).unwrap();
    assert!(report.contains("\"passed\": false"));
    assert!(report.contains("\"planned_checks\": 2"));
    assert!(report.contains("\"exit_code\": 7"));
    assert!(!sandbox.0.join("02-unreached.log").exists());
    assert!(String::from_utf8(console).unwrap().contains("last-error"));
}

#[test]
fn failure_tail_stays_bounded_and_normalizes_newlines() {
    let sandbox = Sandbox::new();
    let log = sandbox.0.join("large.log");
    fs::write(
        &log,
        format!("early-detail\r\n{}\r\nlast-error\r\n", "x".repeat(9000)),
    )
    .unwrap();
    let tail = log_tail(&log).unwrap();
    assert!(tail.len() <= TAIL_BYTES as usize);
    assert!(tail.ends_with("last-error"));
    assert!(!tail.contains('\r'));
    assert!(!tail.contains("early-detail"));
}
