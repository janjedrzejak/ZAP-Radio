"""Read a bounded, versioned min/max envelope from validated normalized PCM."""

import wave
from array import array
from dataclasses import dataclass
from pathlib import Path
from sys import byteorder
from threading import Event

from zap_radio.library.sources import MAX_DURATION_SECONDS, FileStamp

ENVELOPE_BINS = 512
ALGORITHM_VERSION = 1


@dataclass(frozen=True, slots=True)
class EnvelopeKey:
    path: Path
    stamp: FileStamp
    version: int = ALGORITHM_VERSION


def read_envelope(key: EnvelopeKey, cancelled: Event) -> bytes | None:
    try:
        if FileStamp.read(key.path) != key.stamp:
            return None
        with wave.open(str(key.path), "rb") as stream:
            frames = stream.getnframes()
            if (
                stream.getnchannels() != 2
                or stream.getsampwidth() != 2
                or stream.getframerate() != 48000
                or not 0 < frames <= 48000 * MAX_DURATION_SECONDS
            ):
                return None
            if frames * 4 > key.stamp.size:
                return None
            count = min(ENVELOPE_BINS, frames)
            peaks = array("h")
            for index in range(count):
                if cancelled.is_set():
                    return None
                length = (index + 1) * frames // count - index * frames // count
                block = stream.readframes(length)
                if len(block) != length * 4:
                    return None
                samples = array("h", block)
                if byteorder != "little":
                    samples.byteswap()
                peaks.extend((min(samples), max(samples)))
        if not cancelled.is_set() and FileStamp.read(key.path) == key.stamp:
            return peaks.tobytes()
    except (OSError, EOFError, ValueError, wave.Error):
        pass
    return None
