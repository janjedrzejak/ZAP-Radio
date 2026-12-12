# Architecture

## Boundaries and runtime topology

Qt Quick owns the views and translates operator input into typed application
commands. The Qt composition root wires the adapters. Core decisions depend on
domain models and ports for a timezone-aware clock, persistence, audio and
normalization. Scheduler and persistence unit tests can run without Qt. The Qt
thread owns the audio player, its output and rendering; worker processes and
bounded queues handle import, hashing, probes and normalization. Keep worker
results associated with the source fingerprint and job generation.

```mermaid
flowchart LR
  UI[Polish QML views] --> App[Application services]
  Clock[Clock port] --> Rules[Schedule evaluator]
  App --> Rules
  App --> Store[SQLite repository]
  App --> Audio[Single Qt Multimedia pipeline]
  App --> Worker[FFmpeg worker]
  Worker --> Cache[Validated audio cache]
  Cache --> Audio
```

The current `main` composes the QML shell, safety service, timetable storage,
audio device routing and Qt-independent runtime coordinator. The Qt timer drives
reconciliation, and the coordinator uses ports for time, data and audio.
The playback port owns Qt Multimedia and a monotonic timer on a dedicated
event loop. Audio starts muted on one selected endpoint and requires an
authorized generation, a validated local source and a positive gain cap.
The operator dashboard uses the same Warsaw boundary resolver as playback and
observes the active generation's media position and duration. Commissioning
combines the current timetable, the latest library readiness, the selected
route and its calibration with the persisted opt-in.
Keep QML in `ui` and distribution assets in `packaging` and `installer`.

The Windows adapter owns the system tray and optional current-user login
registration. Tray STOP calls the same controller action as the header.
Window hiding leaves the Qt event loop and scheduler running. Exit uses the
same shutdown and safety-session protocol as a visible close. The application
holds a named Windows mutex in addition to the per-profile lock so the
installer can require a clean exit before replacing files in the same session.

## Safety and time

STOP is monotonic for the current process until a validated explicit reset.
Mute and stop the app's single output synchronously before persistence or
background operations. Use a generation token to reject late player/worker
callbacks. Store STOP and disabled automation transactionally. An unconfirmed
write inhibits the current process. The durable open-session marker leads to a
recovery latch on the next startup. An explicit acknowledgement clears the lockout
with automation still disabled. An upgrade or configuration restore must preserve
STOP or latch recovery. The single-instance lock is per local application data
directory, with no age-based expiry for a long-running process. See the
[safety session protocol](adr/0004-local-persistence.md).

Recompute a desired state from a fresh aware instant and validated configuration.
Priority is emergency STOP, invalid/unsafe state, explicitly authorized timed
manual/calibration, then scheduled playback if automation and onboarding allow.
Use date replacement before the weekly schedule, half-open intervals `[start,end)`,
and stable occurrence IDs. Convert local boundaries to UTC and require each
wall-clock boundary to round-trip uniquely. Ambiguous or nonexistent boundaries
fail closed, with an operator-visible reason. Use system time for calendar
decisions and monotonic time for durations and fades. Arm a re-evaluation at the
next relevant boundary and reconcile periodically and on resume/device/calendar
changes. A detected time discontinuity invalidates the current playback command
before authorization is recalculated. The coordinator passes a monotonic
cutoff to the output adapter. The adapter must independently enforce it. Treat
an unresponsive process or OS as a hardware acceptance risk.

## Persistence

Use SQLite `PRAGMA user_version` with table and version changes in the same
`BEGIN IMMEDIATE` transaction. Close database connections deterministically,
enable foreign keys per connection, and reject future schemas and invalid
safety rows without replacing data. Default user database location is Qt
`AppLocalDataLocation` under the Windows profile. Store cache outside SQLite.
Schema v10 stores the singleton safety state, its active session, the local
timetable, the optional audio output selection and calibration limit, the
source catalog, normalization records, playlists and playback history.

| Entity | Relationship and constraints | Index and retention |
| --- | --- | --- |
| Safety state | One singleton with STOP, configured automation, recovery latch, active-session ID, output-bound STOP evidence and a commissioning fingerprint. STOP and recovery require automation off. | Primary key, retained indefinitely. |
| Settings and devices | Store one optional opaque output ID and its nullable calibrated gain cap. Use the live device label for display. | Singleton selection row. Changing the ID clears the cap. |
| Master output preference | Singleton linear amplitude percent and independent mute flag. The media loop owns application gain. No state transition grants playback. | Transactional SQLite write. Imported or migrated preferences start muted. |
| Tracks and fingerprints | Track has canonical local path, metadata, availability and source fingerprint. Fingerprint includes source size, time and content digest. | Unique canonical path, indexes for title/artist and readiness. Retain until removed, preserving minimal history. |
| Normalization results | Derive the cache key from the source digest and settings/format fingerprint. Store delivered metrics, file stamp, status and failure details. | Cache key and readiness/LRU index. Default cap 2 GiB and eviction of unpinned least-recently-used entries. |
| Playlists and members | Many-to-many tracks via ordered members. Keep stable positions; deleting a playlist referenced by a slot requires reassignment or disabling the slot. | Unique playlist name and playlist/position; index track reference. |
| Schedule slots and exceptions | Weekly slots and date-scoped replacements use half-open local-minute intervals. An exception with zero slots closes its date. Schema v3 stores a playlist ID before the catalog exists. Writes reject overlap, including disabled slots. | Primary keys on scope plus start minute and exception date. Replacement rows cascade on exception removal. |
| Playback events | Keep playlist and track display names with timestamp and event type. Preserve the snapshot when tracks are removed. | Index instant. Retain up to 5,000 events for 90 days. |
| Application events | Structured local diagnostics with reason code; scrub media metadata/paths from export. | Index timestamp; proposed 30 days plus rotating text logs with fixed file count and size. |

The configuration worker exports a verified SQLite snapshot. Restore stages and
validates the archive, preserves a rescue copy, then replaces the database
after confirmed output shutdown under the instance lock. A restored profile
starts with automation off and a recovery latch. Keep cache regenerable.
[Backup and restore protocol](adr/0004-local-persistence.md#configuration-backup-and-restore)

## Normalization and distribution

Probe local input with bounded processes, record loudnorm JSON for pass one, then
pass measured I, TP, LRA, threshold and offset into pass two. Prefer linear
processing where the peak budget permits it. Use a deterministic local PCM
candidate format, initially stereo 48 kHz WAV, pending M3 validation. Re-measure
the final PCM and reject invalid, silent or out-of-tolerance results. Verify the
source stayed unchanged, then publish the validated artifact atomically. Preserve
the original and bound retries, disk use and concurrency. Audio accepts only
validated cache references.

Use a Windows x64 one-folder bundle as the first packaging path. QML, platform
plugins and Qt runtime are local. Qt Multimedia backend dependencies and the
separate FFmpeg/FFprobe command-line toolchain need separate inventory and
verification. The M5 Inno Setup installer embeds the one-folder bundle.
Distribution remains subject to the licensing and clean-machine checks.
[Deployment and notices](DEPLOYMENT.md)

## Broadcast presentation

The clock observes the Warsaw timetable and the active monotonic grant through
the coordinator. Calendar planning, track time and authorized time are separate
readouts. The waveform worker borrows a cache pin and reads a bounded PCM envelope
for the active generation. The player supplies its sampled position, duration,
state and effective gain. Qt Quick uses these observations for display.

Master controls send the latest persisted amplitude and mute preference through
one service and the existing audio event loop. MUTE uses the synchronous
silencing path. See the [time and gain](adr/0002-safety-and-time.md),
[PCM cache](adr/0003-normalized-audio.md) and [storage](adr/0004-local-persistence.md)
decisions.
