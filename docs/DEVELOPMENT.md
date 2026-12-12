# Run and build ZAP Radio on Windows

The public repository contains the Python and QML sources, the locked
environment, tests, and Windows packaging scripts. All commands below run
in PowerShell.

## Prerequisites

| Requirement | Purpose |
| --- | --- |
| Windows 10 version 1809 or later or Windows 11, x64, and PowerShell | Validated on a Windows 10 development host and Windows Server 2022 CI. [Qt 6.10 Windows requirements](https://doc.qt.io/qt-6.10/windows.html) |
| Git | Clone the repo and work from `develop` when contributing. [Git for Windows](https://gitforwindows.org/) |
| uv 0.11.26 | The version used by CI. [uv installation](https://docs.astral.sh/uv/getting-started/installation/) |
| Python 3.12.13 | Installed by uv and pinned in [`.python-version`](../.python-version). An existing matching x64 installation also works. |
| Network access for the first setup | Fetch the Python runtime, locked wheels and the verified FFmpeg/FFprobe archive. Installer builds also stage Inno Setup and license files. |
| Windows audio endpoint and local MP3/WAV files | Required to configure actual playback. Startup and automated tests can use temporary profiles and synthetic data. |

Check that Git and uv are on your PATH:

```powershell
git --version
uv --version
```

## Clone and start

```powershell
git clone https://github.com/janjedrzejak/ZAP-Radio.git
Set-Location ZAP-Radio
uv python install 3.12.13 --no-bin
uv sync --locked
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\install-ffmpeg.ps1
uv run --locked python -m zap_radio
```

The default checkout is `main`. To contribute, branch from `develop`
before making changes. uv creates `.venv` using the pinned environment
from `uv.lock`. The FFmpeg script installs the checked archive in
`.local\ffmpeg` without changing the Windows PATH.

A fresh profile opens the Polish dashboard with automation disabled and
MUTE engaged. Follow the [operator guide](USER_GUIDE_PL.md) to set up
playback. Close with **Zakończ ZAP Radio** to end the application session.
Closing or minimizing to the tray can leave ZAP Radio running.

## Run the validation checks

```powershell
uv sync --locked --extra dev --extra build
uv lock --check
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pyside6-qmllint --max-warnings 0 (Get-ChildItem src/zap_radio/ui/qml/*.qml).FullName

$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QUICK_BACKEND = 'software'
$env:ZAP_RADIO_REQUIRE_FFMPEG = '1'
uv run --locked --extra dev pytest
uv run --locked python -m zap_radio --smoke-test
```

The pinned tools are required for the full suite. The smoke command uses a
temporary profile and exits with code 0 on success. Use a fresh PowerShell
session afterwards to launch the visible app normally.

## Build the Windows bundle and installer

From the repository root with the locked development and build extras and
the FFmpeg tools staged:

```powershell
uv run --locked --extra build pyinstaller --clean --noconfirm packaging/zap-radio.spec
$app = Start-Process -FilePath 'dist/ZAP Radio/ZAP Radio.exe' -ArgumentList '--smoke-test' -WindowStyle Hidden -Wait -PassThru
if ($app.ExitCode -ne 0) { throw "Packaged smoke failed with exit code $($app.ExitCode)." }
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\installer\build.ps1
```

The one-folder build is under `dist\ZAP Radio`. Keep the executable and
`_internal` together. The offline, per-user installer and matching
`.sha256` file are produced in `dist\installer`. The installed app
uses the bundled runtime and audio tools.
[Installer rehearsal](../installer/README.md) · [Deployment and rollback](DEPLOYMENT.md)

## Data locations and troubleshooting

| Symptom or location | What to check |
| --- | --- |
| Python is missing or the lock cannot sync | Check `uv --version` and install the pinned Python version. Run `uv sync --locked --extra dev --extra build` from the directory containing `pyproject.toml`. |
| Configuration, cache or runtime log | Open `%LOCALAPPDATA%\ZAP Radio` in Explorer. Source and installed builds on the same account share this profile. Use the temporary smoke path for startup checks and synthetic fixtures for tests. |
| Normalization is unavailable | Run the FFmpeg staging command again and check for both executables in the reported directory. Keep the matching DLLs with that tool build. |
| The window does not open | Check whether ZAP Radio is already in the tray. Offscreen validation environment variables also suppress the visible window. |
| Playback stays silent | Read the status on **Pulpit**. Check MUTE, STOP or recovery, the selected output and calibration, the assigned ready playlist, the active break and the automation setting. [Operator guide](USER_GUIDE_PL.md) |
| An upgrade or uninstall reports the app is running | Choose **Zakończ ZAP Radio** from the tray and retry. Back up configuration before an upgrade. [Deployment guide](DEPLOYMENT.md) |

Never attach real music files, runtime databases, diagnostics, credentials,
or school data to a pull request or public issue. See
[CONTRIBUTING.md](../CONTRIBUTING.md) for branch and test conventions.
