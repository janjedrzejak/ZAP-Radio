# Mockup refinement gallery

The screenshots were captured from the Windows Qt Quick application built from
`04b243c2567cb02012a105cf2db70936f23759c0`. The catalog uses synthetic fixtures
normalized with the application's pinned FFmpeg tools. The output endpoint and
broadcast clock are simulated for the active examples.

## Six views at 1672 × 910

| View | Dark | Light |
| --- | --- | --- |
| Broadcast dashboard | [Screenshot](dark-dashboard.png) | [Screenshot](light-dashboard.png) |
| Schedule | [Screenshot](dark-schedule.png) | [Screenshot](light-schedule.png) |
| Music library | [Screenshot](dark-library.png) | [Screenshot](light-library.png) |
| Sound settings | [Screenshot](dark-audio.png) | [Screenshot](light-audio.png) |
| Broadcast history | [Screenshot](dark-history.png) | [Screenshot](light-history.png) |
| System settings | [Screenshot](dark-system.png) | [Screenshot](light-system.png) |

## Broadcast states and scaling

- [Active emission and in-track cutoff](dashboard-active.png)
- [Active emission during MUTE](dashboard-muted.png)
- [Armed standby](dashboard-standby.png)
- [Persisted STOP](dashboard-stop.png)
- [Recovery required](dashboard-recovery.png)
- [Schedule at Qt 125%](dark-schedule-125.png)
- [Sound settings at Qt 150%](dark-audio-150.png)

See the [acceptance report](../../../tasks/M5.5.md#2026-12-12--mockup-refinement)
for validation and limitations.
