<div align="center">
  <img src="assets/cover.png" alt="PDF LoveR by NZN" width="100%" />

  <br /><br />

  <h1>PDF LoveR</h1>
  <p><strong>English</strong> · <a href="README.th.md">ภาษาไทย</a></p>
  <p><b>A free, open-source Windows app that edits, organizes, and converts PDFs locally.</b></p>

  <p>
    <a href="https://github.com/Ntdpz/NZN-PDF-LoveR/releases/latest">
      <img src="https://img.shields.io/github/v/release/Ntdpz/NZN-PDF-LoveR?style=for-the-badge&amp;label=Version&amp;color=ff6b6b" alt="Latest Version" />
    </a>
    <a href="https://github.com/Ntdpz/NZN-PDF-LoveR/releases">
      <img src="https://img.shields.io/github/downloads/Ntdpz/NZN-PDF-LoveR/total?style=for-the-badge&amp;label=Downloads&amp;color=1dd1a1" alt="Total Downloads" />
    </a>
    <img src="https://img.shields.io/badge/Free-100%25_Open_Source-48dbfb?style=for-the-badge" alt="Free and open source" />
  </p>

  <br />

  <a href="https://github.com/Ntdpz/NZN-PDF-LoveR/releases/latest">
    <img src="assets/btn-download-nzn.png" height="80" alt="Download Latest Version" />
  </a>

  <p>
    <sub>Download the latest version for free · <a href="https://github.com/Ntdpz/NZN-PDF-LoveR/releases">Browse all releases</a></sub>
  </p>
</div>

---

## Screenshots

<div align="center">
  <img src="assets/screen-1.png" width="240" alt="PDF LoveR home screen with search and tool categories" />
  &nbsp;
  <img src="assets/screen-2.png" width="240" alt="Merge PDFs with six files in a reorderable preview grid" />
  &nbsp;
  <img src="assets/screen-3.png" width="240" alt="PDF editor showing text, highlights, and shapes on a sample page" />
</div>

---

## Features

- **Edit and annotate.** Draw, highlight, and add Thai or English text, images, and shapes.
- **Manage pages.** Merge and split PDFs or extract, rotate, and reorder pages using previews.
- **Export images.** Convert selected pages to PNG, JPG, WebP, or TIFF with control over resolution and file size.

PDF tools work offline. Editing and page-management tools save a new PDF and keep the original intact.

---

## Download and install

1. Open the [latest release](https://github.com/Ntdpz/NZN-PDF-LoveR/releases/latest) and expand **Assets**.
2. Choose one of the builds below for 64-bit Windows 10 or 11. Each includes the Python runtime.
3. Follow the steps for your chosen build.

| Download | How to run it |
| --- | --- |
| [Installer EXE](https://github.com/Ntdpz/NZN-PDF-LoveR/releases/download/v1.16.1/PDF_LoveR_1.16.1_Setup.exe) | Run the installer, then launch PDF LoveR from the Start menu. |
| [Standalone Portable EXE](https://github.com/Ntdpz/NZN-PDF-LoveR/releases/download/v1.16.1/PDF_LoveR_1.16.1.exe) | Open the executable. |
| [Portable ZIP](https://github.com/Ntdpz/NZN-PDF-LoveR/releases/download/v1.16.1/PDF_LoveR_1.16.1_Portable.zip) | Extract the ZIP and open the executable. Keep its `_internal` folder beside it. |

On the home screen, browse, search, or filter tools by category. Choose a tool, add your PDFs, and select the pages and output settings you need. Use **Check for updates** on the home screen when running an installed or portable build.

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

OCR and password-protected PDFs are currently unsupported.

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

---

## Feedback and contributions

- For a bug report, include the app version, Windows version, steps to reproduce, and the expected and actual results. Attach a sample PDF only if you can share it publicly. [Open an issue](https://github.com/Ntdpz/NZN-PDF-LoveR/issues).
- For a feature request, describe the PDF task and what gets in the way. [Browse planned work](TASKS.md) or [open an issue](https://github.com/Ntdpz/NZN-PDF-LoveR/issues).
- For a pull request, summarize the change and how you verified it. [Contributor guide](CONTRIBUTING.md).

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

See the [third-party notices](THIRD_PARTY_NOTICES.md) for libraries and components included in the Windows distributions.

---

<div align="center">
  <br />
  <a href="https://github.com/Ntdpz">
    <img src="assets/signature-nzn.png" height="65" alt="Created by NZN" />
  </a>
  <p>
    <b>Developed by NZN</b><br />
    <sub><a href="https://github.com/Ntdpz?tab=repositories">More projects by NZN</a> • Open source (<a href="LICENSE">AGPL-3.0</a>)</sub>
  </p>
</div>
