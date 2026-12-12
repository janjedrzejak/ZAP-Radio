"""Publish verified renders atomically and protect an active render from eviction."""

import os
import re
from collections.abc import Callable
from contextlib import suppress
from math import isfinite
from pathlib import Path
from threading import RLock
from time import time

from zap_radio.audio.tools import MediaToolError
from zap_radio.database.library import Track
from zap_radio.database.normalization import CacheRecord, NormalizationStore
from zap_radio.library.normalization import (
    LOUDNESS_TOLERANCE,
    NormalizationSettings,
    Normalizer,
    output_budget,
)
from zap_radio.library.sources import FileStamp, Source

CACHE_CAPACITY = 2 * 1024**3
CACHE_FILE = re.compile(r"([0-9a-f]{64})(\.part)?\.wav\Z")


class NormalizationCache:
    def __init__(
        self,
        directory: Path,
        store: NormalizationStore,
        normalizer: Normalizer,
        *,
        capacity: int = CACHE_CAPACITY,
        now: Callable[[], int] = lambda: int(time()),
    ) -> None:
        self.directory = directory.absolute()
        self.store = store
        self.normalizer = normalizer
        self.capacity = capacity
        self.now = now
        self._lock = RLock()
        self._pinned: dict[str, int] = {}
        self._used: dict[str, int] = {}

    def recover(self) -> None:
        self.directory.mkdir(exist_ok=True)
        if self.directory.is_symlink() or self.directory.is_junction():
            raise OSError("A private cache directory is required")
        self.store.recover()

    def _path(self, key: str, *, staged: bool = False) -> Path:
        if re.fullmatch(r"[0-9a-f]{64}", key) is None:
            raise ValueError("Invalid cache key")
        return self.directory / (key + (".part.wav" if staged else ".wav"))

    def path_if_current(
        self,
        track: Track,
        settings: NormalizationSettings,
        record: CacheRecord | None,
    ) -> Path | None:
        if (
            track.status != "verified"
            or not track.digest
            or record is None
            or record.status != "ready"
            or record.key != settings.key(track.digest)
            or record.integrated is None
            or record.true_peak is None
            or record.range_lu is None
            or not all(isfinite(x) for x in (record.integrated, record.true_peak, record.range_lu))
            or abs(record.integrated - settings.target_lufs) > LOUDNESS_TOLERANCE
            or record.true_peak > settings.maximum_dbtp
            or record.range_lu < 0
        ):
            return None
        path = self._path(record.key)
        try:
            if FileStamp.read(track.path) == track.stamp and FileStamp.read(path) == record.stamp:
                return path
        except OSError:
            pass
        return None

    def pin(
        self,
        track: Track,
        settings: NormalizationSettings,
        record: CacheRecord | None,
    ) -> Path | None:
        if not self._lock.acquire(blocking=False):
            return None
        try:
            path = self.path_if_current(track, settings, record)
            if path is not None:
                key = path.stem
                self._pinned[key] = self._pinned.get(key, 0) + 1
                self._used[key] = self.now()
            return path
        finally:
            self._lock.release()

    def release(self, path: Path) -> None:
        with self._lock:
            key = path.stem
            count = self._pinned.get(key, 0)
            if count > 1:
                self._pinned[key] = count - 1
            else:
                self._pinned.pop(key, None)

    def cleanup(self, valid_keys: set[str], records: dict[str, CacheRecord]) -> None:
        with self._lock:
            for path in self.directory.iterdir():
                match = CACHE_FILE.fullmatch(path.name)
                if match is None or match[1] in self._pinned:
                    continue
                key, staged = match.groups()
                record = records.get(key)
                if staged or key not in valid_keys or record is None or record.status != "ready":
                    path.unlink(missing_ok=True)
                elif FileStamp.read(path) != record.stamp:
                    path.unlink()
                    self.store.retire(key)
            for key, record in records.items():
                if key not in self._pinned and (
                    key not in valid_keys
                    or (record.status == "ready" and not self._path(key).is_file())
                ):
                    self.store.retire(key)
                    self._used.pop(key, None)

    def _reserve(self, size: int, records: dict[str, CacheRecord]) -> None:
        with self._lock:
            entries = tuple(path for path in self.directory.iterdir() if path.is_file())
            candidates = sorted(
                (r for r in records.values() if r.status == "ready" and r.key not in self._pinned),
                key=lambda r: (max(self._used.get(r.key, 0), r.used_at), r.key),
            )
            sizes = {path: path.stat().st_size for path in entries}
            total = sum(sizes.values())
            reclaimable = sum(sizes.get(self._path(record.key), 0) for record in candidates)
            if total + size - reclaimable > self.capacity:
                raise MediaToolError("cache_capacity", retryable=True)
            for record in candidates:
                if total + size <= self.capacity:
                    break
                path = self._path(record.key)
                if path in sizes:
                    total -= sizes[path]
                    path.unlink()
                self.store.evict(record.key)
                self._used.pop(record.key, None)
            if total + size > self.capacity:
                raise MediaToolError("cache_capacity", retryable=True)

    def build(self, track: Track, settings: NormalizationSettings) -> bool:
        key = settings.key(track.digest)
        now = self.now()
        if not self.store.claim(key, now):
            return False
        staged = self._path(key, staged=True)
        final = self._path(key)
        try:
            self._reserve(output_budget(track.duration_ms), self.store.records())
            source = Source(
                track.path, track.stamp, track.digest, track.title, track.artist, track.duration_ms
            )
            result = self.normalizer.render(source, staged, settings)
            if staged.stat().st_size > output_budget(track.duration_ms):
                raise MediaToolError("invalid_output")
            with staged.open("r+b") as candidate:
                os.fsync(candidate.fileno())
            with self._lock:
                os.replace(staged, final)
                published = self.store.publish(
                    key, FileStamp.read(final), result, track.id, track.digest, settings, now
                )
                if not published:
                    final.unlink(missing_ok=True)
                    raise MediaToolError("stale_result")
        except (MediaToolError, OSError) as error:
            retryable = isinstance(error, OSError) or error.retryable
            code = error.code if isinstance(error, MediaToolError) else "write_failed"
            self.store.failure(key, code, retryable, self.now() + 10)
        finally:
            with suppress(OSError):
                staged.unlink(missing_ok=True)
        return True

    def flush_usage(self) -> None:
        with self._lock:
            touched, self._used = self._used, {}
        for key, used_at in touched.items():
            self.store.touch(key, used_at)
