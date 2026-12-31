"""Exercise the installed library worker in a new, isolated rehearsal profile."""

import json
import wave
from array import array
from dataclasses import asdict
from hashlib import file_digest
from math import sin, tau
from pathlib import Path
from time import monotonic, sleep

from zap_radio.audio.tools import MEDIA_TOOLS, tool_directory
from zap_radio.database.store import Database
from zap_radio.library.normalization import NormalizationSettings
from zap_radio.library.service import LibraryService


def verify_media(directory: Path) -> int:
    directory = directory.resolve()
    directory.mkdir()
    source = directory / "synthetic.wav"
    rate = 16000
    with wave.open(str(source), "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        tone = array("h", (round(1200 * sin(tau * 440 * t / rate)) for t in range(rate * 4)))
        stream.writeframes(tone.tobytes())

    database = Database(directory / "radio.sqlite3")
    database.initialize()
    library = LibraryService(database, tool_directory())
    library.normalization.set_settings(NormalizationSettings(target_lufs=-20))
    library.start()
    try:
        if not library.import_paths((source,)):
            raise RuntimeError("The rehearsal import could not be queued")
        deadline = monotonic() + 40
        while monotonic() < deadline:
            state = library.snapshot
            if (
                state.loaded and state.tool_health.code not in ("checking", "ready")
            ) or state.error:
                break
            if state.ready_tracks:
                break
            if state.records and all(
                record.status == "failed" for record in state.records.values()
            ):
                break
            sleep(0.05)
    finally:
        library.close()

    state = library.snapshot
    evidence = {
        "health": asdict(state.tool_health),
        "storage_error": state.error,
        "tracks": {track.id: track.status for track in state.tracks.values()},
        "cache_errors": [record.error for record in state.records.values() if record.error],
        "executables": {name: str(tool_directory() / f"{name}.exe") for name in MEDIA_TOOLS},
    }
    artifact = None
    if len(state.ready_tracks) == 1:
        track_id = next(iter(state.ready_tracks))
        track = state.tracks[track_id]
        key = state.settings.key(track.digest)
        record = state.records[key]
        artifact = library.cache.path_if_current(track, state.settings, record)
        if artifact is not None:
            with artifact.open("rb") as stream:
                evidence["validated_cache_sha256"] = file_digest(stream, "sha256").hexdigest()
            evidence["validated_cache"] = artifact.name
            evidence["target_lufs"] = state.settings.target_lufs
            playlist = library.playlists.create("Synthetic rehearsal")
            library.playlists.add(playlist, track_id)
    (directory / "media-verification.json").write_text(
        json.dumps(evidence, indent=2) + "\n", "utf-8"
    )
    return 0 if artifact is not None else 5
