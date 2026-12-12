# M5 and M5.5 screenshots

These images were captured from the Windows Qt Quick application. M5 uses
the integrated source at `de7f4685375dc8326a5cb3f77ffc6bd9d2a6320f` with
a fresh profile. M5.5 uses `7fdcda37bfb99f22965a4088fd191d4c364311d3`
with an isolated synthetic catalog, real FFmpeg-normalized PCM and a simulated
output endpoint. The app version in both builds is 0.1.0-dev.

## Six views at 1366 × 768

| View | M5 dark | M5 light | M5.5 dark | M5.5 light |
| --- | --- | --- | --- | --- |
| Broadcast dashboard | [Dark](m5/dark-dashboard.png) | [Light](m5/light-dashboard.png) | [Dark](m5.5/dark-dashboard.png) | [Light](m5.5/light-dashboard.png) |
| Schedule | [Dark](m5/dark-schedule.png) | [Light](m5/light-schedule.png) | [Dark](m5.5/dark-schedule.png) | [Light](m5.5/light-schedule.png) |
| Music library | [Dark](m5/dark-library.png) | [Light](m5/light-library.png) | [Dark](m5.5/dark-library.png) | [Light](m5.5/light-library.png) |
| Sound settings | [Dark](m5/dark-audio.png) | [Light](m5/light-audio.png) | [Dark](m5.5/dark-audio.png) | [Light](m5.5/light-audio.png) |
| Broadcast history | [Dark](m5/dark-history.png) | [Light](m5/light-history.png) | [Dark](m5.5/dark-history.png) | [Light](m5.5/light-history.png) |
| System settings | [Dark](m5/dark-system.png) | [Light](m5/light-system.png) | [Dark](m5.5/dark-system.png) | [Light](m5.5/light-system.png) |

## Broadcast states and scaling

- [Active grant with a projected cutoff](m5.5/dashboard-active.png)
- [Active grant during MUTE](m5.5/dashboard-muted.png)
- [Armed standby between breaks](m5.5/dashboard-standby.png)
- [Persisted emergency STOP](m5.5/dashboard-stop.png)
- [Recovery required](m5.5/dashboard-recovery.png)
- [1920 × 1080 offscreen · system settings](layouts/1920x1080-100-system.png)
- [2560 × 1440 offscreen · dashboard](layouts/2560x1440-100-dashboard.png)
- [1366 × 768 at Qt 125% · dashboard](layouts/1366x768-125-dashboard.png)
- [1280 × 720 at Qt 150% · sound settings](layouts/1280x720-150-audio.png)
- [1280 × 720 at Qt 150% · system settings](layouts/1280x720-150-system.png)

See the [acceptance report](../../../tasks/M5.5.md) for environments, scope,
and the remaining M6 checks.
