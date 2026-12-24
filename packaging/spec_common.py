"""Shared PyInstaller configuration for both supported Windows builds."""
from importlib.metadata import distribution
import runpy
from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_data_files
from pdf_lover.features.registry import PAGE_FACTORIES

ROOT = Path(__file__).resolve().parents[1]
APP_NAME = runpy.run_path(str(ROOT / "pdf_lover/version.py"))["APP_FILE_NAME"]
ICON = str(ROOT / "pdf_lover/assets/pdf_to_png.ico")
VERSION_INFO = str(ROOT / "packaging/version_info.txt")


def license_data():
    """Bundle notices from the same installed packages as the executables."""
    notices = [(str(ROOT / filename), "licenses") for filename in ("LICENSE", "THIRD_PARTY_NOTICES.md")]
    notices.extend((str(path), "licenses") for path in sorted((ROOT / "packaging/licenses").glob("*.txt")))
    notices.append((str(Path(sys.base_prefix) / "LICENSE.txt"), "licenses/Python"))
    notices.append((str(ROOT / "pdf_lover/assets/fonts/OFL.txt"), "licenses/NotoSansThai"))
    for name in ("PyMuPDF", "Pillow", "customtkinter", "tkinterdnd2", "darkdetect", "packaging", "pyinstaller"):
        package = distribution(name)
        for path in package.files or ():
            if (path.parts[0].endswith(".dist-info")
                    and path.name.lower().startswith(("license", "copying", "notice"))):
                notices.append((str(package.locate_file(path)), f"licenses/{name}"))
    return notices


def analysis_options():
    return dict(
        scripts=[str(ROOT / "main.py")],
        pathex=[str(ROOT)],
        binaries=[],
        datas=collect_data_files("customtkinter")
              + collect_data_files("tkinterdnd2", excludes=["tkdnd/linux-*/**", "tkdnd/osx-*/**"])
              + [(ICON, "pdf_lover/assets"), (str(ROOT / "pdf_lover/assets/fonts"), "pdf_lover/assets/fonts")]
              + [(str(ROOT / "pdf_lover/platform/apply_update.ps1"), "pdf_lover/platform")]
              + license_data(),
        # The registry defers imports at runtime; explicitly bundle every ready page.
        hiddenimports=[factory.module for factory in PAGE_FACTORIES.values()],
        hookspath=[], hooksconfig={}, runtime_hooks=[],
        excludes=["numpy", "pandas", "scipy", "pytest", "IPython", "matplotlib"],
        noarchive=False, optimize=0,
    )
