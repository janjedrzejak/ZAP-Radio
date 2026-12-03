# ADR 0003 · Offline normalization and validated cache

**Status** Accepted approach. Executable versions, tolerances in the source test
corpus and candidate format are validated in M3.

Normalize into a separate cache using FFmpeg two-pass loudnorm and validate the
delivered file with a third measurement. Prefer linear processing, allow only
validated artifacts and never fall back to source playback. Initial settings
are −18 LUFS, ±1 LU and maximum −2 dBTP. Actual PA calibration is separate.
Key cache entries by a source fingerprint and settings/pipeline fingerprint.
Bound capacity, pin active entries, publish atomically and retain rejection reasons.
Use one Qt playback stream and the calibrated gain cap.

[FFmpeg loudnorm documentation](https://ffmpeg.org/ffmpeg-filters.html#loudnorm)
