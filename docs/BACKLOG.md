# Implementation backlog

P0 blocks the relevant gate. P1 covers operator-facing requirements needed before
production. Complexity estimates use S (up to one engineering day), M (two to
three) and L (four to seven), excluding reviews and hardware access. Dependencies
refer to acceptance unless noted. Work from the highest-priority unblocked issue
inside the approved milestone. Current execution status and GitHub links belong
in [PROJECT_STATUS.md](PROJECT_STATUS.md).

The 25 entries below are published in the GitHub repository under their
corresponding M0–M7 milestones. Use the issue ID to match the local entry to its
GitHub title. [GitHub Issues](https://github.com/janjedrzejak/ZAP-Radio/issues) ·
[GitHub milestones](https://github.com/janjedrzejak/ZAP-Radio/milestones)

**M1 implementation** [M1-01 safety session](tasks/M1-01.md) ·
[M1-02 schedule persistence](https://github.com/janjedrzejak/ZAP-Radio/pull/28) ·
[M1-03 playback authorization](https://github.com/janjedrzejak/ZAP-Radio/pull/29) ·
[M1-04 runtime reconciliation](https://github.com/janjedrzejak/ZAP-Radio/pull/30) ·
[M1-05 configuration backup and restore](https://github.com/janjedrzejak/ZAP-Radio/issues/10).

## M0-01 · Establish personal GitHub repository

- **Business objective** Provide a private collaboration space.
- **Technical scope** Verify personal owner, existing history, main/develop and protection eligibility.
- **Priority** P0
- **Dependencies** None
- **Acceptance criteria** Private visibility and branch policy are evidenced; existing content is preserved.
- **Test requirements** Inspect branches, account, visibility and branch protections.
- **Estimated complexity** S
- **Definition of Done** Repository and branch evidence recorded and settings verified where eligible.

## M0-02 · Record product and engineering baseline

- **Business objective** Make delivery criteria reviewable.
- **Technical scope** Define PRD, ADRs, roadmap, backlog, risks, test and deployment plans.
- **Priority** P0
- **Dependencies** None
- **Acceptance criteria** All required areas have an owner or gate and traceable acceptance.
- **Test requirements** Review requirements against the charter and validate internal links.
- **Estimated complexity** M
- **Definition of Done** Commit the baseline and record documentation status.

## M0-03 · Bootstrap SQLite and Polish desktop shell

- **Business objective** Provide a safe executable preview.
- **Technical scope** Create transactional v1 storage, persistent STOP, launch lock, six views and local themes.
- **Priority** P0
- **Dependencies** M0-02
- **Acceptance criteria** QML launches silently; STOP is visible and survives restart; errors remain safe.
- **Test requirements** Run migration, STOP, invalid DB, instance lock and QML integration tests.
- **Estimated complexity** M
- **Definition of Done** Commit shell, tests, licensing notes and status.

## M0-04 · Validate local Windows build and checks

- **Business objective** Establish repeatable validation.
- **Technical scope** Pin tooling and transitives; implement Ruff, pytest and PyInstaller startup validation.
- **Priority** P0
- **Dependencies** M0-03
- **Acceptance criteria** Windows validation builds and launches the frozen executable.
- **Test requirements** Run source and frozen smoke tests through instance initialization and collect versions and counts.
- **Estimated complexity** M
- **Definition of Done** Commit workflow and record local Windows evidence.

## M0-05 · Publish foundation PR and milestone backlog

- **Business objective** Make the foundation and delivery queue reviewable on GitHub.
- **Technical scope** Push branches, create M0–M7 milestones and issues, and open the foundation PR.
- **Priority** P0
- **Dependencies** M0-01, M0-04
- **Acceptance criteria** Links correspond to the private repository; CI reports a head-SHA result.
- **Test requirements** Check duplicate issues, milestone assignment, PR base/head and workflow status.
- **Estimated complexity** M
- **Definition of Done** Record verified GitHub links and CI result.

## M1-01 · Make safety persistence fail closed at startup

- **Business objective** Keep the school silent following a failed emergency action.
- **Technical scope** Persist unique safety sessions and recovery lockouts in SQLite v2. Expose confirmed STOP and storage errors separately. Acknowledging a lockout leaves automation disabled.
- **Priority** P0
- **Dependencies** M0-03, Product Owner review
- **Acceptance criteria** Unknown or unprovable state is locked; STOP wins and survives restart.
- **Test requirements** Test v1 migration, process termination across commit, SQLite writer contention, future/corrupt states and STOP precedence.
- **Estimated complexity** M
- **Definition of Done** Meet the task-specific DoD in the linked implementation brief.

## M1-02 · Persist validated weekly and exceptional schedules

- **Business objective** Represent the school's actual timetable.
- **Technical scope** Add scoped weekday and replacement slots, calendar categories, copy-day and constraints.
- **Priority** P0
- **Dependencies** M1-01
- **Acceptance criteria** Atomic writes reject overlap and invalid windows; overrides are date-specific.
- **Test requirements** Test adjacent, overlapping, reversed and disabled periods; transaction rollback.
- **Estimated complexity** M
- **Definition of Done** Commit the schedule migration on top of schema v2 with acceptance evidence.

## M1-03 · Evaluate deterministic playback authorization

- **Business objective** Start and stop on authorized time windows.
- **Technical scope** Implement pure desired-state evaluator and timezone-aware clock port.
- **Priority** P0
- **Dependencies** M1-01, M1-02
- **Acceptance criteria** Half-open intervals, fade lead, Warsaw DST rules, close/replace precedence and reason codes.
- **Test requirements** Test boundaries, lessons, holidays, missing playlist and ambiguous/nonexistent boundaries.
- **Estimated complexity** L
- **Definition of Done** Commit evaluator and full decision matrix.

## M1-04 · Reconcile runtime state with a simulated school day

- **Business objective** Recover correctly after interruptions.
- **Technical scope** Implement coordinator with fake audio, occurrence IDs, clock discontinuity and resume events.
- **Priority** P0
- **Dependencies** M1-03
- **Acceptance criteria** Ticks and resume invalidate stale commands; STOP and slot end win; one session per occurrence.
- **Test requirements** Simulate startup during lesson/break, missed ticks, sleep gaps, time jumps and duplicate events. Verify the Qt timer and STOP write ordering with SQLite and a fake output port.
- **Estimated complexity** L
- **Definition of Done** Commit timestamped simulation and coordinator acceptance tests.

## M1-05 · Back up and safely restore configuration

- **Business objective** Recover the timetable and settings safely.
- **Technical scope** Export a verified SQLite snapshot in the background. Restore under the profile lock after output shutdown, with one rolling rescue copy.
- **Priority** P0
- **Dependencies** M1-01, M1-02
- **Acceptance criteria** Restore is atomic at the file boundary, keeps automation disabled, preserves a confirmed STOP and requires review. STOP remains available during backup. Recovery actions stay readable in both application themes.
- **Test requirements** Cover committed WAL changes, concurrent export, a denied destination and retry, legacy, partial, corrupt and future archives, replacement failure and Qt shutdown ordering.
- **Estimated complexity** M
- **Definition of Done** Commit recovery tests and operator-facing error behavior.

## M2-01 · Select and monitor a single Windows audio device

- **Status** Integrated into `develop` through [PR #33](https://github.com/janjedrzejak/ZAP-Radio/pull/33).
- **Business objective** Prevent playback on unintended devices.
- **Technical scope** Add selection in Sound Settings, persist the exact output ID and monitor it through Qt Multimedia.
- **Priority** P0
- **Dependencies** M1-04
- **Acceptance criteria** Missing or changed output mutes, stops and detaches the player before the handler returns. A returning endpoint binds muted. Default-device changes never select another output.
- **Test requirements** Confirm real Windows enumeration and persistence after restart with mute on. Test simulated unplug, default changes, reconnect, failed persistence and archive compatibility.
- **Estimated complexity** L
- **Definition of Done** Commit adapter and record real/simulated evidence separately.

## M2-02 · Enforce capped gain, fades and immediate STOP

- **Status** Integrated into `develop` through [PR #34](https://github.com/janjedrzejak/ZAP-Radio/pull/34).
- **Business objective** Keep playback controlled and silence decisive.
- **Technical scope** Add a dedicated Qt media loop, one active player generation, monotonic fades, capped gain and mute-first STOP. Resolve sources through a validated catalog port.
- **Priority** P0
- **Dependencies** M2-01
- **Acceptance criteria** No overlap, no playback after deadline, stale callbacks ignored.
- **Test requirements** Test gain trajectories, stale callbacks, deadline with a blocked GUI, route loss and mute-first STOP. Observe the actual Qt output with a silent WAV on Windows.
- **Estimated complexity** L
- **Definition of Done** Commit audio controller and measured integration results.

## M2-03 · Add limited manual and calibration sessions

- **Status** Integrated into `develop` through [PR #35](https://github.com/janjedrzejak/ZAP-Radio/pull/35). Physical output and PA acceptance remain in M6.
- **Business objective** Support safe operator checks and calibration.
- **Technical scope** Explicit mode, finite duration, synthetic calibration source and cap enforcement.
- **Priority** P0
- **Dependencies** M2-02
- **Acceptance criteria** Only an explicit start issues a time-limited generation. STOP prevents both modes and expiry mutes and stops. A completed calibration can save a capped value for its exact output. Manual checks require a saved value.
- **Test requirements** Test expiry, cancel, volume caps and unplug during calibration.
- **Estimated complexity** M
- **Definition of Done** Commit modes and grant model.

## M3-01 · Import and verify source files in the background

- **Status** Integrated into `develop` through [PR #36](https://github.com/janjedrzejak/ZAP-Radio/pull/36).
- **Operator follow-up** Select multiple MP3 and WAV files with Ctrl or Shift and submit them in one background import. Cancel leaves the catalog unchanged and STOP stays accessible while the picker is open.
- **Business objective** Make local MP3/WAV usable without changing source files.
- **Technical scope** File/folder import, fingerprints, metadata, corruption and missing-file status.
- **Priority** P0
- **Dependencies** M1-01
- **Acceptance criteria** Catalog is responsive; sources remain unchanged; stale revisions are invalidated.
- **Test requirements** Generate metadata fixtures; verify read-only import, deletion and change detection.
- **Estimated complexity** L
- **Definition of Done** Commit catalog and regression coverage.

## M3-02 · Normalize audio with FFmpeg and validate final peaks

- **Status** Integrated into `develop`. Pinned Windows tools and synthetic-corpus results are documented in [ADR 0003](adr/0003-normalized-audio.md).
- **Business objective** Make tracks play at consistent perceived loudness.
- **Technical scope** Pin audited FFmpeg/FFprobe and implement measured two-pass loudnorm with final measurement.
- **Priority** P0
- **Dependencies** M3-01
- **Acceptance criteria** Pass only files within −18 LUFS ±1 LU and ≤ −2 dBTP by default; report rejection.
- **Test requirements** Measure actual FFmpeg outputs from quiet/loud/peaky/corrupt audio fixtures.
- **Estimated complexity** L
- **Definition of Done** Commit process runner, acceptance tests and tool provenance.

## M3-03 · Bound normalization jobs and reproducible cache

- **Status** Integrated into `develop`. Capacity, interrupted jobs, retries and stale results are exercised in cache integration tests.
- **Operator follow-up** Report batch progress, block playlist mutations through retries, and update track status without resetting the catalog view.
- **Business objective** Maintain predictable disk use and recover jobs.
- **Technical scope** Bounded retries, cache keys, atomic publish, cleanup and LRU with active pins.
- **Priority** P0
- **Dependencies** M3-02
- **Acceptance criteria** Source/settings revision invalidates cache; partial results never become playable.
- **Test requirements** Test crash, retry, disk-full, stale worker completion and capacity.
- **Estimated complexity** L
- **Definition of Done** Commit queue and cleanup tests with quota evidence.

### M3-03 follow-up · Optional loudness correction

- **Scope** Add a persisted option to prepare tracks at their original level.
  Keep the verified PCM requirement and peak ceiling. Abort an active render
  when the operator changes the recipe and validate work for the selected mode.
- **Acceptance** Check original-level rendering, over-limit rejection,
  preference migration, restart, cache separation and operator controls.
  [Develop PR #50](https://github.com/janjedrzejak/ZAP-Radio/pull/50) ·
  [Main PR #51](https://github.com/janjedrzejak/ZAP-Radio/pull/51)

## M3-04 · Play validated playlists and record history

- **Status** Integrated into `develop`. Scheduled transitions use simulated transport during integration tests. Physical acceptance remains M6.
- **Review follow-up** Display artist and playlist memberships, sort the catalog by title, duration or artist, and persist sequential order through drag or keyboard.
- **Operator follow-up** Rename and remove playlists, show the selected playlist, and display memberships as tags with explicit add and remove labels.
- **Business objective** Provide reliable music playback and accountability.
- **Technical scope** Multiple playlists, sequence/shuffle, skips, optional cursor resume and bounded events.
- **Priority** P0
- **Dependencies** M2-02, M3-03
- **Acceptance criteria** Only current validated cache entries play; empty or invalid playlist stays silent.
- **Test requirements** Test skips, history, resume, deterministic shuffle and end/cancel races.
- **Estimated complexity** L
- **Definition of Done** Commit track transitions and retention tests.

### M3-04 follow-up · Broadcast queue and controls

- **Status** Open for review against the M5.5 integration baseline.
  [PR #50](https://github.com/janjedrzejak/ZAP-Radio/pull/50)
- **Scope** Persist and project the per-playlist queue, add music pause and resume,
  add a prepared announcement, and let one USB MIDI button request the same action.
- **Acceptance** Verify ABC across cutoff and restart, alternating playlists,
  shuffle and sequence edits, invalidated media, schedule exceptions, STOP and
  source isolation, MIDI edge filtering, and the Warsaw dashboard queue.
- **Hardware gate** Verify one real controller with learn, hold, release,
  disconnect and reconnect. Verify PA priority and the acoustic cutoff in M6.
  [Original issue #18](https://github.com/janjedrzejak/ZAP-Radio/issues/18)

## M4-01 · Finish dashboard and accessible navigation

- **Status** Implemented and locally verified. [Acceptance](tasks/M4-01-03.md#m4-01-dashboard-and-navigation)
- **Business objective** Let operators understand current and upcoming playback at a glance.
- **Technical scope** Wire runtime status, break, playlist, volume, track progress, schedule, readiness and real health.
- **Priority** P1
- **Dependencies** M1-04, M2-03, M3-04
- **Acceptance criteria** Six screens, global STOP, clear mode distinctions, the theme switch at the bottom of the left navigation, and both target sizes.
- **Test requirements** Verify keyboard flow, contrast, status transitions and reference alignment.
- **Estimated complexity** L
- **Definition of Done** Commit reviewed UI with acceptance screenshots and accessible labels.

## M4-02 · Build schedule, library, history and settings views

- **Status** Implemented and locally verified. [Acceptance](tasks/M4-01-03.md#m4-02-operator-views)
- **Business objective** Support routine changes without technical tools.
- **Technical scope** Calendar edits/copy, import/search/removal, playlists, history and advanced settings.
- **Priority** P1
- **Dependencies** M1-05, M3-04, M4-01
- **Acceptance criteria** All operators' actions have immediate accessible feedback; validation prevents unsafe entries.
- **Test requirements** Test editing, imports, empty/error states, filters, themes and backup access.
- **Estimated complexity** L
- **Definition of Done** Commit verified views and operator guide changes.

## M4-03 · Require first-run commissioning before automation

- **Status** Implemented and locally verified. [Acceptance](tasks/M4-01-03.md#m4-03-commissioning)
- **Operator follow-up** Keep the activation button visible and identify an incomplete, running or confirmed STOP trial before opt-in.
- **Business objective** Prevent uncalibrated or misconfigured auto playback.
- **Technical scope** Wizard combines output, import, normalization, timetable, calibration, STOP check and opt-in.
- **Priority** P0
- **Dependencies** M2-03, M3-04, M4-02
- **Acceptance criteria** Persist validated prerequisites and expose ready state only after completion.
- **Test requirements** Test first start, interrupted wizard, invalidated prerequisite and deliberate activation.
- **Estimated complexity** L
- **Definition of Done** Commit the wizard with full gate tests.

## M5-01 · Integrate Windows tray, startup and diagnostics

- **Status** Implemented. Native tray and isolated HKCU operations were verified on Windows 10. [Acceptance](tasks/M5-01-02.md#m5-01-desktop-operation)
- **Business objective** Keep the service available during the school day.
- **Technical scope** Tray, minimize/exit choices, tray STOP, optional per-user autostart and log rotation.
- **Priority** P1
- **Dependencies** M4-03
- **Acceptance criteria** Global settings are untouched; exit stops playback and optional startup is reversible.
- **Test requirements** Verify tray/STOP, exit, logout/login and bounded logs on Windows.
- **Estimated complexity** M
- **Definition of Done** Commit platform adapters and practical evidence.

## M5-02 · Create the offline Inno Setup distribution

- **Status** Installer candidate built. Final clean-machine and distribution checks remain pending. [Acceptance](tasks/M5-01-02.md#m5-02-installer)
- **Business objective** Install on a clean Windows workstation without developer tools.
- **Technical scope** Bundle Qt and FFmpeg binaries, inventory, sources/notices, per-user installer and checksums.
- **Priority** P0
- **Dependencies** M3-02, M5-01
- **Acceptance criteria** Install/upgrade/rollback/uninstall preserve intended user data and work offline.
- **Test requirements** Use clean Windows without Python/FFmpeg; test replacement and installer paths.
- **Estimated complexity** L
- **Definition of Done** Commit installer sources, reproducible build recipe and license inventory.

## M5.5-01 · Professional broadcast UI

- **Issue** [#44](https://github.com/janjedrzejak/ZAP-Radio/issues/44)
- **Priority** P1
- **Dependencies** M5-01, M5-02 integration
- **Acceptance** Six Polish views, official ZST logo, both themes, global STOP, keyboard access, and evidence against the approved mockups at supported sizes.
- **Operator review** Bring the layout, controls and visual hierarchy closer to the six approved references. Review the [refined gallery](ux/evidence/m5.5-refinement/README.md) with the visual follow-up in the M5.5 PR.
- **Startup follow-up** Open the dashboard directly and load the commissioning wizard on demand. On a clean restart, retain the saved calibration, confirmed STOP and automation setting subject to existing revalidation.
- **Automation panel follow-up** Show outstanding setup suggestions in any order. Keep explicit opt-in and revalidation for scheduled broadcasting. Build the Windows 0.1.0.10 validation installer.

## M5.5-02 · Broadcast clock

- **Issue** [#43](https://github.com/janjedrzejak/ZAP-Radio/issues/43)
- **Priority** P1
- **Dependencies** M5.5-01, M1-03, M1-04
- **Acceptance** Warsaw local clock, configured next break, active authorized deadline and timed trial labels. Test DST, exceptions, resumed operation and expired grants.

## M5.5-03 · Audio waveform

- **Issue** [#42](https://github.com/janjedrzejak/ZAP-Radio/issues/42)
- **Priority** P1
- **Dependencies** M5.5-02, M3-03
- **Acceptance** Bounded rendering of the active validated PCM, current position, track timing and an in-track scheduled cutoff. Test worker cancellation, stale completions, artifact loss and pin lifecycle.

## M5.5-04 · Master output fader and MUTE

- **Issue** [#45](https://github.com/janjedrzejak/ZAP-Radio/issues/45)
- **Priority** P0
- **Dependencies** M5.5-01, M2-02, M2-03
- **Acceptance** One shared master setting, durable mute-first behavior, cap and fade, independent deadlines, finite trial behavior, fail-closed persistence and verified Windows upgrade.
- **Operator review** Preserve the pointer's grab point and keep the handle responsive while the shared setting is being saved. Verify drags in both views with a delayed preference write.

The Product Owner approved the M5.5 source baseline for integration and
promotion. [Integration PR #46](https://github.com/janjedrzejak/ZAP-Radio/pull/46) ·
[Acceptance evidence](tasks/M5.5.md) · [Post-M7 wishlist](WISHLIST.md)

## M3-01 and M3-04 follow-up · Library selection and broadcast controls

- **Dependencies** [Library import PR #49](https://github.com/janjedrzejak/ZAP-Radio/pull/49)
  and [broadcast controls PR #50](https://github.com/janjedrzejak/ZAP-Radio/pull/50).
- **Scope** One background import for a multi-file selection. Select a folder
  across local Windows drives, recurse into readable subfolders and report
  access failures. Keep STOP available in both pickers.
- **Acceptance** Name multiple normalized announcements and retain the quick
  screen action. List, learn, edit and delete mapped announcement, pause and
  resume actions. Migrate the current recording and binding. Preserve STOP,
  the authorized break and the single audio source during action dispatch.
- **Evidence** [Project status](PROJECT_STATUS.md#library-selection-and-midi-follow-up).
  Physical controller and school PA acceptance remain in M6.

## M6-01 · Run full school-day and failure rehearsal

- **Business objective** Prove recovery and timing before the school pilot.
- **Technical scope** Replay school-day and failures on the Windows candidate, including offline, sleep and unplug.
- **Priority** P0
- **Dependencies** M5-02, M5.5 acceptance
- **Acceptance criteria** All P0 scenarios meet traceable acceptance or create blocking defects.
- **Test requirements** Retain automated and real-device evidence with environment details.
- **Estimated complexity** L
- **Definition of Done** Commit test report and close blocking defects.

## M6-02 · Verify PA, calibration and staff acceptance

- **Business objective** Protect lessons, announcements and operators on site.
- **Technical scope** Witness amplifier, microphone and bell priority; calibrate and run staff UAT.
- **Priority** P0
- **Dependencies** M6-01, Product Owner deployment approval
- **Acceptance criteria** School staff sign off after STOP, volume, priority, offline operation and routine workflows.
- **Test requirements** Run approved physical protocol and record outcomes without personal data in Git.
- **Estimated complexity** L
- **Definition of Done** Obtain hardware and staff acceptance and update Polish guide.

## M7-01 · Release approved version 1.0.0

- **Business objective** Deliver a supported production version.
- **Technical scope** Finalize changelog, notices, rollback guide, release branch, main PR, signed or hashed artifact.
- **Priority** P0
- **Dependencies** M6-02
- **Acceptance criteria** Stable main, approved checks, tag 1.0.0 and private GitHub Release.
- **Test requirements** Recheck installer and rollback, verify checksums and release download.
- **Estimated complexity** M
- **Definition of Done** Publish approved release and document evidence and support path.
