"""Run verification sequentially and keep detailed output in per-run logs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
LOG_ROOT = ROOT / "build-verification" / "checks"
TAIL_BYTES = 3000
UI_CASES = (
    "png", "image", "image_selection", "activity", "cancellation", "home", "merge",
    "merge_cards", "file_drop", "drag_performance", "split", "page_tools", "order",
    "page_numbers", "watermark", "editor", "rotate", "resources", "selector",
    "page_gestures", "workbench",
)


def steps_for(unit_only, ui_cases):
    if ui_cases is None:
        steps = [
            ("diagrams", ["scripts/update_diagrams.py", "--check"]),
            ("low-spec", ["scripts/check_low_spec.py"]),
            ("unit", ["-m", "unittest", "discover", "-s", "tests/unit", "-v"]),
        ]
        ui_cases = () if unit_only else UI_CASES
    else:
        steps = []
    steps.extend((f"ui-{case}", [f"tests/ui/verify_{case}.py"]) for case in ui_cases)
    return steps


def log_tail(path):
    with path.open("rb") as log:
        size = log.seek(0, os.SEEK_END)
        log.seek(max(0, size - TAIL_BYTES))
        return log.read(TAIL_BYTES).decode("utf-8", errors="replace").replace("\r\n", "\n").strip()


def run_checks(steps, run_dir):
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "PDF_LOVER_TEST_OUTPUT": str(run_dir / "artifacts"),
    }
    if sys.platform == "win32":
        # Match resolved source paths even when Windows supplies a short TEMP path.
        env["TEMP"] = env["TMP"] = str(Path(tempfile.gettempdir()).resolve())
    started = time.monotonic()
    results = []
    print(f"Running {len(steps)} checks. Logs: {run_dir}", flush=True)
    for index, (name, args) in enumerate(steps, 1):
        log = run_dir / f"{index:02d}-{name}.log"
        step_started = time.monotonic()
        with log.open("wb") as output:
            result = subprocess.run(
                [sys.executable, "-u", *args], cwd=ROOT, env=env,
                stdout=output, stderr=subprocess.STDOUT,
            )
        results.append({
            "name": name, "exit_code": result.returncode, "log": log.name,
            "seconds": round(time.monotonic() - step_started, 2),
        })
        if result.returncode:
            break
    passed = results[-1]["exit_code"] == 0
    duration = round(time.monotonic() - started, 2)
    report = {
        "passed": passed, "seconds": duration, "planned_checks": len(steps), "checks": results,
    }
    summary = run_dir / "summary.json"
    summary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if passed:
        print(f"PASS {len(results)}/{len(steps)} checks in {duration:.2f}s. {summary.name}")
        return 0
    failed = results[-1]
    print(f"FAIL {failed['name']} (exit {failed['exit_code']}). Log: {failed['log']}", flush=True)
    tail = log_tail(log)
    if tail:
        print(tail)
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--unit-only", action="store_true", help="run repository guards and unit tests")
    mode.add_argument(
        "--ui", nargs="+", choices=UI_CASES, metavar="CASE",
        help="run named native checks only, for example --ui editor rotate",
    )
    args = parser.parse_args()
    if not args.unit_only and sys.platform != "win32":
        parser.error("Native UI checks require Windows; use --unit-only elsewhere.")
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=LOG_ROOT))
    return run_checks(steps_for(args.unit_only, args.ui), run_dir)


if __name__ == "__main__":
    sys.exit(main())
