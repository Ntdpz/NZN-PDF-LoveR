"""Discover and stage Windows updates from the official GitHub release."""
from dataclasses import dataclass
from hashlib import sha256
import json
import ntpath
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZipFile

from pdf_lover.version import VERSION

REPO = "Ntdpz/NZN-PDF-LoveR"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
VERSION_PATTERN = r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}"
METADATA_LIMIT = 1024 * 1024
DOWNLOAD_LIMIT = 1024 * 1024 * 1024
WINDOWS_RESERVED = ntpath.isreserved if hasattr(ntpath, "isreserved") else lambda name: PureWindowsPath(name).is_reserved()
SUFFIXES = {"installer": "_Setup.exe", "zip": "_Portable.zip", "exe": ".exe"}


@dataclass(frozen=True)
class Update:
    version: str
    kind: str
    asset: str
    url: str
    checksums_url: str


def distribution(executable, bundle):
    if bundle != executable.parent / "_internal":
        return "exe"
    if (executable.parent / "PDF_LoveR.install.ini").is_file():
        return "installer"
    return "zip"


def current_distribution():
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return None
    return distribution(Path(sys.executable).resolve(), Path(sys._MEIPASS).resolve())


def version_key(version):
    if not re.fullmatch(VERSION_PATTERN, version):
        raise ValueError("Invalid release version")
    return tuple(map(int, version.split(".")))


def select_update(release, kind, current=VERSION):
    if release.get("draft") or release.get("prerelease"):
        return None
    tag = release["tag_name"]
    if not tag.startswith("v"):
        raise ValueError("Invalid release tag")
    version = tag[1:]
    if version_key(version) <= version_key(current):
        return None
    base = f"PDF_LoveR_{version}"
    asset = base + SUFFIXES[kind]
    prefix = f"https://github.com/{REPO}/releases/download/{quote(tag, safe='')}/"
    for name in (asset, "SHA256SUMS.txt"):
        matches = [entry for entry in release["assets"] if entry["name"] == name]
        if len(matches) != 1 or matches[0].get("browser_download_url") != prefix + name:
            raise ValueError(f"Missing or invalid release asset: {name}")
    return Update(version, kind, asset, prefix + asset, prefix + "SHA256SUMS.txt")


def open_url(url):
    return urlopen(Request(url, headers={"User-Agent": "PDF-LoveR-Updater"}), timeout=30)


def read_metadata(url):
    with open_url(url) as response:
        result = response.read(METADATA_LIMIT + 1)
    if len(result) > METADATA_LIMIT:
        raise ValueError("Release metadata is too large")
    return result


def check(kind):
    return select_update(json.loads(read_metadata(LATEST)), kind)


def expected_hash(content, asset):
    matches = []
    for line in content.decode("utf-8-sig").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})[ \t]+\*?(.+)", line)
        if match and match[2] == asset:
            matches.append(match[1].lower())
    if len(matches) != 1:
        raise ValueError(f"Missing or duplicate SHA-256 for {asset}")
    return matches[0]


def download(update, target):
    expected = expected_hash(read_metadata(update.checksums_url), update.asset)
    digest = sha256()
    size = 0
    with open_url(update.url) as response, target.open("xb") as output:
        while chunk := response.read(256 * 1024):
            size += len(chunk)
            if size > DOWNLOAD_LIMIT:
                raise ValueError("Update download is too large")
            digest.update(chunk)
            output.write(chunk)
    if digest.hexdigest() != expected:
        raise ValueError("SHA-256 verification failed")


def unpack_portable(archive, staging, base):
    with ZipFile(archive) as package:
        entries = package.infolist()
        if sum(entry.file_size for entry in entries) > DOWNLOAD_LIMIT:
            raise ValueError("Portable package is too large")
        for entry in entries:
            parts = entry.filename.rstrip("/").split("/")
            if parts[0] != base or any(
                part in ("", ".", "..") or part.endswith((".", " "))
                or any(char in part for char in '\\:<>"|?*')
                or WINDOWS_RESERVED(part)
                for part in parts
            ):
                raise ValueError("Unexpected path in portable package")
            destination = staging.joinpath(*parts)
            if entry.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with package.open(entry) as source, destination.open("xb") as target:
                    shutil.copyfileobj(source, target)
    if not (staging / base / (base + ".exe")).is_file() or not (staging / base / "_internal").is_dir():
        raise ValueError("Incomplete portable package")
    return staging / base


def stage(update):
    executable = Path(sys.executable).resolve()
    if current_distribution() != update.kind:
        raise ValueError("Update does not match the current distribution")
    staging = Path(tempfile.mkdtemp(prefix="pdf-lover-update-"))
    try:
        asset = staging / update.asset
        download(update, asset)
        base = f"PDF_LoveR_{update.version}"
        payload = unpack_portable(asset, staging, base) if update.kind == "zip" else asset
        helper = staging / "apply_update.ps1"
        shutil.copyfile(Path(__file__).with_name("apply_update.ps1"), helper)
        (staging / "update.json").write_text(json.dumps({
            "pid": os.getpid(), "executable": str(executable), "payload": str(payload),
            "kind": update.kind, "version": update.version, "new_name": base + ".exe",
        }), encoding="utf-8")
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return staging


def hand_off(staging):
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.Popen(
        [str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(staging / "apply_update.ps1")],
        cwd=staging.parent, creationflags=subprocess.CREATE_NO_WINDOW,
        env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
    )
