"""Two-pass EBU R128 processing and independent measurement of delivered PCM."""

import json
import re
import wave
from collections.abc import Callable
from dataclasses import dataclass, replace
from hashlib import sha256
from math import isfinite
from pathlib import Path

from zap_radio.audio.tools import WINDOWS_BUILD, MediaToolError
from zap_radio.library.sources import FileStamp, ProcessRunner, Source, audio_input, fingerprint

RATE = 48000
CHANNELS = 2
SAMPLE_BYTES = 2
LOUDNESS_TOLERANCE = 1.0
PCM_PIPELINE = f"{WINDOWS_BUILD}:stereo-{RATE}-s16:ebu-r128-v1"
MAX_RENDER_SECONDS = 180
PREPARE = f"aformat=channel_layouts=stereo,aresample={RATE}"


@dataclass(frozen=True, slots=True)
class NormalizationSettings:
    target_lufs: int = -18
    maximum_dbtp: int = -2
    enabled: bool = True

    def __post_init__(self) -> None:
        if (
            type(self.target_lufs) is not int
            or not -30 <= self.target_lufs <= -12
            or type(self.maximum_dbtp) is not int
            or not -9 <= self.maximum_dbtp <= -1
            or type(self.enabled) is not bool
        ):
            raise ValueError("Invalid loudness settings")

    def key(self, digest: str) -> str:
        mode = self.target_lufs if self.enabled else "original-level-v1"
        recipe = f"{PCM_PIPELINE}:{mode}:{self.maximum_dbtp}:{digest}"
        return sha256(recipe.encode("ascii")).hexdigest()

    def for_announcement(self) -> "NormalizationSettings":
        return self if self.enabled else replace(self, enabled=True)

    def accepts(self, integrated: float, true_peak: float, range_lu: float) -> bool:
        return (
            all(map(isfinite, (integrated, true_peak, range_lu)))
            and range_lu >= 0
            and true_peak <= self.maximum_dbtp
            and (not self.enabled or abs(integrated - self.target_lufs) <= LOUDNESS_TOLERANCE)
        )


@dataclass(frozen=True, slots=True)
class Loudness:
    integrated: float
    true_peak: float
    range_lu: float
    threshold: float
    offset: float


def parse_loudness(stderr: str) -> Loudness:
    marker = re.search(r'\{\s*"input_i"\s*:', stderr)
    if marker is not None:
        try:
            data, _ = json.JSONDecoder().raw_decode(stderr, marker.start())
            values = tuple(
                float(data[key])
                for key in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
            )
            if all(map(isfinite, values)):
                return Loudness(*values)
        except (ValueError, KeyError, TypeError):
            pass
    raise MediaToolError("invalid_loudness")


def output_budget(duration_ms: int) -> int:
    # Room for PCM padding, headers and the decoder's duration estimate.
    return (duration_ms + 500) * RATE * CHANNELS * SAMPLE_BYTES // 1000 + 4096


class Normalizer:
    def __init__(self, runner: ProcessRunner, cancelled: Callable[[], bool]) -> None:
        self.runner = runner
        self.cancelled = cancelled

    def _invoke(self, path: Path, filter_spec: str, output: list[str]) -> str:
        _, stderr = self.runner.run(
            "ffmpeg",
            [
                "-hide_banner",
                "-nostdin",
                "-loglevel",
                "info",
                "-nostats",
                "-filter_threads",
                "1",
                "-xerror",
                "-err_detect",
                "explode",
                "-threads",
                "1",
                *audio_input(path),
                "-map",
                "0:a:0",
                "-vn",
                "-af",
                filter_spec,
                *output,
            ],
            timeout=MAX_RENDER_SECONDS,
        )
        return stderr

    def _limits(self, settings: NormalizationSettings) -> str:
        # Leave headroom for true-peak changes after resampling and quantizing.
        return f"I={settings.target_lufs}:TP={settings.maximum_dbtp - 0.2}:LRA=11"

    def measure(self, path: Path, settings: NormalizationSettings) -> Loudness:
        filter_spec = f"{PREPARE},loudnorm={self._limits(settings)}:print_format=json"
        return parse_loudness(self._invoke(path, filter_spec, ["-f", "null", "-"]))

    def render(
        self, source: Source, destination: Path, settings: NormalizationSettings
    ) -> Loudness:
        if FileStamp.read(source.path) != source.stamp:
            raise MediaToolError("source_changed")
        filter_spec = PREPARE
        if settings.enabled:
            first = self.measure(source.path, settings)
            filter_spec += (
                f",loudnorm={self._limits(settings)}:linear=true:"
                f"measured_I={first.integrated}:measured_TP={first.true_peak}:"
                f"measured_LRA={first.range_lu}:measured_thresh={first.threshold}:"
                f"offset={first.offset}"
            )
        self._invoke(
            source.path,
            filter_spec,
            [
                "-map_metadata",
                "-1",
                "-ar",
                str(RATE),
                "-ac",
                str(CHANNELS),
                "-c:a",
                "pcm_s16le",
                "-fs",
                str(output_budget(source.duration_ms)),
                "-n",
                str(destination),
            ],
        )
        self._validate_pcm(destination, source.duration_ms)
        measured = self.measure(destination, settings)
        if not settings.accepts(measured.integrated, measured.true_peak, measured.range_lu):
            raise MediaToolError("outside_tolerance")
        if (
            FileStamp.read(source.path) != source.stamp
            or fingerprint(source.path, cancelled=self.cancelled) != source.digest
        ):
            raise MediaToolError("source_changed")
        return measured

    @staticmethod
    def _validate_pcm(path: Path, expected_ms: int) -> None:
        try:
            with wave.open(str(path), "rb") as stream:
                duration = stream.getnframes() * 1000 / RATE
                valid = (
                    stream.getnchannels() == CHANNELS
                    and stream.getsampwidth() == SAMPLE_BYTES
                    and stream.getframerate() == RATE
                    and abs(duration - expected_ms) <= 200
                    and 0 < stream.getnframes() * CHANNELS * SAMPLE_BYTES <= path.stat().st_size
                )
        except (OSError, EOFError, wave.Error) as error:
            raise MediaToolError("invalid_output") from error
        if not valid:
            raise MediaToolError("invalid_output")
