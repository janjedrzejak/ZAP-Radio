# ADR 0003 · Offline normalization and validated cache

**Status** Implemented in M3. Acoustic calibration and distribution approval
are separate gates.

Normalize into a separate cache using FFmpeg two-pass loudnorm and validate the
delivered file with a third measurement. Prefer linear processing, allow only
validated artifacts and never fall back to source playback. Initial settings
are −18 LUFS, ±1 LU and maximum −2 dBTP. Actual PA calibration is separate.
## Pipeline

The worker reads only local MP3 and WAV. It records SHA-256, file size and
timestamps, probes metadata and performs an error-intolerant full decode.
Source files stay read-only. Source limits are 1 GiB and 30 minutes per track.
The worker rechecks the fingerprint after rendering.

Both passes start from stereo 48 kHz audio. The second pass requests linear
gain where possible and permits loudnorm's dynamic mode when the peak budget
requires it. It writes stereo 48 kHz signed 16-bit PCM with metadata stripped.
The nominal processing peak is 0.2 dB below the configured maximum. An
independent measurement of the actual delivered PCM must remain within
1 LU and meet the maximum true peak. The worker rejects unmeasurable,
truncated and out-of-tolerance renders. Targets may be set to −30 through
−12 LUFS and maximum true peak to −9 through −1 dBTP.

## Cache and playback

The cache key combines SHA-256, normalization settings, the tool build and
the PCM pipeline version. SQLite v7 stores the pending, working, ready and
failed states and validated metering. Background jobs retry transient
failures up to three attempts and recover interrupted attempts on startup.
An operator can recheck failures. A staged file is flushed and renamed in the
same directory. Publication uses a conditional transaction against the
source revision and active settings. Orphan and partial files are removed
on maintenance. The 2 GiB allocation reserves render space up front and
evicts the least recently used unpinned ready entries. Evicted tracks can be
rebuilt through the explicit retry action.

The operator progress counts distinct cache jobs. Successful and terminal
failed jobs count as completed. Pending retries keep the batch and playlist
edit lock active. The progress panel is shared across screens. Catalog
status changes update the affected rows in place and preserve sorting and
selection. The Windows worker runs its media subprocesses below normal
priority and uses one normalization filter thread.

At playback start the cache checks the source and artifact stamps again and
pins the artifact until mute and stop complete. Current playback authorization
also checks those stamps. Track transitions renew the schedule decision for
the same break and allocate a new generation only after confirmed shutdown
of the previous one. No transition starts in the fade-out interval. The
playback port uses the commissioned output and gain cap from M2. SQLite v8
stores playlist membership, an optional next-track resume cursor and up to
5,000 playback events for 90 days.

Renaming a playlist keeps its stable ID, order and timetable references.
Deleting it removes its memberships and leaves source tracks and past history
available. Timetable slots with that ID fail closed until reassigned. The UI
requires explicit confirmation and applies the normalization edit lock to
rename and delete.

## Tool provenance

- The P0 validation candidate pins FFmpeg-Builds Windows x64 LGPL shared
  `n8.1.4-54-gc9f829d653-20261231`. The [lock](../../packaging/ffmpeg-lock.json)
  records the archive, exact source and recipe revisions, and SHA-256 for each
  shipped file. Staging and freezing verify that pin. The installer records
  original and final signatures and the PE DLL import graph.
- The library worker launches both pinned tools with a five-second deadline
  per program. It suspends import/normalization on a startup or loader error
  and checks again on the operator's retry. Previously published PCM is
  subject to the same source, settings, build ID and artifact stamp rules.
  The new build ID invalidates the legacy toolchain's cache keys.
- Production redistribution requires the exact corresponding source,
  upstream build inputs and notices for the selected binary artifacts and
  the independently bundled Qt libraries. M5/M7 own that evidence. The
  CI bundle is a build validation artifact. [FFmpeg license guidance](https://ffmpeg.org/legal.html)

[FFmpeg loudnorm documentation](https://ffmpeg.org/ffmpeg-filters.html#loudnorm)

## Broadcast waveform

Read the selected, validated stereo 48 kHz signed 16-bit PCM file in one
background worker. Divide its frames evenly across up to 512 bins and capture
the minimum and maximum among both channels in each bin. The view maps each bin
to a fixed fraction of media duration. A candidate is published as one complete
immutable envelope and applies only to the same playback generation. The worker
checks the file stamp before and after the read and rejects unsupported format,
missing data, stale results and truncated PCM. It observes cancellation between
bins and releases its borrowed cache pin on every exit.

The waveform cache is memory-only and is cleared on exit. Its 64 entries of at
most 2,048 payload bytes each bound the cached payload to 128 KiB, plus keys,
the active QML representation and one temporary read buffer. Identity combines
the artifact's normalized cache filename (source digest, settings, tool build
and PCM version), its validated stamp and the waveform algorithm version. Source
changes, cache eviction and replacement cannot reuse a stale playback reference.
Failure only changes the waveform's display state.
