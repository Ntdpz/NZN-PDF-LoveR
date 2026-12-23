# Development

The Windows distributions include their own runtime. These instructions are for
maintaining the source and producing builds.

## Set up and run

For the native Windows checks, use Python 3.13 with Tcl/Tk 8.6.

```powershell
git clone git@github.com:Ntdpz/PDF_LoveR.git
cd PDF_LoveR
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m pdf_lover
```

`python main.py` and the installed `pdf-lover` command use the same entrypoint.
`requirements.txt` remains an editable-install convenience; runtime dependencies
are declared once in `pyproject.toml`. No API keys or network services are needed
to run the application.

## Find the code

Read [Architecture](ARCHITECTURE.md) for the folder map, ownership and runtime
flow, and [Contributing](../CONTRIBUTING.md) before adding a feature.

- `pdf_lover/app.py`: navigation, shared busy state and event dispatch.
- `pdf_lover/features/`: one folder per tool, containing its page and PDF engine.
- `pdf_lover/ui/`: home, shared controls, icons and theme tokens.
- `pdf_lover/platform/`: Documents lookup and native Explorer drops.
- `pdf_lover/catalog.py` and `features/registry.py`: tool descriptions and executable pages.
- `pdf_lover/diagnostics/`: hidden packaged smoke check.
- `tests/unit/` and `tests/ui/`: engine and native interaction checks.
- `packaging/`: specs, metadata, installer, build and distribution verification.

## Verify source changes

Install the Rust toolchain and Cargo for the source checker. Activate the
project's Python environment for the existing engine and Tk suites.

```powershell
cargo run --quiet --locked --release
cargo run --quiet --locked --release -- --unit-only
cargo run --quiet --locked --release -- --ui editor rotate
cargo test --locked
```

The default runs the diagram and low-spec guards, Python unit tests and Windows
UI checks sequentially. Arguments after Cargo's `--` go to the runner. Select
the interpreter with `--python PATH` or `PDF_LOVER_PYTHON` when needed.
`cargo test --locked` checks the Rust runner. The older `python scripts/check.py`
command forwards to the same Rust binary. Put Poppler's `pdftoppm`, `pdffonts`
and `pdftotext` on PATH for the full suite.

### Work on one tool

Use the same tool ID to open its page and run its primary tests. For example, edit
`pdf_lover/features/merge/page.py` for the UI or `service.py` for PDF output and run:

```powershell
python -m pdf_lover --tool merge
cargo run --quiet --locked --release -- --feature merge
cargo run --quiet --locked --release -- --feature merge --with-ui
```

The direct launch creates the selected page and builds Home on first navigation.
`--feature` runs only the tool's unit module. `--with-ui` adds its primary native
case. Extract and Delete share the page-tools suite. Use `--ui` for extra cases
such as `merge_cards` or `drag_performance`. Run the full suite for shared changes
and release validation. For a Python-only quick check, use
`python -m unittest discover -s tests/unit -p test_pdf_merge.py -v`.

List tool IDs with `python -m pdf_lover --help` and available checks with
`cargo run --quiet --locked --release -- --help`.

Each run prints a short result and writes one log per step and a `summary.json`
under `build-verification/checks/`. It stops at the first failed check,
prints the end of its log and returns a nonzero exit code. Native screenshots
and generated reports are in the run's `artifacts/` directory. Use
`artifact_path()` in `tests/ui/verification_support.py` for new native test
outputs. Direct invocations retain their usual documentation paths.

Individual checks can be run directly:

```powershell
python -m unittest discover -s tests/unit -v
python tests/ui/verify_png.py
python tests/ui/verify_home.py
python tests/ui/verify_merge.py
python tests/ui/verify_merge_cards.py
python tests/ui/verify_file_drop.py
python tests/ui/verify_drag_performance.py
python tests/ui/verify_split.py
python tests/ui/verify_page_tools.py
python tests/ui/verify_rotate.py
python tests/ui/verify_resources.py
python tests/ui/verify_selector.py
```

Fixtures and output use temporary directories. Native checks cover real PNG
conversion, page order, forms, links, annotations, source/output safety, corrupt
files, queue and navigation guards, file drops, desktop scaling and drag load.
Architecture checks protect ready-tool registration and verify that PDF engines
can import without loading Tk. PNG engine checks also preserve existing output
on repeat conversion.

Reviewed reports are kept in `docs/`. UI checks drive Windows TkDnD adapter
callbacks for file drop.

## Build and verify distributions

Install the optional build dependencies and Inno Setup:

```powershell
python -m pip install -e '.[build]'
& .\packaging\build_release.ps1 -InnoCompiler 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
& .\packaging\verify_distribution.ps1
```

Use PowerShell 7 for distribution verification. `packaging/spec_common.py`
provides the shared analysis options; `folder.spec` and `portable.spec` select
folder and standalone packaging. The assets are packaged under `pdf_lover/assets/`.
Both builds package the Windows TkDnD files.

The single EXE extracts its runtime into a temporary directory. The ZIP contains
the runtime alongside the executable. Inno Setup packages the folder build.
The build collects the notices of the installed dependencies and includes
them in each package and `License_Notices.zip`. The 1.15.0 GitHub Release also
provides the PyMuPDF and MuPDF source archives listed in [Third-party notices](../THIRD_PARTY_NOTICES.md).
All final files go into `dist/PDF_LoveR_<VERSION>/`; staging uses `build-release*`
and `build-portable*` separately.

Verification copies the EXE into an isolated Thai-named path, extracts the exact
ZIP and installs into a test directory. Each executable runs without Python in
PATH and performs native file drops, conversion, merging, splitting, extraction, deletion, rotation, ordering and shared thumbnail rendering.
It then uninstalls and verifies that user-created output survives. Local logs
are ignored; sanitized records are kept in `docs/`.

Current record is [distribution-1.15.0.json](distribution-1.15.0.json). This release
was tested on a Windows 11 development host. Installers are unsigned.

## Version and assets

Edit only `pdf_lover/version.py`. Package metadata, UI and Windows filenames read
that source. `prepare_version.py` generates the Windows metadata and Inno
version definitions. Current outputs are `PDF_LoveR_1.15.0.exe`,
`PDF_LoveR_1.15.0_Setup.exe` and `PDF_LoveR_1.15.0_Portable.zip`.

Keep binaries, build tools and local logs outside Git. Recompute hashes when
rebuilding an asset. GitHub Release 1.0.0 remains the older PNG application;
1.13.0 is published with remote-download SHA256 evidence in release-1.13.0.json.

## Responsiveness

The merge page uses one virtualized Canvas, coalesces pointer motion into 16 ms
frames and updates only affected highlights during drag. Thumbnails come from
one lazily started child process; image application pauses during dragging.
Lift and insertion-marker animations follow Windows' reduced-animation setting.
The 100-file load check covers rapid pointer events, edge scrolling, Tk heartbeat,
preview pause/resume and worker cleanup. See
[drag-performance-1.7.0.json](drag-performance-1.7.0.json). Timings describe the
test machine rather than every document or PC.

Split evidence: [split-verification.json](split-verification.json). The suite now has 79 unit tests and thirteen sequential native UI checks.

See [Contributing](../CONTRIBUTING.md) for the low-spec review and staged
evidence guard. Reproduce source memory measurements with
`python scripts/benchmark_resources.py --runs 5 --report <path.json>` and PNG
peak comparison with `python scripts/benchmark_png_memory.py --runs 5 --report <path.json>`.
Review hardware/workload limitations before interpreting results; no physical
4-GiB/HDD PC or Windows 11 machine has been certified by these source checks.

1.11.0 adds `python tests/ui/verify_order.py` and headless permutation/fidelity/safety tests; current verification runs101 unit tests followed by18 native UI checks sequentially. See ORDER.md.

1.12.0 adds `python tests/ui/verify_page_numbers.py` and `python scripts/benchmark_page_numbers.py`. Current suite:108 unit +19 native UI checks, plus packaged8-tool font/preview smoke and isolated install/uninstall. See PAGE_NUMBERS.md and distribution-1.12.0.json.

1.13.0 extends verify_order.py with multi-source edits, atomic inspection cancellation, bounded history, physical920×700 at125%, focus scroll and mixed Poppler fidelity. Suite113 unit +19 native UI. Run python scripts/benchmark_organize.py for a1000-page text import/delete/reverse/cancel/retry audit; no hardware certification.
