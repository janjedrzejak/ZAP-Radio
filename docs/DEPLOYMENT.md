# Deployment

## Windows development build

1. On Windows x64, install Python 3.12 and uv, then run
   `uv sync --locked --extra dev --extra build`.
2. Run `uv run --locked --extra build pyinstaller --clean --noconfirm packaging/zap-radio.spec`.
3. With `QT_QPA_PLATFORM=offscreen` and `QT_QUICK_BACKEND=software` in the
   environment, invoke `dist/ZAP Radio/ZAP Radio.exe --smoke-test` and check exit
   code 0. Use the CI workflow's PowerShell recipe for the console-free build.
4. Open the full bundle interactively for visual review. Retain the output folder
   together with its internal libraries. The preview is development-only.

## Pilot and operator workstation

Target Windows 10 version 1809 or later or Windows 11 on x64. The Inno Setup
package installs for the current account under
`%LOCALAPPDATA%\Programs\ZAP Radio` by default. Configuration and diagnostics
live under `%LOCALAPPDATA%\ZAP Radio`. The package embeds Python, Qt, both
FFmpeg runtimes and notices. Only the operator can opt into per-user startup
from the app. Confirm power, sleep, lid behavior, notification sounds,
output routing and reboot/login workflow with school IT. [Build and rehearsal](../installer/README.md)

Before upgrade, export a verified configuration through System Settings,
record the installed version and retain its verified installer. Choose
**Zakończ ZAP Radio** from the tray, including when its window is hidden.
The installer checks the application mutex and leaves operator data in its
original location. Run the new installer into the same program directory.

For rollback, uninstall the current package and install the verified older
package. M5.5 migrates profiles to SQLite v10. M5 rejects v10 safely.
To return to M5, keep a separate copy of the newer profile, then restore the
verified v9 configuration exported before upgrade on the M5 installation.
Recheck output and STOP before enabling automation.
Standard unattended and interactive uninstall preserve the profile, cache and
diagnostics. Remove data only as a separate deliberate operation after backup.
The uninstall removes the program's startup registration when it points to
that installation. Keep music files outside the program and profile directories.
[Operator guide in Polish](USER_GUIDE_PL.md#kopia-zapasowa-konfiguracji)

## Third-party distribution gate

- **Qt/PySide6/Shiboken.** Review the license of every shipped module and plugin,
  including Qt Quick Controls and Qt Multimedia. Plan LGPL-compatible dynamic
  deployment where available. Provide corresponding sources or qualifying access,
  license and copyright notices, and an effective library replacement path. Inventory
  Qt Multimedia's bundled FFmpeg libraries independently. [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html) · [Qt licensing obligations](https://www.qt.io/licensing/open-source-lgpl-obligations)
- **Separate FFmpeg/FFprobe.** Select an auditable build, capture versions, binary
  hashes, configure flags, exact source and patches. Prefer a build without
  `--enable-gpl` or `--enable-nonfree` if distributing under LGPL. Audit dependent
  codecs and libraries as well as requirements for the actual distribution.
  [FFmpeg compliance guidance](https://ffmpeg.org/legal.html)
- **Python, SQLite, PyInstaller and Inno Setup.** Track corresponding runtime
  licenses and notices, including the PyInstaller bootloader exception. Verify
  Inno Setup terms for the chosen version and project use. Installer compiler
  dependencies and tools that are absent from the shipped output remain build-time
  components. [Python license](https://docs.python.org/3/license.html) · [SQLite copyright](https://www.sqlite.org/copyright.html) · [PyInstaller license](https://pyinstaller.org/en/stable/license.html) · [Inno Setup licensing](https://jrsoftware.org/inno-setup/purchase)
- **Time-zone data.** Include the notices for the pinned Windows `tzdata` wheel
  that supplies Warsaw time-zone rules offline. [tzdata 2026.6](https://pypi.org/project/tzdata/2026.6/)

The installed `licenses` directory and `SHA256SUMS.txt` identify the bundled
runtime. [Windows package components and remaining distribution review](../installer/THIRD_PARTY_NOTICES.md)

Before sharing a production binary, verify the complete corresponding sources
and notices for exact dependency builds, rights for school branding, and the
supported Windows images. Store approved binary artifacts in a restricted
release destination and provide the installer SHA-256 separately.
