# Project status

- **Updated** 2026-12-13
- **Application** 0.1.0-dev
- **Current stage** M5.5 approved for integration and source promotion. The Windows validation package is 0.1.0.10. M6 pilot and acceptance are pending.
- **Deployment readiness** Per-user Windows validation installer available. Clean offline Windows and licensing acceptance remain pending. School deployment requires M6 and Product Owner approval.

## Milestones and issues

M0 through M3 were approved and integrated into `develop`.
M1 covers scheduler and safety behavior, including configuration recovery.
M2 covers explicit output selection, playback control and operator audio checks.
M3 covers the music library, normalization, validated playlists and playback history.
M4 operator workflows and M5 Windows delivery are integrated. The approved M5.5 milestone precedes M6 and M7.
[M1 milestone](https://github.com/janjedrzejak/ZAP-Radio/milestone/2)
[M2 milestone](https://github.com/janjedrzejak/ZAP-Radio/milestone/3)
[M3 milestone](https://github.com/janjedrzejak/ZAP-Radio/milestone/4)

| Issue | Status | Evidence or blocker |
| --- | --- | --- |
| [M0-01](https://github.com/janjedrzejak/ZAP-Radio/issues/1) | Delivered with plan limitation | Private GitHub repository verified. `main`, `develop` and the feature branch are published. See protection below. |
| [M0-02](https://github.com/janjedrzejak/ZAP-Radio/issues/2) | Delivered | PRD, roadmap, architecture, four ADRs, risk register, test plan and operator guide. |
| [M0-03](https://github.com/janjedrzejak/ZAP-Radio/issues/3) | Delivered | Polish QML shell, official local ZST logo, SQLite v1 and STOP lockout, Qt instance lock. |
| [M0-04](https://github.com/janjedrzejak/ZAP-Radio/issues/4) | Verified | Locked dependencies, Ruff, QML lint, pytest, frozen startup and successful hosted Windows CI. |
| [M0-05](https://github.com/janjedrzejak/ZAP-Radio/issues/5) | Delivered | Three branches, PR, eight milestones and all 25 implementation issues are verified on GitHub. |
| [M1-01](https://github.com/janjedrzejak/ZAP-Radio/issues/6) | Integrated | [Safety session protocol and acceptance](tasks/M1-01.md). [PR #27](https://github.com/janjedrzejak/ZAP-Radio/pull/27) |
| [M1-02](https://github.com/janjedrzejak/ZAP-Radio/issues/7) | Integrated | SQLite v3 timetable and date overrides. [PR #28](https://github.com/janjedrzejak/ZAP-Radio/pull/28) |
| [M1-03](https://github.com/janjedrzejak/ZAP-Radio/issues/8) | Integrated | Warsaw DST boundaries and fade timing. [PR #29](https://github.com/janjedrzejak/ZAP-Radio/pull/29) |
| [M1-04](https://github.com/janjedrzejak/ZAP-Radio/issues/9) | Integrated | Qt pulses, generation invalidation and a [timestamped simulation](../tests/fixtures/school_day_trace.json). [PR #30](https://github.com/janjedrzejak/ZAP-Radio/pull/30) |
| [M1-05](https://github.com/janjedrzejak/ZAP-Radio/issues/10) | Integrated | [PR #32](https://github.com/janjedrzejak/ZAP-Radio/pull/32), [recovery protocol](adr/0004-local-persistence.md#configuration-backup-and-restore) and [Polish operator guide](USER_GUIDE_PL.md#kopia-zapasowa-konfiguracji). |
| [M2-01](https://github.com/janjedrzejak/ZAP-Radio/issues/11) | Integrated | [Output routing decision](adr/0001-desktop-stack.md#explicit-windows-audio-output). Actual Windows device selection and restart were verified with the player muted. Removal and default-device changes were simulated. |
| [M2-02](https://github.com/janjedrzejak/ZAP-Radio/issues/12) | Integrated | [Media timing decision](adr/0002-safety-and-time.md#runtime-reconciliation). The dedicated media loop enforces gain, fade and generation rules. Qt output state and STOP were measured on Windows with a silent WAV. |
| [M2-03](https://github.com/janjedrzejak/ZAP-Radio/issues/13) | Integrated | [Operator audio checks](adr/0002-safety-and-time.md#operator-audio-checks) and [Polish guide](USER_GUIDE_PL.md#kalibracja-głośności-i-próba-ręczna). Five-second calibration, ten-second manual check, SQLite v5 limit, cancellation and STOP. |
| [M3-01](https://github.com/janjedrzejak/ZAP-Radio/issues/14) | Integrated | Background MP3/WAV import, metadata, source fingerprints, invalid or missing file detection and read-only source verification. |
| [M3-02](https://github.com/janjedrzejak/ZAP-Radio/issues/15) | Integrated | Pinned Windows FFmpeg/FFprobe, two-pass loudnorm and independent final PCM validation. [Pipeline and provenance](adr/0003-normalized-audio.md) |
| [M3-03](https://github.com/janjedrzejak/ZAP-Radio/issues/17) | Integrated | SQLite retry state, startup recovery, atomic publication, settings invalidation and a 2 GiB cache with active pins. |
| [M3-04](https://github.com/janjedrzejak/ZAP-Radio/issues/18) | Integrated | Validated playlists, sequence and shuffle, optional next-track resume, bounded history and continued scheduling through generation checks. |
| [M4-01](https://github.com/janjedrzejak/ZAP-Radio/issues/19) | Implemented | Warsaw dashboard, player progress, accessible navigation and screenshots at both target resolutions. [Acceptance](tasks/M4-01-03.md#m4-01-dashboard-and-navigation) |
| [M4-02](https://github.com/janjedrzejak/ZAP-Radio/issues/20) | Implemented | Weekly plan editing, date exceptions, library feedback, history filters and advanced settings. [Acceptance](tasks/M4-01-03.md#m4-02-operator-views) |
| [M4-03](https://github.com/janjedrzejak/ZAP-Radio/issues/21) | Implemented | SQLite v9 commissioning, confirmed STOP test and explicit automation opt-in. The wizard shows the reason activation is unavailable and when to press STOP. [Acceptance](tasks/M4-01-03.md#m4-03-commissioning) |
| [M5-01](https://github.com/janjedrzejak/ZAP-Radio/issues/22) | Implemented | Native Windows tray with shared STOP, optional HKCU startup and local log rotation. Controlled logout/login remains pending. [Acceptance](tasks/M5-01-02.md#m5-01-desktop-operation) |
| [M5-02](https://github.com/janjedrzejak/ZAP-Radio/issues/23) | Installer candidate | Offline package, payload inventory, SHA-256, license notices and source links. [Acceptance](tasks/M5-01-02.md#m5-02-installer) |
| [M5.5-01](https://github.com/janjedrzejak/ZAP-Radio/issues/44) | Candidate | Six studio views, both themes, ZST brand, dashboard-first startup and optional automation suggestions. [Acceptance](tasks/M5.5.md#automation-suggestions) |
| [M5.5-02](https://github.com/janjedrzejak/ZAP-Radio/issues/43) | Candidate | Warsaw clock and independent timetable/grant countdowns. [Acceptance](tasks/M5.5.md) |
| [M5.5-03](https://github.com/janjedrzejak/ZAP-Radio/issues/42) | Candidate | Actual validated PCM envelope and deadline marker. [Acceptance](tasks/M5.5.md) |
| [M5.5-04](https://github.com/janjedrzejak/ZAP-Radio/issues/45) | Candidate | Shared fader, stable mouse dragging during preference writes, mute-first output and SQLite v10 preferences. [Acceptance](tasks/M5.5.md#master-fader-pointer-follow-up) |

## Repository and publication

- GitHub confirmed public visibility and personal-account administrator access on
  2026-12-06. The Product Owner approved publishing the M4 branch and PR publicly.
  [Janjedrzejak/ZAP-Radio](https://github.com/janjedrzejak/ZAP-Radio)
- `develop` contains the M0 foundation, M1 scheduling and safety, the approved
  navigation layout correction, M2 audio and M3 library and normalization.
  `main` carries approved source milestones and production releases.
  [PR #16](https://github.com/janjedrzejak/ZAP-Radio/pull/16) ·
  [M0 milestone](https://github.com/janjedrzejak/ZAP-Radio/milestone/1) ·
  [Navigation PR #31](https://github.com/janjedrzejak/ZAP-Radio/pull/31)
- Configuration backup and restore were integrated through PR #32.
  [Recovery PR and CI](https://github.com/janjedrzejak/ZAP-Radio/pull/32/checks)
- M2 was merged into `develop` in dependency order. Each retargeted PR used a
  base tree identical to its tested feature base. The final feature merge
  `8715d60` has the same tree as the verified M2-03 feature tip.
  [PR #33](https://github.com/janjedrzejak/ZAP-Radio/pull/33) ·
  [PR #34](https://github.com/janjedrzejak/ZAP-Radio/pull/34) ·
  [PR #35](https://github.com/janjedrzejak/ZAP-Radio/pull/35) ·
  [Windows CI](https://github.com/janjedrzejak/ZAP-Radio/pull/35/checks)
- M3 was merged into `develop` at `589bcee`. The merge tree matches the tested
  feature tip `5745d65` and includes the approved theme and playlist changes.
  [PR #36](https://github.com/janjedrzejak/ZAP-Radio/pull/36) ·
  [Develop integration CI](https://github.com/janjedrzejak/ZAP-Radio/actions/runs/47583654156)
- The normalization progress and playlist management follow-up was merged into
  `develop` at `38c916b`. Its tree matches the tested feature tip `bbd076d`.
  [PR #37](https://github.com/janjedrzejak/ZAP-Radio/pull/37) ·
  [Develop integration CI](https://github.com/janjedrzejak/ZAP-Radio/actions/runs/47586227798)
- M4-01–03 were integrated into `develop` at `bc24ab7` through PR #38.
  PR #39 promotes the M4 baseline to `main`.
  [M4 integration PR](https://github.com/janjedrzejak/ZAP-Radio/pull/38) ·
  [M4 promotion and Windows CI](https://github.com/janjedrzejak/ZAP-Radio/pull/39)
- PR #40 integrates the M5-01–02 Windows validation candidate into
  `develop` after M4. The M5 promotion follows M4 on `main`.
  [M5 integration and Windows CI](https://github.com/janjedrzejak/ZAP-Radio/pull/40)
- While the repository was private, GitHub rejected protection for both `main`
  and `develop` with HTTP 403 and
  reported that the current plan does not support protection for this private
  repository. Both branches then reported `protected: false`.
  [GitHub branch protection eligibility](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

- The Product Owner approved M5.5 integration into `develop` through PR #46
  and promotion of the validated source baseline to `main`. Validation package
  0.1.0.10 was built from the same application and installer sources.
  [Integration PR #46](https://github.com/janjedrzejak/ZAP-Radio/pull/46) ·
  [M5.5 milestone](https://github.com/janjedrzejak/ZAP-Radio/milestone/9)

## Decisions and known limitations

- The broadcast queue follow-up for M3-04 targets `develop` independently of the
  multi-file import review. Schema v11 enables existing playlist continuation
  once and leaves settings for new announcements and MIDI unassigned. The
  same controls apply to both new and migrated profiles.
  [Original issue #18](https://github.com/janjedrzejak/ZAP-Radio/issues/18) ·
  [Review PR #50](https://github.com/janjedrzejak/ZAP-Radio/pull/50) ·
  [Multi-file import PR #49](https://github.com/janjedrzejak/ZAP-Radio/pull/49)
- The local development computer exposed two Qt output endpoints and no WinMM
  MIDI input. Native Qt tests on silent PCM exercise position capture and
  seeking on one configured Windows output. A simulated controller exercises
  learning, duplicate suppression, release, simultaneous screen requests and
  reconnect arming. Physical MIDI and school PA acceptance remain pending.
- The broadcast queue follow-up passed 217 local tests with pinned FFmpeg,
  Ruff lint and formatting, QML lint and an offline dependency lock check.
  The frozen Windows program returned exit code 0 on native Qt and invoked the
  bundled FFmpeg and FFprobe checks. Automated faults and MIDI events are
  separate from the native silent PCM seek test.
  [PR #50 checks](https://github.com/janjedrzejak/ZAP-Radio/pull/50/checks)
- Schema v12 adds original-level preparation and retains normalization as the
  enabled default. The operator can interrupt an active render by switching
  modes. Each recipe still validates the delivered PCM and peak ceiling.
  Quick announcements keep loudness correction in either music mode.
  One local timing sample on 120 seconds of synthetic WAV measured 17.13 s
  for normalized rendering and 5.90 s for original-level rendering. The
  timing excludes import and covers this fixture on the development computer.
  [Develop PR #50](https://github.com/janjedrzejak/ZAP-Radio/pull/50) ·
  [Main PR #51](https://github.com/janjedrzejak/ZAP-Radio/pull/51)
- The theme switch is at the bottom of the left navigation. The header anchors
  STOP to the top right at both target sizes and the minimum window width.
- [Desktop stack](adr/0001-desktop-stack.md), [safety and time](adr/0002-safety-and-time.md),
  [normalized audio](adr/0003-normalized-audio.md) and [local persistence](adr/0004-local-persistence.md)
  record the adopted decisions. The preview uses a one-folder Windows bundle.
- The HTML prototype and PDF concept were absent. The preview uses the PRD and the
  original PNG from the school's official download page.
- Sound Settings monitors the selected Windows endpoint through Qt Multimedia.
  The scheduler uses a controlled playback port and the current validated library.
  Explicit audio checks play a synthetic PCM signal. Calibration uses a provisional
  1–10% linear gain range and manual checks use the saved limit. Theme changes
  apply to the current run.
- Restore runs after confirmed output shutdown under the instance lock and
  requires manual restart. It accepts standalone v1 through v9 archives,
  keeps one local rescue copy and latches review. The previous database remains
  in place on a failed replacement. Power-loss durability across file
  replacement and recovery while other software writes the profile are unverified.
- An unconfirmed write inhibits the current process and the next startup latches
  recovery. The UI distinguishes confirmed STOP, storage failure and recovery.
  The explicit lockout acknowledgement leaves automation off. The M4 wizard
  provides a separate opt-in after checking the current configuration.
- SQLite v5 preserves the selected output and leaves older profiles without a
  calibrated cap. Changing the output clears its previous cap. Supported
  resolution acceptance and physical audio remain unverified. [Risk register](RISKS.md)
- The library view supports import, search, removal and playlist membership.
  Tracks show their artists and assigned playlists. Catalog sorting is
  independent of the order saved through drag or keyboard in a selected playlist.
  The selected playlist is labelled explicitly and memberships are shown as
  tags. Rename preserves the playlist ID. Confirmed deletion retains tracks
  and history, and affected timetable slots stay silent until reassigned.
  The window opens in dark mode. Form fields use the application's palette in
  both themes, independently of the Windows palette.
- The normalization progress follow-up shows completed cache jobs, leaves STOP
  available and blocks playlist edits while a batch or retry is pending. The
  catalog updates status rows without restarting its view, and the media worker
  uses below-normal subprocess priority on Windows.
  The Windows preview bundles the pinned tools. Production redistribution still requires
  corresponding source and notices for the final package.

## Library selection and MIDI follow-up

- The feature branch includes the changes reviewed in PR #49 and PR #50
  against `develop` at `1f75218`. It keeps the dashboard quick action and
  adds named normalized recordings and editable per-device MIDI mappings.
  Schema v13 preserves the earlier recording and binding from v11 and v12.
  [Import PR #49](https://github.com/janjedrzejak/ZAP-Radio/pull/49) ·
  [Broadcast PR #50](https://github.com/janjedrzejak/ZAP-Radio/pull/50) ·
  [Integration review PR #52](https://github.com/janjedrzejak/ZAP-Radio/pull/52)
- The baseline Qt Quick folder picker was inspected from `D:/` with the
  offscreen Qt plugin and exposed the folder list without a drive sidebar.
  With the native Windows platform plugin the new picker passed Qt input tests
  for C: ↔ D:, folder selection, cancellation and STOP. The 35-test native
  run also exercised Ctrl and Shift in the file picker. The desktop automation
  session was interrupted before the manual navigation and STOP check.
- The automated suite passed 231 tests with pinned FFmpeg. Coverage includes
  read-only recursive import, simulated denial, v11/v12 migration, MIDI
  learning and duplicate suppression, release/hold, device reconnect, screen
  competition, parked resume and single-source STOP. Ruff lint and formatting,
  QML lint and the offline lock check passed.
- WinMM reported zero MIDI inputs on this computer. The MIDI events in this
  follow-up were simulated. Physical controller and school PA verification
  remain pending.
- The frozen Windows application passed native startup smoke with the bundled
  FFmpeg and FFprobe. Inno Setup built the offline per-user candidate
  `ZAP-Radio-0.1.0.12-x64.exe`. Its verified SHA-256 is
  `ebe472b8bbb764eab69214f11c85945c1539902cac1e2c35ffcfcc0f046f3fab`.
  The isolated rehearsal passed installation, the running-instance guard,
  upgrade from 0.1.0.11, startup cleanup, rollback and uninstall. The
  rehearsal retained the synthetic profile marker throughout. The SQLite
  migration tests separately verify preservation of v11 and v12 profiles.

## Latest automated tests

- The library multi-file follow-up passed 197 local tests with pinned FFmpeg,
  Ruff lint and formatting, QML lint and source smoke startup. The picker test
  also passed with the Windows Qt platform plugin. It exercises Ctrl and Shift
  selection, cancellation, STOP and submission of the selected paths to a mocked
  import queue. The library integration suite separately exercises real FFmpeg
  import and normalization of synthetic media. Packaged and on-site validation
  remain pending for this follow-up. [PR #49](https://github.com/janjedrzejak/ZAP-Radio/pull/49)

- The automation suggestions follow-up passed 196 tests with pinned FFmpeg.
  The 20 commissioning and MASTER tests also passed with native Windows Qt.
  Source and frozen smoke passed. The local Windows rehearsal passed
  installation, upgrade from 0.1.0.9, rollback and uninstall for 0.1.0.10.
  [Automation panel acceptance](tasks/M5.5.md#automation-suggestions)

- Dashboard-first startup passed 196 tests with pinned FFmpeg. The 20
  commissioning and MASTER tests also passed with the native Windows Qt
  platform. Source and frozen smoke passed.
  [Startup acceptance and captures](tasks/M5.5.md#dashboard-first-startup)

- The MASTER pointer follow-up passed 194 tests with pinned FFmpeg and the
  11 master tests also passed with the native Windows Qt platform.
  [Drag regression and installer checks](tasks/M5.5.md#master-fader-pointer-follow-up)

- The M5.5 mockup refinement passed 192 local tests, Ruff, QML lint and
  source/frozen Windows smoke. The local 0.1.0.7 installer is built and its
  SHA-256 is recorded. [Refined screenshot gallery](ux/evidence/m5.5-refinement/README.md) ·
  [Validation report](tasks/M5.5.md#2026-12-12--mockup-refinement)

- M5.5 passed 192 local tests with the pinned FFmpeg binaries, offline lock
  validation, Ruff and QML lint. Source and frozen Windows smoke returned zero.
  Both Windows CI checks passed on the implementation SHA. The local
  0.1.0.6 installer rehearsed install, running guard, upgrade from M5,
  startup cleanup, rollback and uninstall with a separate synthetic profile.
  [Acceptance and screenshot gallery](tasks/M5.5.md)

Windows 10 x64 build 19045, Python 3.12.13, SQLite via Python,
PySide6/Qt 6.10.3, pytest 8.4.2, pytest-qt 4.5.0, Ruff 0.13.3,
PyInstaller 6.19.0 and uv 0.11.26.

- M4 passed all 167 pytest tests with Qt offscreen and the pinned FFmpeg tools.
  The uv lock, Ruff lint, Ruff formatting, QML lint and packaged Windows smoke
  startup passed. The M4 screenshots use simulated output and transport status.
  [M4 acceptance and screenshots](tasks/M4-01-03.md)
- The STOP wizard follow-up passed all 168 tests, Ruff lint and formatting,
  QML lint and packaged Windows smoke startup. A local Qt run reached the
  saved level with silent PCM, saved the STOP trial and exposed the consent
  control after acknowledging the lockout.
- M5 passed all 173 tests with the pinned FFmpeg tools, uv offline lock
  validation, Ruff lint and formatting, and QML lint. On Windows 10 22H2,
  a native tray check exercised hide, restore and STOP with a simulated
  playback port. A native HKCU check exercised registration in an isolated
  key. Inno Setup 6.4.3 built the per-user Windows x64 candidate. The
  local rehearsal verified fresh installation, the running-application guard,
  upgrade, startup-key removal, rollback and uninstall with a preserved
  synthetic profile. Three installed smoke launches passed with restricted PATH.
  [M5 acceptance and limitations](tasks/M5-01-02.md)
- uv offline lock validation, Ruff lint and formatting, and QML lint passed.
- All 157 pytest tests passed with Qt offscreen and the pinned FFmpeg tools.
  Coverage includes v1 migration,
  STOP persistence, stale session IDs, SQLite writer contention and real
  subprocess interruption before and after the STOP commit.
  It also checks the separate Polish statuses for storage failure and recovery.
- Recovery tests use real SQLite files and cover committed WAL data, competing
  exports, legacy migrations, failures at the file boundary and preserved STOP
  after restart. Qt integration exercises STOP during background backup and
  refuses replacement when simulated output shutdown cannot be confirmed.
- A Windows preview hung when the picker defaulted to a directory protected by
  NTFS. Staging now makes one directory creation attempt, reports a denied
  destination, and lets the operator retry from Documents. The regression test
  reproduced the repeated directory creation attempts with the previous code.
- The four recovery buttons use paired surface and text colors from the
  application theme. A contrast regression test covers both application themes,
  light and dark system palettes, and normal and pressed states.
- The M1 recovery preview passed hosted Windows lint, tests, build and packaged
  startup. [M1-05 Windows CI](https://github.com/janjedrzejak/ZAP-Radio/actions/runs/47406459558)
- Timetable tests cover v2 migration, date-scoped replacement and closure,
  copying weekdays, SQL overlap enforcement and transactional rollback.
- Hosted Windows CI passed for timetable storage. [M1-02 CI](https://github.com/janjedrzejak/ZAP-Radio/actions/runs/47217277657)
- Evaluator tests cover exact boundaries and fade timing, Warsaw DST gaps and
  folds, malformed or unavailable time, and blocked playback with no ready playlist.
- The runtime tests compare scheduled start, fade and stop events against a
  timestamped synthetic school day. Qt integration exercises a boundary tick
  through the real SQLite store and verifies that STOP precedes persistence.
- On the Windows development computer, Qt listed one real output. Two separate
  application processes selected and reopened it by the same persisted ID with
  mute active, volume zero and no source. Tests with injected devices verify
  mute and stop order, no default fallback, reconnect, failed persistence and
  archive compatibility. Physical unplug during playback remains unverified.
- The local M2-01 Windows package completed its smoke test with exit code 0
  and initialized Qt Multimedia without a media source.
- M2-02 tests cover gain caps, ramps, stale callbacks, stop retries and cutoff
  while the GUI event loop is blocked. On the Windows development computer a
  silent PCM WAV reached a Qt gain of 0.080 under a cap of 0.08. STOP enabled
  Qt mute within the same monotonic clock tick and cleared the source in about
  0.55 s. Deadline mute was observed about 31 ms before expiry with the GUI
  loop idle. These are software observations on one machine.
- M2-03 exercises the operator controls in both themes with simulated transport,
  checks the synthesized PCM and verifies cutoff while GUI events are blocked.
  The tests cover STOP persistence, explicit acknowledgement, duplicate starts,
  manual cancellation, calibration reset and simulated unplug. The Windows
  package smoke test exited 0. A separate native Windows Qt run used a silent
  PCM fixture. It reached gain 0.03, observed mute and source clearance about
  31 ms before the calibration deadline and verified immediate STOP during the
  capped manual check.
- M3 used actual FFmpeg to import WAV/MP3 and independently re-measure the
  rendered stereo PCM. Quiet and loud synthetic tracks both measured −17.95
  LUFS with true peaks of −17.92 and −17.96 dBTP. The peaky track measured
  −18.40 LUFS and −2.27 dBTP. Corrupt and silent fixtures were rejected. Cache failures,
  stale work, pinned eviction, playback transitions and STOP were exercised
  with simulated failures or output. The packaged Windows smoke test exited 0
  and invoked the included FFmpeg and FFprobe executables.
- M3 review tests exercise form contrast in both application themes against
  light and dark Windows palettes. An offscreen mouse drag updates the selected
  playlist without changing other memberships. Storage tests cover gaps in
  existing positions and preserve the resume cursor.
- The normalization follow-up tests a two-job batch with a duplicate source,
  verifies progress without a catalog reset, and checks that STOP stays active
  and editing returns after completion. A retry-delay test verifies that the
  playlist edit guard also applies between attempts.
- Playlist management tests cover duplicate names, selection and tag updates,
  deletion confirmation, preserved tracks and history, and silence for affected
  timetable slots after deletion.
- The local M1-04 Windows package returned 0 from smoke startup. This check
  uses a temporary profile and finishes its safety session on clean exit.
  [M1-04 Windows CI](https://github.com/janjedrzejak/ZAP-Radio/pull/30/checks)
  [M1-01 Windows CI](https://github.com/janjedrzejak/ZAP-Radio/pull/27/checks)
- The final M0 commit passed hosted CI including packaged Windows startup.
  [M0 GitHub Actions evidence](https://github.com/janjedrzejak/ZAP-Radio/actions/runs/47212234327)
- The navigation preview passed hosted Windows lint, tests, build and packaged startup.
  [Preview CI](https://github.com/janjedrzejak/ZAP-Radio/actions/runs/47396537030) ·
  [Develop CI](https://github.com/janjedrzejak/ZAP-Radio/actions/workflows/ci.yml?query=branch%3Adevelop)
- No school computer, acoustic playback, physical unplug, offline network
  disconnect or clean-machine installer acceptance was exercised.

## Next actions

1. Retain the [M5.5 validation package and acceptance evidence](tasks/M5.5.md#automation-suggestions) for the pilot.
2. Verify controlled logout/login and complete clean offline installer and
   distribution acceptance. M6 requires the school-day failure rehearsal,
   approved PA checks and staff acceptance. School deployment requires separate approval.
