"""Compatibility entry point for the Rust source checker."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    env = {**os.environ, "PDF_LOVER_PYTHON": os.environ.get("PDF_LOVER_PYTHON", sys.executable)}
    try:
        return subprocess.run(
            ["cargo", "run", "--quiet", "--release", "--locked", "--", *sys.argv[1:]],
            cwd=ROOT, env=env,
        ).returncode
    except FileNotFoundError:
        print("Cargo is required. Set up Rust as described in docs/DEVELOPMENT.md.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
