//! Source verification for PDF LoveR, with bounded console output.
use std::env;
use std::ffi::OsString;
use std::fs::{self, File};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::process::{self, Command, ExitCode};
use std::time::{Instant, SystemTime, UNIX_EPOCH};

#[cfg(test)]
#[path = "check_tests.rs"]
mod tests;

const TAIL_BYTES: u64 = 3000;
const UI_CASES: &[&str] = &[
    "png",
    "image",
    "image_selection",
    "activity",
    "cancellation",
    "home",
    "merge",
    "merge_cards",
    "file_drop",
    "drag_performance",
    "split",
    "page_tools",
    "order",
    "page_numbers",
    "watermark",
    "editor",
    "rotate",
    "resources",
    "selector",
    "page_gestures",
    "workbench",
];
const USAGE: &str = "\
Usage: pdf-lover-check [--python PATH] [--unit-only | --ui CASE ...]
  --python PATH  Interpreter for the Python suites (default: PDF_LOVER_PYTHON or python)
  --unit-only    Run repository guards and engine unit tests
  --ui CASE ...  Run selected Windows UI checks only, for example --ui editor rotate
  --help         Show usage and available UI cases";

#[derive(Debug, PartialEq, Eq)]
enum Mode {
    Full,
    UnitOnly,
    Ui(Vec<String>),
}

struct Options {
    python: OsString,
    mode: Mode,
}

fn parse_args(args: impl IntoIterator<Item = OsString>) -> Result<Option<Options>, String> {
    let mut args = args.into_iter().peekable();
    let mut mode = Mode::Full;
    let mut python = None;
    while let Some(arg) = args.next() {
        match arg.to_str() {
            Some("--help" | "-h") => return Ok(None),
            Some("--python") if python.is_none() => {
                let path = args.next().filter(|p| !p.is_empty() && !is_option(p));
                python = Some(path.ok_or("--python requires an interpreter path")?);
            }
            Some("--unit-only") if mode == Mode::Full => mode = Mode::UnitOnly,
            Some("--ui") if mode == Mode::Full => {
                let mut cases = Vec::new();
                while let Some(case) = args.next_if(|value| !is_option(value)) {
                    let case = case.to_string_lossy();
                    if !UI_CASES.contains(&case.as_ref()) {
                        return Err(format!("Unknown UI case: {case}"));
                    }
                    cases.push(case.into_owned());
                }
                if cases.is_empty() {
                    return Err("--ui requires at least one case".into());
                }
                mode = Mode::Ui(cases);
            }
            _ => {
                return Err(format!(
                    "Unexpected or repeated option: {}",
                    arg.to_string_lossy()
                ))
            }
        }
    }
    let python = python
        .or_else(|| env::var_os("PDF_LOVER_PYTHON").filter(|p| !p.is_empty()))
        .unwrap_or_else(|| "python".into());
    Ok(Some(Options { python, mode }))
}

fn is_option(value: &OsString) -> bool {
    value.to_string_lossy().starts_with('-')
}

struct Step {
    name: String,
    args: Vec<String>,
}

impl Step {
    fn new(name: &str, args: &[&str]) -> Self {
        Self {
            name: name.into(),
            args: args.iter().map(|arg| (*arg).into()).collect(),
        }
    }
}

fn steps_for(mode: Mode) -> Vec<Step> {
    let mut steps = if matches!(mode, Mode::Ui(_)) {
        Vec::new()
    } else {
        vec![
            Step::new("diagrams", &["-u", "scripts/update_diagrams.py", "--check"]),
            Step::new("low-spec", &["-u", "scripts/check_low_spec.py"]),
            Step::new(
                "unit",
                &["-u", "-m", "unittest", "discover", "-s", "tests/unit", "-v"],
            ),
        ]
    };
    let ui_cases = match mode {
        Mode::Full => UI_CASES.iter().map(|case| (*case).into()).collect(),
        Mode::UnitOnly => Vec::new(),
        Mode::Ui(cases) => cases,
    };
    steps.extend(ui_cases.into_iter().map(|case| Step {
        name: format!("ui-{case}"),
        args: vec!["-u".into(), format!("tests/ui/verify_{case}.py")],
    }));
    steps
}

fn create_run_dir(parent: &Path) -> io::Result<PathBuf> {
    fs::create_dir_all(parent)?;
    let timestamp = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(io::Error::other)?
        .as_nanos();
    let path = parent.join(format!("{timestamp}-{}", process::id()));
    fs::create_dir(&path)?;
    Ok(path)
}

fn log_tail(path: &Path) -> io::Result<String> {
    let mut log = File::open(path)?;
    let size = log.metadata()?.len();
    log.seek(SeekFrom::Start(size.saturating_sub(TAIL_BYTES)))?;
    let mut bytes = Vec::new();
    log.take(TAIL_BYTES).read_to_end(&mut bytes)?;
    Ok(String::from_utf8_lossy(&bytes)
        .replace("\r\n", "\n")
        .trim()
        .into())
}

struct CheckResult<'a> {
    name: &'a str,
    log: String,
    exit_code: i32,
    seconds: f64,
}

fn check(
    step: &Step,
    python: &Path,
    root: &Path,
    run_dir: &Path,
    index: usize,
) -> io::Result<(String, i32)> {
    let log = format!("{index:02}-{}.log", step.name);
    let mut output = File::create(run_dir.join(&log))?;
    let mut command = Command::new(python);
    command
        .args(&step.args)
        .current_dir(root)
        .env("PYTHONIOENCODING", "utf-8")
        .env("PDF_LOVER_TEST_OUTPUT", run_dir.join("artifacts"))
        .stdout(output.try_clone()?)
        .stderr(output.try_clone()?);
    if cfg!(windows) {
        // Use a consistent long path for Windows fixture names and resolved source paths.
        let temp = run_dir.join("temp");
        fs::create_dir_all(&temp)?;
        command.env("TEMP", &temp).env("TMP", temp);
    }
    let exit_code = match command.status() {
        Ok(status) => status.code().unwrap_or(1),
        Err(error) => {
            writeln!(output, "Could not start {}: {error}", python.display())?;
            1
        }
    };
    Ok((log, exit_code))
}

fn write_summary(
    path: &Path,
    planned: usize,
    seconds: f64,
    results: &[CheckResult<'_>],
    passed: bool,
) -> io::Result<()> {
    // Check and log names contain only the runner's fixed ASCII case names.
    let mut summary = File::create(path)?;
    writeln!(
        summary,
        "{{\n  \"passed\": {passed},\n  \"seconds\": {seconds:.2},\n  \"planned_checks\": {planned},\n  \"checks\": ["
    )?;
    for (i, result) in results.iter().enumerate() {
        let separator = if i + 1 == results.len() { "" } else { "," };
        writeln!(
            summary,
            "    {{\"name\": \"{}\", \"exit_code\": {}, \"log\": \"{}\", \"seconds\": {:.2}}}{separator}",
            result.name, result.exit_code, result.log, result.seconds
        )?;
    }
    writeln!(summary, "  ]\n}}")
}

fn run_checks(
    steps: &[Step],
    python: &Path,
    root: &Path,
    run_dir: &Path,
    mut console: impl Write,
) -> io::Result<bool> {
    let started = Instant::now();
    let mut results = Vec::new();
    writeln!(
        console,
        "Running {} checks. Logs: {}",
        steps.len(),
        run_dir.display()
    )?;
    console.flush()?;
    for (i, step) in steps.iter().enumerate() {
        let step_started = Instant::now();
        let (log, exit_code) = check(step, python, root, run_dir, i + 1)?;
        results.push(CheckResult {
            name: &step.name,
            log,
            exit_code,
            seconds: step_started.elapsed().as_secs_f64(),
        });
        if exit_code != 0 {
            break;
        }
    }
    let failed = results.last().filter(|step| step.exit_code != 0);
    let seconds = started.elapsed().as_secs_f64();
    write_summary(
        &run_dir.join("summary.json"),
        steps.len(),
        seconds,
        &results,
        failed.is_none(),
    )?;
    if let Some(step) = failed {
        writeln!(
            console,
            "FAIL {} (exit {}). Log: {}",
            step.name, step.exit_code, step.log
        )?;
        let tail = log_tail(&run_dir.join(&step.log))?;
        if !tail.is_empty() {
            writeln!(console, "{tail}")?;
        }
    } else {
        writeln!(
            console,
            "PASS {}/{} checks in {seconds:.2}s. summary.json",
            results.len(),
            steps.len()
        )?;
    }
    Ok(failed.is_none())
}

fn run(options: Options) -> io::Result<bool> {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let mut python = PathBuf::from(options.python);
    if python.is_relative() && python.components().count() > 1 {
        python = env::current_dir()?.join(python);
    }
    let run_dir = create_run_dir(&root.join("build-verification/checks"))?;
    run_checks(
        &steps_for(options.mode),
        &python,
        root,
        &run_dir,
        io::stdout().lock(),
    )
}

fn main() -> ExitCode {
    let options = match parse_args(env::args_os().skip(1)) {
        Ok(Some(options)) => options,
        Ok(None) => {
            println!("{USAGE}\nUI cases: {}", UI_CASES.join(", "));
            return ExitCode::SUCCESS;
        }
        Err(message) => {
            eprintln!("{message}\n{USAGE}");
            return ExitCode::from(2);
        }
    };
    if !cfg!(windows) && options.mode != Mode::UnitOnly {
        eprintln!("Native UI checks require Windows. Use --unit-only elsewhere.");
        return ExitCode::from(2);
    }
    match run(options) {
        Ok(true) => ExitCode::SUCCESS,
        Ok(false) => ExitCode::FAILURE,
        Err(error) => {
            eprintln!("Could not run verification: {error}");
            ExitCode::FAILURE
        }
    }
}
