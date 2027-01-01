# Deployment

## Windows development build

1. On Windows x64, install Python 3.12 and uv, then run
   `uv sync --locked --extra dev --extra build`.
2. Run `./scripts/install-ffmpeg.ps1` to stage the pinned tools.
3. Run `uv run --locked --extra build pyinstaller --clean --noconfirm packaging/zap-radio.spec`.
4. With `QT_QPA_PLATFORM=offscreen` and `QT_QUICK_BACKEND=software` in the
   environment, invoke `dist/ZAP Radio/ZAP Radio.exe --smoke-test` and check exit
   code 0. Use the CI workflow's PowerShell recipe for the console-free build.
5. Open the full bundle interactively for visual review. Retain the output folder
   together with its internal libraries. The preview is development-only.

## Pilot and operator workstation

Target Windows 10 version 1809 or later or Windows 11 on x64. The Inno Setup
package installs for the current account under
`%LOCALAPPDATA%\Programs\ZAP Radio` by default. Configuration and diagnostics
live under `%LOCALAPPDATA%\ZAP Radio`. The package embeds Python, Qt, both
FFmpeg runtimes and notices. Starting with installer 0.1.0.15 the target
system must provide Microsoft Visual C++ Redistributable v14 x64 version
14.44.35211.0 or later. Install it separately from Microsoft if prompted.
After this prerequisite is installed, app installation and operation can
be offline. [Microsoft download](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)

Only the operator can opt into per-user startup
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


## Windows tool execution incident

The operator reported Windows Security blocking FFmpeg and FFprobe in an
independent validation installation. Record the installer version and
SHA-256 before classifying it. The 0.1.0.10 baseline and the 0.1.0.12 review source both pin the legacy
archive. The exact affected binary version and blocking mechanism are pending. CI and historical M5.5 evidence are tracked separately.
[Incident #54](https://github.com/janjedrzejak/ZAP-Radio/issues/54)

On the affected machine, retain the protection notification and timestamp,
the installer origin and SHA-256, Windows version/build, account type and
Smart App Control state. Use read-only PowerShell `Get-FileHash` and
`Get-AuthenticodeSignature` on the installer, app, and both installed tools
when available. Match the timestamp and path against Windows Security
Protection History, Microsoft-Windows-Windows Defender/Operational
(detection 1116, action 1117), Microsoft-Windows-CodeIntegrity/Operational
(including enforced policy event 3077 and signature details 3089), and
Microsoft-Windows-AppLocker/EXE and DLL (enforced block 8004). Record any
SmartScreen dialog and whether it appeared on the installer or a child process.
Collect IDs and file hashes without publishing personal paths or logs. Compare
the Windows evidence with the local app diagnostic code and native status.
Use the site's existing security configuration for this test.

If Defender identifies a specific detection that the verified sample and
Microsoft triage indicate may be incorrect, obtain permission to transmit
the exact sample and submit the hash, detection name and context to
Microsoft Security Intelligence. Track the case ID and decision in #54.
A code integrity or Smart App Control block needs its own assessment and
may require a trusted signing identity or an organization-approved policy.
[Microsoft sample submission](https://www.microsoft.com/wdsi/filesubmission)

The unsigned validation installer is for controlled testing. The FFmpeg
provider lists Windows 10 22H2 as its minimum supported baseline. The
older Windows versions accepted by the installer need separate validation.
Its month-end FFmpeg archive is kept upstream for two years. Preserve the
verified archive with authorized build inputs for later offline rebuilds.
[Upstream retention and platform support](https://github.com/FFmpeg-Builds/FFmpeg-Builds/blob/f9657781b2b015692f7de1cbb54cb5a8301eb323/README.md)
 On clean Windows
11 and again on the independent operator workstation, verify the delivered
hash, keep security controls active and use a standard account. Disconnect
network access after securely transferring the candidate and retained older
installer. Rehearse fresh install, launch, import and normalized-cache
creation, then run upgrade, rollback and uninstall with a synthetic profile.
Record the Windows build, security states, versions, hashes, diagnostic and
results. Installer version 0.1.0.13 is based on integrated M5.5. The 0.1.0.12
candidate documented in open PR #52 uses a later SQLite schema. Use the actual
installed version to select the acceptance and rollback procedure before
any upgrade on that workstation.
[Installer commands and test evidence](../installer/README.md)
