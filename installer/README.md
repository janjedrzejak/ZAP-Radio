# Windows x64 installer

Build from the checkout on Windows x64 with the locked Python and uv
environment. Stage the pinned FFmpeg tools and build the PyInstaller
one-folder payload before invoking Inno Setup.

```powershell
uv sync --locked --extra dev --extra build
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\install-ffmpeg.ps1
uv run --locked pyinstaller --clean --noconfirm packaging/zap-radio.spec
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\installer\build.ps1
```

The last step uses Inno Setup 6.4.3 from a SHA-256 verified official download.
It stages the runtime licenses from pinned upstream files. The initial
build requires network access to acquire those inputs. With the locked
environment and staging directories populated, compiling the installer
can run offline. The installer embeds the complete runtime. It does all
installation work locally and registers the product for the current user.

The output is `dist/installer/ZAP-Radio-0.1.0.10-x64.exe` and an adjacent
`.sha256` file. The installed `SHA256SUMS.txt` describes the application
payload. The `licenses` directory includes build flags for the two separate
FFmpeg builds and the source and notice index. The installed
`_internal/zap_radio` directory contains the ZAP Radio MIT license and
branding notice.

[Build provenance and third-party notices](THIRD_PARTY_NOTICES.md) ·
[Deployment and rollback](../docs/DEPLOYMENT.md)

## Rehearse on Windows

Compile two rehearsal versions. They use a separate product ID,
startup entry and Start menu shortcut. The test uses an installation
path with spaces, a synthetic profile and the app's temporary smoke profile.
File replacement, the running-application mutex, uninstall and rollback
are tested without operator data.

```powershell
# Use a retained 0.1.0.9 rehearsal package for a baseline upgrade.
./installer/build.ps1 -Version '0.1.0.10' -Rehearsal
./installer/rehearse.ps1 -PriorInstaller 'dist/installer/ZAP-Radio-Rehearsal-0.1.0.9-x64.exe' -CandidateInstaller 'dist/installer/ZAP-Radio-Rehearsal-0.1.0.10-x64.exe'
```
