"""Regression coverage for actual normalized PCM envelopes."""

import wave
from array import array
from dataclasses import replace
from threading import Event

import pytest

from zap_radio.library.sources import FileStamp
from zap_radio.library.waveform import ENVELOPE_BINS, EnvelopeKey, read_envelope


def write_pcm(path, samples):
    with wave.open(str(path), "wb") as stream:
        stream.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        stream.writeframes(array("h", samples).tobytes())


@pytest.mark.parametrize("repeat", [1, 23, 100000])
def test_envelope_represents_real_stereo_extrema_and_bounds_bins(tmp_path, repeat):
    path = tmp_path / "normalized.wav"
    write_pcm(path, [0, 0, 1000, -2000] * repeat)
    key = EnvelopeKey(path, FileStamp.read(path))
    data = read_envelope(key, Event())
    samples = array("h", data)
    assert len(samples) == 2 * min(ENVELOPE_BINS, repeat * 2)
    assert max(samples) == 1000 and min(samples) == -2000
    assert all(lo <= hi for lo, hi in zip(samples[::2], samples[1::2], strict=True))


def test_envelope_preserves_silence_rejects_stale_corrupt_and_cancelled_pcm(tmp_path):
    path = tmp_path / "normalized.wav"
    write_pcm(path, [0, 0] * 16)
    key = EnvelopeKey(path, FileStamp.read(path))
    assert read_envelope(key, Event()) == bytes(16 * 4)
    assert key != replace(key, version=key.version + 1)
    cancelled = Event()
    cancelled.set()
    assert read_envelope(key, cancelled) is None
    with path.open("r+b") as output:
        output.truncate(key.stamp.size - 2)
    assert read_envelope(key, Event()) is None
    assert read_envelope(EnvelopeKey(path, FileStamp.read(path)), Event()) is None
    path.unlink()
    assert read_envelope(key, Event()) is None
