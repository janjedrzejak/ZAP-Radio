# ZAP Radio

ZAP Radio is an open-source Windows desktop application that plays local
music during scheduled school breaks. It was developed for Zespół Szkół
Technicznych in Ostrów Wielkopolski. Playback works offline once the music
library and timetable are configured. The interface is in Polish.

[Instrukcja obsługi po polsku](docs/USER_GUIDE_PL.md) ·
[Developer setup](docs/DEVELOPMENT.md) ·
[Windows installer build](installer/README.md) ·
[MIT License](LICENSE)

![ZAP Radio dashboard showing the Warsaw clock, a track waveform, MASTER and emergency STOP](docs/ux/evidence/m5.5-refinement/dashboard-active.png)

## What it does

| Area | Operator workflow |
| --- | --- |
| **Pulpit** | Follow Warsaw time, the next break, the current track, its waveform, and the remaining time authorized for playback. |
| **Harmonogram** | Set recurring breaks, add date exceptions, and assign playlists. |
| **Biblioteka muzyki** | Import local MP3 and WAV files, wait for background normalization, and manage playlists. Original media stays untouched. |
| **Ustawienia dźwięku** | Select one Windows output, calibrate its limit, and run time-limited audio trials. MASTER and MUTE control the application's output. |
| **Historia emisji** | Review and filter recent playback events. |
| **Ustawienia systemu** | Back up or restore configuration, adjust normalization, and manage optional Windows sign-in startup for the packaged app. |

Emergency STOP is available in the header, in the Windows tray, and via
`Ctrl+Shift+S`. Scheduled playback requires an available selected output,
a saved calibration, a verified STOP trial, a valid timetable with ready
playlists, and explicit operator consent. Invalid or unavailable data
keeps scheduled output silent. [Safety and timing](docs/adr/0002-safety-and-time.md)

## Obsługa aplikacji

### Instalacja

Uruchom sprawdzony instalator walidacyjny na koncie Windows, z którego ma
korzystać ZAP Radio. Instalator zawiera środowisko i narzędzia audio.
Po instalacji uruchom **ZAP Radio** z menu Start. Jeśli masz tylko kod
źródłowy, zbuduj pakiet zgodnie z instrukcją instalatora. [Budowanie pakietu](installer/README.md)

### Pierwsza konfiguracja

1. W **Ustawieniach dźwięku** wybierz wyjście i zapisz limit głośności po kalibracji.
2. W **Bibliotece muzyki** dodaj pliki, poczekaj na normalizację i utwórz playlistę z gotowych utworów.
3. W **Harmonogramie** dodaj przerwę i przypisz jej playlistę.
4. Otwórz **Automatyzację** na pulpicie. Panel podpowiada, czego brakuje, i pozwala uruchomić próbę STOP, gdy wyjście i limit są gotowe. Po zaliczeniu próby zwolnij blokadę, zaznacz zgodę i włącz automatyzację.

Możesz korzystać z ustawień i biblioteki przy wyłączonej automatyzacji.
Zwykły restart korzysta z aktualnych zapisanych wyników. Po wciśnięciu
**STOP awaryjny** emisja wymaga ponownej świadomej zgody. Przy aktualizacji
wykonaj kopię konfiguracji i wybierz **Zakończ ZAP Radio** w zasobniku.
[Pełna instrukcja obsługi](docs/USER_GUIDE_PL.md)

## Run from source

Use Windows x64, Git, PowerShell and uv 0.11.26. The project pins Python
3.12.13 and its Python dependencies. The staging script downloads and
verifies the separate FFmpeg/FFprobe tools used for normalization.
[uv installation](https://docs.astral.sh/uv/getting-started/installation/)

```powershell
git clone https://github.com/janjedrzejak/ZAP-Radio.git
Set-Location ZAP-Radio
uv python install 3.12.13 --no-bin
uv sync --locked
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\install-ffmpeg.ps1
uv run --locked python -m zap_radio
```

The first setup needs network access. Local application data is stored in
`%LOCALAPPDATA%\ZAP Radio`. The app uses that profile when run from source
or from the installer on the same Windows account. The startup smoke test
uses temporary data. [Verification, builds and troubleshooting](docs/DEVELOPMENT.md)

## Status and contribution

The M5.5 source baseline is available on `main`. The matching Windows
package 0.1.0.10 is a validation build. Production release and school
deployment require the M6 pilot and acceptance. Use `develop` as the base
for contributions. [Project status](docs/PROJECT_STATUS.md) ·
[Contributing](CONTRIBUTING.md) · [Report an issue](https://github.com/janjedrzejak/ZAP-Radio/issues)

- [Architecture](docs/ARCHITECTURE.md) and [technical decisions](docs/adr/)
- [Requirements](docs/PRD.md), [roadmap](docs/ROADMAP.md), and [backlog](docs/BACKLOG.md)
- [Test plan](docs/TEST_PLAN.md), [deployment and rollback](docs/DEPLOYMENT.md), and [Windows CI](https://github.com/janjedrzejak/ZAP-Radio/actions/workflows/ci.yml)
- [More application screenshots](docs/ux/evidence/m5.5-refinement/README.md)

## Licensing

The original ZAP Radio source code and project-owned documentation are
available under MIT. School branding and third-party components have their
own terms. Qt/PySide6 and the FFmpeg builds use the applicable LGPL terms.
The Windows installer also includes components with separate terms, such as
the Microsoft Visual C++ runtime. [MIT License](LICENSE) · [Branding and media notices](NOTICE.md) ·
[Windows component licenses and exact sources](installer/THIRD_PARTY_NOTICES.md)
