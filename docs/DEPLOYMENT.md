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

Target a supported school Windows x64 edition. Install per-user under its application
directory and keep configuration under AppLocalDataLocation (normally
`%LOCALAPPDATA%\ZAP Radio`). The finished installer includes Python, Qt plugins,
the validated FFmpeg/FFprobe pair and license notices. Use the school-approved Windows
account and configure optional autostart only through consent. Confirm power, sleep,
lid behavior, notification sounds, output routing and reboot/login workflow with
school IT. No global setting should be changed by the installer or application.

Before upgrade, export a verified configuration through System Settings, record the
installed version and keep a trusted prior installer. Use the in-application
restore flow to stop output and replace the profile under the instance lock. Keep
user data on standard uninstall. Plan a rollback with a verified backup and an
application version that supports its schema. Newer live schemas require a
separate compatible profile for rollback. Recheck output and STOP before enabling
automation. Leave normalized media outside backup and regenerate it.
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

Before sharing a production binary, review the actual inventory and build hashes,
source access, notices, rights for school branding, and supported Windows versions.
Place large binary artifacts in a private GitHub Release, with published checksums.
