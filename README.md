# ZAP Radio

Offline school-break radio for Zespół Szkół Technicznych in Ostrów Wielkopolski.
The application interface and [operator guide](docs/USER_GUIDE_PL.md) are in Polish.

## Development preview

Version `0.1.0-dev` opens the desktop shell, reconciles the school schedule
and preserves the emergency STOP lockout. System Settings supports configuration
backup and restore. Sound Settings selects and monitors a Windows audio output.
The playback engine implements gain caps, fades and mute-first STOP. The music
library imports local MP3/WAV, normalizes them in the background and supports
playlists and playback history. The dashboard follows the effective Warsaw
timetable. Operators can edit its weekly plan and date exceptions. Scheduled
playback requires current verified PCM, a calibrated output, a confirmed STOP
trial and explicit opt-in through the commissioning wizard.
See [project status](docs/PROJECT_STATUS.md) for verified results and delivery gates.

## Run on a development workstation

Use Windows x64, Python 3.12 and uv 0.11.26. The lockfile captures direct and
transitive dependencies for the preview. Commands run from the repository root.

```powershell
uv sync --locked --extra dev --extra build
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\install-ffmpeg.ps1
uv run --locked python -m zap_radio
```

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked --extra dev pytest
uv run --locked --extra build pyinstaller --clean --noconfirm packaging/zap-radio.spec
```

The development bundle is created under `dist/ZAP Radio/`. Run
`ZAP Radio.exe --smoke-test` to validate startup with temporary data and exit.
For a windowless Windows executable, use PowerShell `Start-Process -Wait -PassThru`
and check the returned process's exit code. The [deployment guide](docs/DEPLOYMENT.md)
covers installation and development builds.
The [M5 installer build and rehearsal](installer/README.md) produces an offline
per-user Windows candidate with its SHA-256 and runtime notices.

## License

The original project code and project-owned documentation are under the
[MIT License](LICENSE). See the [notices](NOTICE.md) for school branding
and third-party components.

## Project documentation

- [Requirements](docs/PRD.md), [architecture](docs/ARCHITECTURE.md) and [decisions](docs/adr/)
- [Roadmap](docs/ROADMAP.md), [backlog](docs/BACKLOG.md) and [test plan](docs/TEST_PLAN.md)
- [Project status](docs/PROJECT_STATUS.md), [risks](docs/RISKS.md) and [contributing](CONTRIBUTING.md)

The repository currently has public visibility. Keep runtime and school data local.
