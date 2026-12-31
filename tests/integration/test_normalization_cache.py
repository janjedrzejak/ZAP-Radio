import errno
from pathlib import Path

import pytest

from zap_radio.audio.tools import ToolHealth
from zap_radio.database.library import LibraryStore
from zap_radio.database.normalization import NormalizationStore
from zap_radio.database.store import Database
from zap_radio.library import normalization
from zap_radio.library.cache import NormalizationCache
from zap_radio.library.normalization import Loudness, NormalizationSettings
from zap_radio.library.service import LibraryService
from zap_radio.library.sources import FileStamp, Source, fingerprint


class FixtureRenderer:
    def __init__(self):
        self.fail = False
        self.after_render = lambda: None

    def render(self, source, destination, settings):
        destination.write_bytes(bytes(100000))
        if self.fail:
            raise OSError(errno.ENOSPC, "Disk is full")
        self.after_render()
        return Loudness(settings.target_lufs, settings.maximum_dbtp, 1, -28, 0)


def register(store, path: Path, tag: bytes):
    path.write_bytes(tag)
    store.register(
        path, Source(path, FileStamp.read(path), fingerprint(path), path.stem, "", 1000), "verified"
    )


@pytest.fixture
def cache_fixture(tmp_path):
    database = Database(tmp_path / "radio.sqlite3")
    database.initialize()
    store = LibraryStore(database)
    register(store, tmp_path / "one.wav", b"first")
    register(store, tmp_path / "two.wav", b"second")
    renderer = FixtureRenderer()
    now = [100]
    cache = NormalizationCache(
        tmp_path / "normalized",
        NormalizationStore(database),
        renderer,
        capacity=300000,
        now=lambda: now[0],
    )
    cache.recover()
    return store, cache, renderer, now


def test_cache_pins_active_asset_and_evicts_lru_after_release(cache_fixture):
    store, cache, _, now = cache_fixture
    settings = cache.store.settings()
    first, second = store.tracks()
    first_key, second_key = (settings.key(track.digest) for track in (first, second))
    assert cache.build(first, settings)
    path = cache.pin(first, settings, cache.store.records()[first_key])
    assert path is not None
    assert cache.build(second, settings)
    pending = cache.store.records()[second_key]
    assert pending.status == "pending" and pending.error == "cache_capacity"
    assert path.is_file()
    assert not cache.build(second, settings)
    cache.release(path)
    now[0] += 11
    assert cache.build(second, settings)
    assert not path.exists()
    records = cache.store.records()
    assert records[first_key].error == "cache_evicted"
    assert records[second_key].status == "ready"
    assert sum(asset.stat().st_size for asset in cache.directory.iterdir()) <= cache.capacity


def test_partial_disk_full_and_crash_recovery_have_bounded_retries(cache_fixture):
    store, cache, renderer, now = cache_fixture
    settings = cache.store.settings()
    first = store.tracks()[0]
    key = settings.key(first.digest)
    assert cache.store.claim(key, cache.now())
    part = cache.directory / f"{key}.part.wav"
    part.write_bytes(b"partial")
    cache.recover()
    cache.cleanup({key}, cache.store.records())
    assert not part.exists()
    assert cache.store.records()[key].status == "pending"

    renderer.fail = True
    for _ in range(2):
        assert cache.build(first, settings)
        now[0] += 11
    result = cache.store.records()[key]
    assert (result.status, result.attempts, result.error) == ("failed", 3, "write_failed")
    assert not cache.build(first, settings)
    assert list(cache.directory.iterdir()) == []


def test_stale_settings_or_source_never_becomes_playable(cache_fixture):
    store, cache, renderer, _ = cache_fixture
    settings = cache.store.settings()
    new_settings = NormalizationSettings(-20, -3)
    first = store.tracks()[0]
    winner = settings.key(first.digest)
    renderer.after_render = lambda: cache.store.set_settings(new_settings)
    assert cache.build(first, settings)
    assert not (cache.directory / f"{winner}.wav").exists()
    assert cache.store.records()[winner].error == "stale_result"
    assert cache.build(first, new_settings)
    record = cache.store.records()[new_settings.key(first.digest)]
    assert cache.path_if_current(first, new_settings, record)
    first.path.write_bytes(b"modified source")
    assert cache.path_if_current(first, new_settings, record) is None


def test_playlist_edits_stay_locked_during_normalization_retry_delay(tmp_path):
    database = Database(tmp_path / "profile.sqlite3")
    database.initialize()
    library = LibraryService(database, tmp_path / "tools")
    library._tools.health = ToolHealth("ready")
    register(library.tracks, tmp_path / "track.wav", b"fixture")
    (track,) = library.tracks.tracks()
    settings = library.normalization.settings()
    key = settings.key(track.digest)
    assert library._publish().progress.active

    assert library.normalization.claim(key, 1)
    library.normalization.failure(key, "timeout", retryable=True, retry_at=11)
    progress = library._publish().progress
    assert progress.active and progress.completed == 0 and progress.total == 1
    assert not library.submit(lambda: None, playlist_edit=True)

    assert library.normalization.claim(key, 11)
    library.normalization.failure(key, "invalid_loudness", retryable=False, retry_at=11)
    progress = library._publish().progress
    assert not progress.active and progress.completed == progress.total == 1
    assert library.submit(lambda: None, playlist_edit=True)


def test_changed_toolchain_does_not_authorize_an_old_cache(cache_fixture, monkeypatch):
    store, cache, _, _ = cache_fixture
    track = store.tracks()[0]
    settings = cache.store.settings()
    previous_key = settings.key(track.digest)
    assert cache.build(track, settings)
    record = cache.store.records()[previous_key]
    assert cache.path_if_current(track, settings, record)
    monkeypatch.setattr(normalization, "PCM_PIPELINE", "another-toolchain")
    assert settings.key(track.digest) != previous_key
    assert cache.path_if_current(track, settings, record) is None
