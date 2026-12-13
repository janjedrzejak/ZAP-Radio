"""Read and validate local audio sources without modifying them."""

import json
import os
import stat
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path
from typing import Protocol

from zap_radio.audio.tools import MediaToolError

SOURCE_FORMATS = {".mp3": "mp3", ".wav": "wav"}
MAX_SOURCE_BYTES = 1024**3
MAX_DURATION_SECONDS = 30 * 60


class ProcessRunner(Protocol):
    def run(self, tool: str, args: list[str], *, timeout: float) -> tuple[str, str]: ...


@dataclass(frozen=True, slots=True)
class FileStamp:
    size: int
    modified_ns: int
    changed_ns: int

    @classmethod
    def read(cls, path: Path) -> "FileStamp":
        info = path.stat(follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise OSError("A regular file is required")
        return cls(info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@dataclass(frozen=True, slots=True)
class Source:
    path: Path
    stamp: FileStamp
    digest: str
    title: str
    artist: str
    duration_ms: int


def canonical_path(path: Path) -> Path:
    if not path.is_absolute() or path.drive.startswith("\\"):
        raise ValueError("A local absolute path is required")
    result = path.resolve()
    if result.drive.startswith("\\"):
        raise ValueError("Network media paths are unsupported")
    return result


def source_paths(selection: Path, on_error: Callable[[OSError], None]) -> Iterator[Path]:
    try:
        path = canonical_path(selection)
        mode = path.stat().st_mode
    except ValueError as error:
        on_error(OSError(str(error)))
        return
    except OSError as error:
        on_error(error)
        return
    if stat.S_ISREG(mode) and path.suffix.casefold() in SOURCE_FORMATS:
        yield path
    elif stat.S_ISDIR(mode):
        for root, folders, filenames in path.walk(on_error=on_error, follow_symlinks=False):
            folders[:] = sorted(name for name in folders if not (root / name).is_junction())
            for name in sorted(filenames):
                candidate = root / name
                if candidate.suffix.casefold() in SOURCE_FORMATS and not candidate.is_symlink():
                    yield candidate


def fingerprint(path: Path, *, cancelled=lambda: False) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            if cancelled():
                raise MediaToolError("cancelled", retryable=True)
            digest.update(block)
    return digest.hexdigest()


def audio_input(path: Path) -> list[str]:
    return [
        "-protocol_whitelist",
        "file",
        "-f",
        SOURCE_FORMATS[path.suffix.casefold()],
        "-i",
        str(path),
    ]


def inspect_source(path: Path, runner: ProcessRunner, *, cancelled=lambda: False) -> Source:
    stamp = FileStamp.read(path)
    if not 0 < stamp.size <= MAX_SOURCE_BYTES:
        raise MediaToolError("source_size")
    digest = fingerprint(path, cancelled=cancelled)
    stdout, _ = runner.run(
        "ffprobe",
        [
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_type:format=duration:format_tags=title,artist",
            "-of",
            "json",
            *audio_input(path),
        ],
        timeout=20,
    )
    try:
        report = json.loads(stdout)
        duration = float(report["format"]["duration"])
        tags = {key.casefold(): value for key, value in report["format"].get("tags", {}).items()}
        if len(report["streams"]) != 1 or report["streams"][0]["codec_type"] != "audio":
            raise ValueError("No audio stream")
        if not isfinite(duration) or not 0.001 <= duration <= MAX_DURATION_SECONDS:
            raise ValueError("Unsupported duration")
        title = str(tags.get("title", "")).strip()[:240] or path.stem[:240]
        artist = str(tags.get("artist", "")).strip()[:240]
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        raise MediaToolError("invalid_metadata") from error
    runner.run(
        "ffmpeg",
        [
            "-hide_banner",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-err_detect",
            "explode",
            "-threads",
            "1",
            *audio_input(path),
            "-map",
            "0:a:0",
            "-f",
            "null",
            "-",
        ],
        timeout=90,
    )
    if FileStamp.read(path) != stamp:
        raise MediaToolError("source_changed", retryable=True)
    return Source(path, stamp, digest, title, artist, round(duration * 1000))


def path_key(path: Path) -> str:
    return os.path.normcase(str(path))
