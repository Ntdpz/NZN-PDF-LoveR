"""Regression checks for release routing and the pre-install integrity gate."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pdf_lover.platform import updates


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.base = "PDF_LoveR_2.10.0"
        self.prefix = f"https://github.com/{updates.REPO}/releases/download/v2.10.0/"
        self.release = {
            "tag_name": "v2.10.0",
            "assets": [
                {"name": name, "browser_download_url": self.prefix + name}
                for name in (
                    self.base + ".exe", self.base + "_Setup.exe",
                    self.base + "_Portable.zip", "SHA256SUMS.txt",
                )
            ],
        }

    def test_release_routes_by_distribution_and_numeric_version(self):
        for kind, suffix in (("exe", ".exe"), ("zip", "_Portable.zip"), ("installer", "_Setup.exe")):
            with self.subTest(kind=kind):
                update = updates.select_update(self.release, kind, current="2.9.0")
                self.assertEqual(update.url, self.prefix + self.base + suffix)
                self.assertIsNone(updates.select_update(self.release, kind, current="2.10.0"))
                self.assertIsNone(updates.select_update(self.release, kind, current="2.11.0"))

    def test_missing_expected_asset_has_no_fallback(self):
        self.release["assets"].pop(1)
        with self.assertRaisesRegex(ValueError, "_Setup.exe"):
            updates.select_update(self.release, "installer")

    def test_portable_and_installer_detection(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            exe = root / "renamed.exe"
            bundle = root / "_internal"
            self.assertEqual(updates.distribution(exe, root / "_MEI123"), "exe")
            self.assertEqual(updates.distribution(exe, bundle), "zip")
            (root / "PDF_LoveR.install.ini").touch()
            self.assertEqual(updates.distribution(exe, bundle), "installer")

    def test_download_rejects_tampering_and_reads_bom(self):
        update = updates.select_update(self.release, "exe")
        expected = b"official asset"
        manifest = f"\ufeff{sha256(expected).hexdigest().upper()}  {update.asset}\r\n".encode()
        with TemporaryDirectory() as directory:
            target = Path(directory) / "download.exe"
            with patch.object(updates, "open_url", side_effect=[BytesIO(manifest), BytesIO(expected)]):
                updates.download(update, target)
                self.assertEqual(target.read_bytes(), expected)
            with patch.object(updates, "open_url", side_effect=[BytesIO(manifest), BytesIO(b"tampered")]):
                with self.assertRaisesRegex(ValueError, "SHA-256 verification failed"):
                    updates.download(update, target.with_name("bad.exe"))

    def test_zip_path_cannot_escape_staging(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "portable.zip"
            with ZipFile(archive, "w") as zip_file:
                zip_file.writestr(self.base + "/../escape.exe", b"bad")
            with self.assertRaisesRegex(ValueError, "Unexpected path"):
                updates.unpack_portable(archive, root / "staging", self.base)
            self.assertFalse((root / "staging" / "escape.exe").exists())
