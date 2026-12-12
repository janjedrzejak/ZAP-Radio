# Delivery roadmap

| Gate | Implementation order | Evidence required to close |
| --- | --- | --- |
| M0 · Foundation | Environment and personal repo; governance, PRD, ADRs and backlog; SQLite v1 and Polish shell; Windows CI. | Local lint, tests and bundle launch; private GitHub, branches, initial PR, issue milestones and a verified CI run. Record protection or its exact limitation. |
| M1 · Scheduling and safety | Schema and durable safety semantics; pure clock-based evaluator; weekly and exception storage; coordinator with fake audio; backup and restore. | Simulated school-day trace, STOP/restart tests, exact slot edges, DST, resume, time jumps and recovery/re-enable tests. Product Owner reviews M0 before work begins. |
| M2 · Audio | Device enumeration and selection; single Qt player; fade and capped gain; transitions; manual/test mode, output failure and immediate STOP. | Real Windows device smoke plus fake-backend tests at expiry, unplug, callbacks and STOP. Synthetic fixtures only until M3 gates playback. |
| M3 · Library and normalization | Background import/metadata and playlists; versioned worker and cache; validated normalized audio; skips, history and optional resume. | Synthetic FFmpeg corpus meets acceptance bands or rejects explicitly. Concurrency, invalidation, retry, capacity and source preservation tests. |
| M4 · Operator UI | Usability iterations; dashboard and management screens; wizard, settings and history; branding and themes. | Complete Polish UI with verified status sources. Keyboard and contrast checks, both target resolutions, approval of reference alignment and first-run gates. |
| M5 · Windows delivery | Tray, optional autostart, local data and logs; bundle external tools and notices; Inno Setup per-user installer. | Clean offline install and playback, upgrade and rollback, uninstall data behavior, single instance and autostart on supported Windows. |
| M5.5 · Professional broadcast experience | Six studio views in both themes, Warsaw clock and countdowns, validated PCM envelope, shared master fader and MUTE. | Review real UI against the approved references, pass existing safety checks and the M5.5 acceptance matrix, and rehearse the offline package and upgrade. [GitHub milestone](https://github.com/janjedrzejak/ZAP-Radio/milestone/9) |
| M6 · Pilot and acceptance | Simulated school day and failure injection; real output and school PA acceptance; volume calibration, UAT, fixes and operator guide. | Signed test evidence for PA microphone/announcement priority, safe loudness, usable STOP, recovery, staff acceptance and Product Owner approval. |
| M7 · Release | Freeze accepted changes, release notes, signed/hashed installers and distribution materials, approved PR to main, release tag. | Version 1.0.0, GitHub Release, repeatable installation and rollback evidence, approved license package and user documentation. |

Priorities and dependencies are in [BACKLOG.md](BACKLOG.md). Use [PROJECT_STATUS.md](PROJECT_STATUS.md)
to record current gate status and evidence.
