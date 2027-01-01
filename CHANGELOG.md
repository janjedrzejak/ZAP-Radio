# Changelog

## Unreleased

- Require the system-provided x64 Visual C++ runtime for installer 0.1.0.15.
  Check it before installation, show the official Microsoft download when
  needed and remove legacy app-local runtime copies on upgrade.

- License the original project code and documentation under MIT. Default the
  0.1.0.14 Windows validation installer to no school logo and include project
  and third-party source references. Keep tray controls with a generic icon.

- Pin and verify the Windows FFmpeg archive and its shipped binaries, record
  DLL imports and signatures, and support Authenticode for the per-user
  installer, uninstaller and selected payload files.
- Diagnose unavailable media tools on the background library worker, stop
  affected import batches and allow explicit recovery. Exercise installed
  synthetic-media import and validated normalization in the 0.1.0.13 installer
  rehearsal. [#54](https://github.com/janjedrzejak/ZAP-Radio/issues/54)


## 0.1.0-dev

- Define delivery milestones, product requirements and safety acceptance criteria.
- Add a Polish Qt Quick shell with local ZST branding, light and dark themes and a persistent emergency lockout.
- Bootstrap versioned local SQLite storage with disabled automation by default.
- Add application instance locking, smoke tests and a Windows build validation workflow.
- Fix an interactive Windows startup crash and exercise instance locking in source and packaged smoke tests.
- Preserve STOP across schema migration and require recovery after unverified termination or an uncertain safety write.
- Store weekly timetables and local-date exceptions atomically, with validation for invalid and overlapping slots.
- Evaluate authorization and fade timing deterministically with an injectable clock, Warsaw time-zone rules and fail-closed safety and playlist checks.
- Reconcile the schedule on desktop pulses, invalidate stale playback commands and exercise a full school day with simulated output.
- Move the theme switch to the bottom of the left navigation.
- Export verified configuration backups and restore them with a rescue copy, preserved STOP and disabled automation.
- Keep the emergency STOP button within view at the minimum window width.
- Report denied backup destinations immediately and reopen the folder picker in Documents.
- Keep backup and restore button labels readable in both application themes.
- Save and monitor one explicitly selected audio output. Mute and detach it on loss without falling back to the Windows default.
- Control one playback generation with a gain cap, monotonic fades and mute-first STOP on a dedicated media thread.
- Add timed manual and calibration checks with locally generated audio, a per-output gain limit and explicit lockout acknowledgement.
- Catalog and verify local MP3 and WAV without modifying source files.
- Measure two-pass FFmpeg renders and their final PCM output using the pinned Windows tools.
- Run normalization in the background with bounded retries, atomic publication and a size-limited cache.
- Select validated tracks for sequential or shuffled playlists, preserve an optional resume cursor and record bounded playback history.
- Default to the dark theme and keep library and audio fields readable in either theme. Display playlist membership and artists, sort the catalog and persist the order of tracks moved by drag or keyboard.
- Show normalization progress across screens, lock playlist edits until the batch finishes and reduce contention between background processing and the catalog UI.
- Rename and delete playlists in the library. Show the selected playlist and distinguish track memberships with tags and explicit add/remove actions.
- Show the Warsaw clock, effective breaks, current track progress, loudness limit and live health on the operator dashboard. Add a keyboard STOP shortcut.
- Edit and copy weekly breaks, maintain date exceptions, filter the latest emission events and keep normalization controls under advanced system settings.
- Require a validated timetable and playlists, a calibrated output, a confirmed STOP trial and deliberate opt-in before automation. Revoke authorization when a prerequisite fails.
- Keep the commissioning activation button visible and explain when a STOP trial is running, accepted or needs to be retried.
- Add Windows tray controls for show, hide, emergency STOP and clean exit, optional startup for the current account, and a bounded local diagnostic log.
- Build an offline per-user Inno Setup package with replaceable runtime libraries, source and license notices, SHA-256 inventories, and an isolated install, upgrade, rollback and uninstall rehearsal.

- Introduce the six-view broadcast workspace with the official ZST logo, studio themes, shared status and persistent STOP.
- Show a Warsaw clock, planned next-break countdown and active grant deadline on the broadcast dashboard.
- Display the active validated PCM envelope, media time and a scheduled cutoff that falls within the advancing track.
- Add a shared calibrated master amplitude fader and independent MUTE. SQLite v10 migrates and restores preferences muted.
- Refine the six broadcast views against the approved mockups with a shared studio header, full weekly overview, aligned catalog and history columns, and dedicated master console.
- Keep the MASTER handle under the grabbed point during mouse drags and preserve its requested position while preferences are saved.
- Open the dashboard directly and show the automation wizard only on request. Reuse valid saved calibration and STOP evidence on clean restarts.
- Replace the automation wizard's sequence with independent suggestions for missing settings and retain deliberate authorization for scheduled broadcasting.
