# PDF LoveR

<img src="docs/images/nzn-purple-logo.png" alt="NZN owl mascot holding a PDF" width="96" height="96">

PDF LoveR is a free, open-source Windows app for editing, organizing, and converting PDFs. It processes documents locally and works offline.

[Download for Windows](#download-and-use) · [Report a bug or request a feature](https://github.com/Ntdpz/NZN-PDF-LoveR/issues) · [Contribute](CONTRIBUTING.md)

![PDF LoveR home screen with the NZN owl mascot in the header](docs/images/nzn-purple-home.png)

## Download and use

Download a build for 64-bit Windows 10 or 11 from [GitHub Releases](https://github.com/Ntdpz/NZN-PDF-LoveR/releases/latest). The downloads include the Python runtime.

| Download | How to run it |
| --- | --- |
| [Portable EXE](https://github.com/Ntdpz/NZN-PDF-LoveR/releases/download/v1.16.1/PDF_LoveR_1.16.1.exe) | Open the executable. |
| [Portable ZIP](https://github.com/Ntdpz/NZN-PDF-LoveR/releases/download/v1.16.1/PDF_LoveR_1.16.1_Portable.zip) | Extract the archive and open the executable. Keep the `_internal` folder beside it. |
| [Setup EXE](https://github.com/Ntdpz/NZN-PDF-LoveR/releases/download/v1.16.1/PDF_LoveR_1.16.1_Setup.exe) | Run the installer, then launch PDF LoveR from the Start menu. |

On the home screen, browse, search, or filter tools by category. Open a tool, add your PDFs, and choose the pages and output settings you need. Editing and page-management tools save a new PDF so the original stays intact.

## PDF tools

| Tool | What you can do |
| --- | --- |
| [Edit PDF](docs/EDITOR.md) | Draw, highlight, and add Thai or English text, images, and rectangles. |
| [Merge PDFs](docs/MERGE.md) | Combine files and drag their preview cards into order. |
| [Split PDF](docs/SPLIT.md) | Split by individual page, page ranges, or a fixed number of pages. |
| [Extract pages](docs/PAGE_TOOLS.md) | Select pages from previews and save them to a new PDF. |
| [Delete pages](docs/PAGE_TOOLS.md) | Remove selected pages and save the remaining pages. |
| [Rotate pages](docs/ROTATE.md) | Rotate all or selected pages and preview the result. |
| [Organize pages](docs/ORDER.md) | Drag to reorder, insert pages from another PDF, and undo or redo changes. |
| [Add page numbers](docs/PAGE_NUMBERS.md) | Set the starting number, format, and position, with support for Thai numerals. |
| [Add a watermark](docs/WATERMARK.md) | Use text or a PNG or JPG image and adjust its position, angle, and opacity. |
| [Convert PDF to images](docs/IMAGE.md) | Export selected pages as PNG, JPG, WebP, or TIFF and set the DPI, dimensions, or file size limit per image. |

OCR and password-protected PDFs are currently unsupported. Prebuilt downloads are available for 64-bit Windows.

## Run from source

On Windows, install Git and Python 3.13 with Tcl/Tk 8.6. Run the following in PowerShell.

```powershell
git clone https://github.com/Ntdpz/NZN-PDF-LoveR.git
cd NZN-PDF-LoveR
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m pdf_lover
```

The desktop UI uses CustomTkinter, PDF processing uses PyMuPDF, image handling uses Pillow, and Windows file drops use TkDnD. The shared NZN theme lives in [theme.py](pdf_lover/ui/theme.py). See the [development guide](docs/DEVELOPMENT.md) for test prerequisites and Windows packaging, and the [architecture guide](docs/ARCHITECTURE.md) for the project structure.

## Contribute

Bug reports, feature requests, documentation improvements, and patches are welcome.

- For a bug report, include the PDF LoveR version, your Windows version, steps to reproduce, and the expected and actual results. Attach a sample PDF only if you can share it publicly. [Open an issue](https://github.com/Ntdpz/NZN-PDF-LoveR/issues).
- For a feature request, describe the PDF task you want to complete and what gets in the way today. Browse the [task list](TASKS.md) for planned work.
- For a pull request, summarize the change and include your verification results. Follow the [contributor guide](CONTRIBUTING.md) for code, tests, and documentation.

### Verify changes

Install Rust and Cargo and activate the Python environment before running the source checks. The full suite uses TkDnD for native UI checks and requires Poppler tools on PATH. See the [development guide](docs/DEVELOPMENT.md) for setup details.

```powershell
cargo run --quiet --locked --release
cargo run --quiet --locked --release -- --unit-only
cargo run --quiet --locked --release -- --ui editor
```

Results are written to `build-verification/checks/` with a `summary.json` file and test logs. To work on a single tool, you can open it directly and run its focused checks. For example, to work on Merge PDFs, run the following.

```powershell
python -m pdf_lover --tool merge
cargo run --quiet --locked --release -- --feature merge
cargo run --quiet --locked --release -- --feature merge --with-ui
```

## License

PDF LoveR is licensed under the [GNU Affero General Public License v3.0](LICENSE). See the [third-party notices](THIRD_PARTY_NOTICES.md) for libraries and components included in the Windows distributions.
