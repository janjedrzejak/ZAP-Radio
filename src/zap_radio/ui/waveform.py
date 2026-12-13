"""Observe the playback pin and publish only the current generation's envelope."""

from array import array
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event

from PySide6.QtCore import Property, QObject, Signal

from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.waveform import EnvelopeKey, read_envelope

CACHE_ENTRIES = 64


class WaveformControls(QObject):
    changed = Signal()

    def __init__(self, playback: PlaylistPlayback) -> None:
        super().__init__()
        self._playback = playback
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="waveform")
        self._job: tuple[int, EnvelopeKey, Event, Future] | None = None
        self._generation: int | None = None
        self._result_key: EnvelopeKey | None = None
        self._state = "idle"
        self._samples: list[int] = []
        self._cache: OrderedDict[EnvelopeKey, bytes] = OrderedDict()

    @Property("QVariantList", notify=changed)
    def samples(self) -> list[int]:
        return self._samples

    @Property(str, notify=changed)
    def state(self) -> str:
        return self._state

    def _publish(self, state: str, data: bytes = b"") -> None:
        self._state = state
        self._samples = array("h", data).tolist()
        self.changed.emit()

    def refresh(self) -> None:
        track = self._playback.playing
        generation = track.command.generation if track is not None else None
        record = self._playback.library.snapshot.records.get(track.path.stem) if track else None
        key = (
            EnvelopeKey(track.path, record.stamp)
            if track and record and record.status == "ready"
            else None
        )
        if (generation, key) != (self._generation, self._result_key):
            self._generation, self._result_key = generation, key
            if self._job is not None:
                self._job[2].set()
            self._publish("idle" if track is None else "processing" if key else "unavailable")
        if self._job is not None:
            job_generation, job_key, cancelled, result = self._job
            if not result.done():
                return
            self._job = None
            if not cancelled.is_set() and (job_generation, job_key) == (generation, key):
                try:
                    data = result.result()
                except Exception:
                    data = None  # The presentation worker cannot affect playback or readiness.
                if data:
                    self._cache[job_key] = data
                    while len(self._cache) > CACHE_ENTRIES:
                        self._cache.popitem(last=False)
                    self._publish("ready", data)
                else:
                    self._publish("unavailable")
        if generation is not None and key is not None and self._state == "processing":
            if key in self._cache:
                self._cache.move_to_end(key)
                self._publish("ready", self._cache[key])
            else:
                library = self._playback.library
                settings = library.snapshot.settings
                if track.announcement:
                    settings = settings.for_announcement()
                pinned = library.cache.pin(track.track, settings, record)
                if pinned is None:
                    self._publish("unavailable")
                    return
                cancel = Event()
                self._job = (
                    generation,
                    key,
                    cancel,
                    self._worker.submit(self._read_pinned, key, cancel),
                )

    def _read_pinned(self, key: EnvelopeKey, cancelled: Event) -> bytes | None:
        cache = self._playback.library.cache
        try:
            return read_envelope(key, cancelled)
        finally:
            cache.release(key.path)

    def close(self) -> None:
        if self._job is not None:
            self._job[2].set()
        self._worker.shutdown()
