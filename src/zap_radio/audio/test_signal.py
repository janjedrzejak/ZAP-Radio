"""Generate a quiet, deterministic PCM source for explicit operator checks."""

import wave
from array import array
from math import sin, tau
from pathlib import Path
from sys import byteorder

CALIBRATION_MAX_PERCENT = 10
SOURCE_PEAK_PCM = 4096
SAMPLE_RATE = 16000
SOURCE_SECONDS = 11


def write_test_signal(destination: Path) -> Path:
    samples = array("h")
    total = SAMPLE_RATE * SOURCE_SECONDS
    ramp = SAMPLE_RATE // 10
    for index in range(total):
        envelope = min(1.0, index / ramp, (total - 1 - index) / ramp)
        samples.append(round(SOURCE_PEAK_PCM * envelope * sin(tau * 440 * index / SAMPLE_RATE)))
    if byteorder == "big":
        samples.byteswap()
    with wave.open(str(destination), "wb") as stream:
        stream.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        stream.writeframes(samples.tobytes())
    return destination
