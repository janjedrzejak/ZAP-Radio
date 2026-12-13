# Test plan

## Evidence tiers

Unit tests exercise pure rules and persistence contracts against fake clocks and
local disposable databases. Integration tests exercise actual SQLite, Qt/QML,
FFmpeg and built executables on Windows. Regression tests replay recorded test
scenarios with synthetic fixtures. Hardware acceptance records the OS, device,
amplifier path, observations and sign-off on equipment approved for the pilot.
Keep test artifacts and commercial music out of Git.

| Area | Scenarios and expected result | Evidence tier / gate |
| --- | --- | --- |
| Foundation | App opens offline-capable QML; six screens and global STOP; restart retains STOP; invalid DB safe and preserved; migration rollback and future schema rejection; single-instance lock. | Unit/integration · M0 |
| Safety session | Migrate active v1 STOP; terminate a real process before and after STOP commit; simulate SQLite writer contention; disarm after uncertain restart; keep automation off after acknowledgement. | SQLite and subprocess integration · M1-01 |
| Timetable storage | Persist adjacent and disabled slots; reject reversed, out-of-range and overlapping intervals; copy a weekday; override a date; roll back a partial replacement; preserve STOP on v2 migration. | SQLite integration · M1-02 |
| Authorization evaluator | Test exact start, fade and end instants; adjacent breaks; safety precedence; date replacement and closure; disabled slots and missing playlists; Warsaw DST gaps and folds; malformed or unavailable clock. | Pure time and policy tests · M1-03 |
| Runtime reconciliation | Reproduce the [timestamped school-day trace](../tests/fixtures/school_day_trace.json); revoke on gaps, clock jumps or resume; skip stale callbacks; reject replay; retry failed stops; use the Qt timer and persisted slots; send STOP before writing its lockout. | Fake output simulation and Qt/SQLite integration · M1-04 |
| Schedule | Start exactly at slot, fade before end, stop at end; lessons silent; adjacent slots; reject reversed, overlapping and invalid DST slots; holidays and replacement days; empty playlist remains silent. | Unit/simulation · M1 |
| Time and recovery | Restart during lesson and during break; forward/back wall-time jump; sleep across a boundary; duplicate ticks/callbacks; STOP persists and cannot be bypassed; timer returns authorized intent. | Unit and real Windows resume · M1/M6 |
| Database backup | Snapshot committed WAL changes, race two exports to one destination, restore legacy and current archives, reject damaged or invalid data, refuse newer schemas, keep the original and rescue on replacement failure, retain STOP and disable automation on restart. Exercise the settings controls and require confirmed output shutdown before restore. | SQLite and Qt integration · M1-05 |
| Audio output selection | Select a concrete endpoint from Sound Settings and reopen the same Windows profile to verify the bound ID and mute. Simulate removal, another default, unexpected rebinding and return. Check mute before stop, detachment and no implicit playback. Verify old archives and persistence failures. | Qt/SQLite integration, simulated inventory events and Windows enumeration · M2-01 |
| Playback controller | Check capped fade-in, nonincreasing fade-out, source rejection, stale callbacks, cleanup failure and deadline enforcement while the GUI loop is blocked. Use a silent PCM WAV on Windows to observe actual Qt gain, mute, source clearance and deadline. Physical timing remains a hardware check. | Deterministic unit tests, Qt thread integration and Windows Qt Multimedia · M2-02 |
| Operator checks | Complete a calibration and save its verified limit. Verify bounded PCM, capped gain, fade and cutoff with the GUI blocked, cancellation, STOP before persistence and after restart, simulated unplug, rejection without verified gain, and reset on an output change. | QML, SQLite and Qt thread integration with simulated transport · M2-03 |
| Hardware playback | Verify actual unplug and reconnect behavior, STOP and timeout, unplug during calibration, audible fade, output loudness and device isolation. | Windows and PA hardware · M6 |
| Normalize | Quiet/loud pink noise and tones at multiple sample rates, high peaks, intersample peaks, short/silent data and corrupt WAV/MP3. Record I, TP, LRA with FFmpeg on the output. Accept −18 LUFS ±1 LU and TP ≤ −2 dBTP by default or report reject. | Actual FFmpeg integration/regression · M3 |
| Library and cache | Missing/changed source, corrupt inputs, failed worker, bounded retry, replace settings fingerprint invalidates cache, concurrent import, capacity and no original-source writes. | Integration/regression · M3 |
| Playlist playback | Exercise sequential and repeatable shuffle selection, persisted resume, history retention, unvalidated sources, late callbacks, STOP and invalidation during a break. Exercise QML import and playlist creation with real FFmpeg and offscreen Qt. | SQLite, Qt and fake output integration · M3 |
| Operator UI | Tab order, readable focus, contrast and theme, 1366×768 and 1920×1080, actual status and all onboarding gates. | Integration/interactive UAT · M4/M6 |
| Installation | Network disconnected, clean profile without runtime, startup after login, tray STOP, explicit exit, second process, upgrade, rollback and uninstall. | Windows integration · M5 |
| School PA | Test announcement and microphone priority, fade and volume calibration, STOP, battery/reboot, staff workflow and local access. | Physical acceptance only · M6 |
| Library selection | Exercise the modeless Windows Qt pickers with Ctrl and Shift, C: and D: sidebar navigation in both directions, cancellation, folder confirmation and STOP. Exercise recursive read-only import and denied subfolders in integration tests. | Windows Qt and automated catalog integration |
| Announcement and MIDI controls | Migrate v11/v12 profiles, name and select normalized announcements, learn and edit mappings, reject duplicates, suppress held and late packets, re-arm after reconnect, and exercise STOP and concurrent screen requests. Observe park/resume and one source per generation. | SQLite and transport/MIDI simulation, followed by physical controller acceptance |

## M0 commands

Run `uv run --locked ruff check .`, `uv run --locked ruff format --check .`,
`uv run --locked --extra dev pytest` and the [Windows build smoke](DEPLOYMENT.md).
Run the Qt tests with the offscreen platform and software scene graph. Offscreen
results support application behavior. Record interactive and physical results separately.
