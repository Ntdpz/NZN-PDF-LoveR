# PDF LoveR agent instructions

Follow [CONTRIBUTING.md](CONTRIBUTING.md) for source changes and repository
checks. Publish a GitHub Release only when the user authorizes publication.

## Windows release checklist

1. Use a clean Windows build environment with Python 3.13 / Tcl 8.6, the project dependencies,
   PyInstaller, Cargo, Inno Setup and an authenticated GitHub CLI. Put Poppler's
   `pdffonts`, `pdftoppm` and `pdftotext` on PATH for the UI suite. Identify the
   current public stable release and save its three distributions for upgrade
   verification. Use a separate Windows VM or disposable user profile for
   Installer checks.
2. Set `VERSION` in `pdf_lover/version.py` to the next stable numeric
   `MAJOR.MINOR.PATCH` version. Run `python packaging/prepare_version.py`.
   Confirm package metadata, Home, generated `version.iss` and
   `version_info.txt`, release notes, tag `v<VERSION>` and file names agree.
   Include release notes and regenerate the repository diagram and low-spec
   evidence for the release source.
3. Run `python scripts/check.py` on Windows using the build Python environment.
   Resolve failures before continuing. Run `./packaging/build_release.ps1`
   (pass `-InnoCompiler <ISCC.exe>` if needed), then
   `./packaging/verify_distribution.ps1`. Record sanitized results in `docs/`.
   Verify the Windows file metadata and independently compare
   `Get-FileHash -Algorithm SHA256` with `SHA256SUMS.txt` for the actual upload
   files. Keep the distribution files outside Git.
4. Tag the exact source commit used for the build and push the tag to GitHub
   with `git push origin v<VERSION>`. Create a draft for that tag
   in [Ntdpz/NZN-PDF-LoveR](https://github.com/Ntdpz/NZN-PDF-LoveR/releases).
   Upload these files from `dist/PDF_LoveR_<VERSION>/` with exact casing and names.
   Include notices, corresponding-source assets required by the bundled
   licenses, and the release notes.

   | Distribution | GitHub Release asset |
   | --- | --- |
   | Installer | `PDF_LoveR_<VERSION>_Setup.exe` |
   | Portable ZIP | `PDF_LoveR_<VERSION>_Portable.zip` |
   | Standalone Portable | `PDF_LoveR_<VERSION>.exe` |
   | Checksums | `SHA256SUMS.txt` |

   Use `gh release create v<VERSION> --verify-tag --draft --notes-file <notes>`
   and `gh release upload v<VERSION> <asset paths>`. Check the draft contents,
   then publish as the stable latest release with
   `gh release edit v<VERSION> --draft=false --latest`. The application uses
   GitHub's public `releases/latest` API, so the live check must follow publication.
5. On a clean Windows test system, install/extract/copy each previous
   updater-capable package as a separate case. Include a custom install path,
   a renamed standalone executable, and a user file beside the portable app.
   Open each previous app and click **Check for updates**. Confirm the dialog
   compares the old version with the published version. Verify the requested
   asset URL matches the table via a test proxy or by inspecting the staged
   download in the test profile. Click **Update & restart** and verify the
   restarted app shows the new version from the same install directory or
   original portable executable path. Verify the Installer shortcut works,
   portable user files remain, and another check reports the latest version.
6. Exercise failure cases on disposable copies with a local test fixture
   substituting `pdf_lover.platform.updates.open_url` in the test build to
   serve the release response and assets. Deliberately mismatch a checksum
   and confirm the running app and files are untouched. Serve a portable
   replacement with a valid checksum that fails to start and confirm the
   old EXE and, for ZIP, its old `_internal` directory are restored and reopen.
   Keep fault fixtures off the public release.
7. Record the tag, observed prior/new versions, asset names and per-format
   results. Announce readiness only after the live checks pass. If a check
   fails, report it and remove the candidate from latest visibility by
   selecting the previous stable release. Correct the issue before announcing
   a replacement tag.

The first release with this updater requires a manual upgrade from currently
published builds without **Check for updates**. For that bootstrap release,
exercise all three upgrade paths using a packaged, lower-version copy of the
updater against the live assets and record that test baseline explicitly.
