# Product requirements

## Purpose and audience

ZAP Radio automates music during authorized breaks at Zespół Szkół Technicznych
in Ostrów Wielkopolski. The installation is one Windows laptop with analog audio
connected to the existing PA amplifier. Operators are non-technical school staff.
The administrator configures the calendar, library, output and volume. The Product
Owner approves pilot and production use.

Playback should start and end according to the approved calendar, maintain a
consistent perceived loudness, and recover safely after interruption. Operate
offline without subscriptions, telemetry, APIs or administrator rights in normal
use. Control only the application's own audio. School bells, announcements,
microphones, emergencies and amplifier priority remain separate systems.

## P0 safety and scheduling

| ID | Requirement and acceptance |
| --- | --- |
| S-01 | Evaluate current desired playback continuously with an injectable clock, weekly schedule, date override and safety state. Start within the permitted interval, fade before the end, and have no audio at the end under normal operation. |
| S-02 | Allow independent weekday slots with name, playlist, start, end and enabled state, plus copying between days. Reject invalid or overlapping slots atomically. Use Europe/Warsaw by default. |
| S-03 | Support date overrides for holidays, school holidays, exams and events. An override closes the day or replaces its slots. Persist the complete configuration locally. |
| S-04 | Recompute after launch, resume and clock adjustment. Restart during lessons stays silent; restart during a break may resume within that break if checks pass. Prevent duplicate sessions and account for daylight saving time. Reject unresolvable slot boundaries. |
| S-05 | STOP immediately mutes this output, stops the player, cancels transitions, persists lockout and disables automation. It is available on every screen and in the tray. A deliberate operator action is required to clear the lockout and re-enable automation. STOP also overrides manual playback and calibration. |
| S-06 | Silence on invalid state, unhealthy storage, missing selected output or missing validated cache files. Prevent multiple application instances. Migrations, backup, restore and recovery preserve safety state or place automation in a disabled, locked condition pending review. |
| S-07 | Limit manual and calibration sessions in duration, require explicit activation, display current mode and enforce calibrated volume limits. Use a single output stream with bounded fade-in and fade-out, and stop on output loss without implicit fallback. |

## P0 audio and library

| ID | Requirement and acceptance |
| --- | --- |
| A-01 | Import selected MP3 and WAV files in one background job, or recursively import a folder from an available local drive. Support Ctrl and Shift selection and drive navigation without typing paths. Keep STOP available during selection. Cancellation leaves the catalog unchanged. Report inaccessible folders and preserve source bytes. |
| A-02 | Manage multiple playlists, sequential or shuffled playback, text search and removal from the catalog without deleting source audio. Record playback history and optionally retain a playlist cursor between breaks. |
| A-03 | Measure integrated loudness, true peak and loudness range with FFmpeg using the EBU R128 / ITU-R BS.1770 approach. Run two-pass loudnorm with first-pass measurements, then independently measure the final encoded/resampled artifact. |
| A-04 | Default target −18 LUFS and true peak limit −2 dBTP. Configure loudness target and maximum volume. Accept within ±1 LU and at or below the true peak limit; reject or flag everything else. Preserve dynamics as far as acceptance permits. No uncontrolled real-time gain. |
| A-05 | Manage a bounded reproducible cache keyed by source fingerprint, normalization settings, format and pipeline version. Process and retry in the background. Report error and readiness. Neither scheduled nor manual user music can play from an unverified source or stale/failed cache artifact. |
| A-06 | Let the administrator explicitly select the audio output and calibrate master volume under a configured cap. Monitor device changes and player failures; cancel obsolete track transitions. Test offline on actual Windows audio and the school PA. |
| A-08 | Pause and resume music inside the same authorized break. Keep the break clock running, restore the saved media offset after revalidation and discard the offset on STOP or grant expiry. Pausing automation remains a separate action. |
| A-09 | Prepare and name multiple announcements from local MP3 or WAV sources. Keep one selected as the dashboard quick announcement. Normalize every announcement and start it only within the authorized scheduled grant, with enough time left, on the same calibrated output after confirmed music shutdown. Restore music to its saved offset only when authorization still holds. Record the outcome and apply the existing MUTE, cap and deadline. |
| A-10 | Continue each playlist from the track after its last observed start, including after a restart. Enable continuation for new playlists and on upgrade, with a per-playlist opt-out. |
| A-11 | Allow the operator to disable loudness correction for music. Convert at the original level and independently verify the delivered PCM and peak limit before use. Changing mode cancels an active render, invalidates the previous playback authorization and preserves read-only source media. Keep announcements normalized. |

## P1 operator interface and Windows deployment

| ID | Requirement and acceptance |
| --- | --- |
| U-01 | Polish dashboard shows date/time, playback mode, automation state, current and next break, remaining time, current track/progress, assigned playlist, master volume, normalization, library readiness, today's slots and observed system health. Clearly distinguish scheduled, silent, manual, paused, STOP and error states. |
| U-02 | Provide Pulpit, Harmonogram, Biblioteka muzyki, Ustawienia dźwięku, Historia emisji and Ustawienia systemu. Keep STOP visible across views. Use keyboard navigation, strong contrast, legible controls and light/dark themes at 1366×768 and 1920×1080. Separate advanced settings from routine operations. |
| U-03 | Use local official ZST logo and Segoe UI or system font. Use ZAP Radio and “Muzyka we właściwym czasie.” Primary #32618D, navy #152B43, gray #858585, light #F3F6FA and white #FFFFFF with semantic green and red. Use the HTML and PDF references when provided. |
| U-04 | Open directly to the dashboard. The optional Automation panel suggests settings that still need attention and links to them independently. The operator can use the application while automation is off. Scheduled broadcasting requires valid commissioning and explicit consent. Reuse valid saved calibration and STOP evidence after a clean restart. Optional Windows autostart is available in System Settings. |
| U-05 | M5.5 uses the studio palette and six approved view references. Display the Europe/Warsaw clock, actual emission state, separate planned and authorized countdowns, and real waveform from validated PCM. Rendering and navigation cannot authorize playback. |
| U-06 | List editable Windows MIDI mappings by device, channel, message family and note/CC number. Learn a physical button without executing any action and reject duplicate signals per device. Assign a specific announcement, pause or resume using the same authorized actions as the screen. Suppress held and reconnect events. Preserve the previous quick announcement and mapping on migration. |
| U-07 | Show the remaining day's track list grouped by scheduled breaks, with Warsaw entry time, title, artist, full duration and planned duration for cuts. Highlight the observed start of current music, label projected starts and flag projections that depend on resuming from pause. Use the actual selection rules without playing audio or saving cursors. |
| A-07 | M5.5 provides a shared relative master amplitude and independent MUTE. Preserve the calibrated cap, finite trials, STOP, output selection and the independent audio deadline. On uncertain persistence, inhibit output and require recovery. |
| W-01 | Provide per-user Windows data, tray and tray STOP, minimize-to-tray, explicit exit and optional startup after login. Preserve user data on upgrade; require a deliberate choice on uninstall. Document power, sleep, lid, notification, output and restart settings. |
| W-02 | Ship an offline Windows installer including runtime and FFmpeg. Use bounded logs, safe recovery, configuration backup and restore, and license notices. Preserve operator data when distributing diagnostics and keep local history bounded. |

## Acceptance and release

Successful tests include boundary and missed ticks, sleep/resume, DST, clock
changes, corrupt source and database, STOP across restart, device unplug, two
instances, no internet, backup/restore and real FFmpeg measurement. A clean
Windows installation, rollback, volume calibration, real PA announcement and
microphone priority, and signed-off staff UAT are required before version 1.0.0.
The application STOP cannot establish the hardware announcement priority.
No deployment to the school computer without explicit Product Owner approval.

Open operational inputs include the approved timetable, event policies, Windows
edition and output hardware, acoustic calibration and pilot participants.
