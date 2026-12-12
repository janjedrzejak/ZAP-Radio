from datetime import UTC, datetime, timedelta

from zap_radio.core.safety import SafetySnapshot
from zap_radio.database.playlists import HISTORY_LIMIT, HistoryEntry, Playlist
from zap_radio.database.schedule_store import ScheduleStore
from zap_radio.database.store import Database
from zap_radio.library.normalization import Loudness
from zap_radio.library.playlists import PlaylistPlayback, playlist_order
from zap_radio.library.service import LibraryService
from zap_radio.library.sources import FileStamp, Source, fingerprint
from zap_radio.scheduler.evaluator import PlaybackReason, ScheduleEvaluator
from zap_radio.scheduler.runtime import RuntimeCoordinator
from zap_radio.scheduler.timetable import Slot, Timetable, Weekday


class Clock:
    value = datetime(2026, 12, 7, 8, 0, 0, tzinfo=UTC)
    seconds = 0

    def now(self):
        return self.value + timedelta(seconds=self.seconds)


class Output:
    def __init__(self):
        self.commands = []
        self.active = None

    def start_source(self, command, path):
        assert self.active is None
        assert path.parent.name == "normalized"
        self.active = command.generation
        self.commands.append((command, path))

    def stop(self, generation):
        # A stale callback must never stop the replacement generation.
        assert self.active in (None, generation)
        self.active = None

    def fade_out(self, command):
        assert command.generation == self.active


def create_library(tmp_path):
    database = Database(tmp_path / "profile.sqlite3")
    database.initialize()
    service = LibraryService(database, tmp_path / "tools")
    service.cache.recover()
    key = service.playlists.create("Przerwy")
    for index in range(3):
        source = tmp_path / f"source-{index}.wav"
        source.write_bytes(f"fixture-{index}".encode())
        service.tracks.register(
            source,
            Source(
                source,
                FileStamp.read(source),
                fingerprint(source),
                f"Utwór {index}",
                "",
                1000,
            ),
            "verified",
        )
    for track in service.tracks.tracks():
        service.playlists.add(key, track.id)
        if track.id == 1:
            continue
        settings = service.normalization.settings()
        cache_key = settings.key(track.digest)
        asset = service.cache.directory / f"{cache_key}.wav"
        asset.write_bytes(b"validated render")
        assert service.normalization.claim(cache_key, 100)
        assert service.normalization.publish(
            cache_key,
            FileStamp.read(asset),
            Loudness(-18, -2, 1, -28, 0),
            track.id,
            track.digest,
            settings,
            100,
        )
    service._publish()
    return service, key


def test_runtime_skips_unvalidated_tracks_transitions_and_late_callbacks(tmp_path):
    service, key = create_library(tmp_path)
    clock = Clock()
    output = Output()
    playback = PlaylistPlayback(service, output, lambda: True)
    timetable = Timetable(((Slot("Break", 540, 541, key),), (), (), (), (), (), ()))
    runtime = RuntimeCoordinator(
        clock=clock,
        monotonic=lambda: clock.seconds,
        evaluator=ScheduleEvaluator(clock),
        ready_playlists=lambda: service.ready_playlists,
        read_safety=lambda: SafetySnapshot(automation_configured=True, session_active=True),
        read_timetable=lambda: timetable,
        audio=playback,
        continue_track=playback.ended,
        current_track_valid=playback.current_track_valid,
    )
    assert runtime.tick() == PlaybackReason.SCHEDULED_PLAYBACK
    assert playback.playing.track.id == 2
    playback.started(1)
    clock.seconds = 1
    runtime.playback_ended(1, failed=True)
    assert playback.playing.track.id == 3 and output.active == 2
    assert output.commands[0][0].monotonic_deadline == output.commands[1][0].monotonic_deadline
    playback.started(2)
    runtime.playback_ended(1)
    assert output.active == 2
    runtime.request_stop()
    runtime.playback_ended(2)
    assert runtime.tick() == PlaybackReason.STOP
    assert output.active is None and len(output.commands) == 2
    service._flush_history()
    assert [entry.event for entry in service.playlists.history()] == [
        "stopped",
        "started",
        "failed",
        "started",
    ]


def test_resume_is_persisted_and_history_remains_bounded(tmp_path):
    service, key = create_library(tmp_path)
    service.playlists.configure(key, shuffle=False, resume=True)
    now = 1765000000
    service.playlists.write_history(
        (HistoryEntry(now, "Przerwy", "Track", "started", (2, 0, key)),),
        now,
    )
    service._publish()
    assert service.snapshot.playlists[key].cursor_track == 2
    output = Output()
    clock = Clock()
    playback = PlaylistPlayback(service, output, lambda: True)
    timetable = Timetable(((Slot("Break", 540, 541, key),), (), (), (), (), (), ()))
    runtime = RuntimeCoordinator(
        clock=clock,
        monotonic=lambda: clock.seconds,
        evaluator=ScheduleEvaluator(clock),
        read_timetable=lambda: timetable,
        audio=playback,
        read_safety=lambda: SafetySnapshot(automation_configured=True, session_active=True),
        ready_playlists=lambda: service.ready_playlists,
        current_track_valid=playback.current_track_valid,
    )
    assert runtime.tick() == PlaybackReason.SCHEDULED_PLAYBACK
    assert playback.playing.track.id == 3
    playback.playing.track.path.write_bytes(b"changed")
    assert runtime.tick() == PlaybackReason.PLAYLIST_UNAVAILABLE
    assert output.active is None
    service.playlists.write_history(
        (HistoryEntry(now, "Przerwy", "Track", "ended"),) * (HISTORY_LIMIT + 10),
        now,
    )
    assert len(service.playlists.history(limit=HISTORY_LIMIT + 20)) == HISTORY_LIMIT
    service.playlists.write_history((), now + 91 * 86400)
    assert not service.playlists.history()


def test_shuffle_is_repeatable_without_losing_members():
    playlist = Playlist("test", "Przerwy", True, False, tuple(range(15)), None, 0)
    order = playlist_order(playlist, 0)
    assert playlist_order(playlist, 0) == order
    assert playlist_order(playlist, 1) != order
    assert sorted(order) == list(range(15))


def test_playlist_move_handles_gaps_and_keeps_resume_cursor(tmp_path):
    service, key = create_library(tmp_path)
    service.playlists.remove(key, 2)
    service.playlists.configure(key, shuffle=False, resume=True)
    service.playlists.write_history(
        (HistoryEntry(100, "Przerwy", "Utwór 1", "started", (1, 0, key)),), 100
    )
    service.playlists.move(key, 3, 1)
    service.playlists.move(key, 3, 2)
    (playlist,) = service.playlists.playlists()
    assert playlist.track_ids == (3, 1)
    assert playlist.cursor_track == 1


def test_playlist_rename_keeps_schedule_and_delete_makes_the_slot_silent(tmp_path):
    service, key = create_library(tmp_path)
    schedule = ScheduleStore(service.tracks.database)
    slot = Slot("Break", 540, 541, key)
    schedule.replace_weekday(Weekday.MONDAY, (slot,))
    service.playlists.configure(key, shuffle=False, resume=True)
    service.playlists.write_history(
        (HistoryEntry(100, "Przerwy", "Track", "started", (2, 0, key)),), 100
    )
    service.playlists.rename(key, "  Długa przerwa  ")
    service._publish()
    playlist = service.snapshot.playlists[key]
    assert playlist.name == "Długa przerwa"
    assert playlist.track_ids == (1, 2, 3) and playlist.cursor_track == 2
    assert service.playlists.history()[0].playlist_name == "Przerwy"

    clock = Clock()
    output = Output()
    playback = PlaylistPlayback(service, output, lambda: True)
    runtime = RuntimeCoordinator(
        clock=clock,
        monotonic=lambda: clock.seconds,
        evaluator=ScheduleEvaluator(clock),
        read_timetable=schedule.read,
        audio=playback,
        read_safety=lambda: SafetySnapshot(automation_configured=True, session_active=True),
        ready_playlists=lambda: service.ready_playlists,
        current_track_valid=playback.current_track_valid,
    )
    assert runtime.tick() == PlaybackReason.SCHEDULED_PLAYBACK
    assert playback.playing.playlist.id == key
    service.playlists.delete(key)
    service._publish()
    assert runtime.tick() == PlaybackReason.PLAYLIST_UNAVAILABLE
    assert output.active is None
    assert schedule.read().weekdays[Weekday.MONDAY] == (slot,)
    assert not service.playlists.playlists()
    assert len(service.tracks.tracks()) == 3
    assert service.playlists.history()[0].playlist_name == "Przerwy"


def test_waveform_keeps_a_worker_pin_and_rejects_stale_results(qtbot, tmp_path, monkeypatch):
    from array import array
    from threading import Event

    from zap_radio.ui import waveform

    service, key = create_library(tmp_path)
    clock = Clock()
    output = Output()
    playback = PlaylistPlayback(service, output, lambda: True)
    timetable = Timetable(((Slot("Break", 540, 541, key),), (), (), (), (), (), ()))
    runtime = RuntimeCoordinator(
        clock=clock,
        monotonic=lambda: clock.seconds,
        evaluator=ScheduleEvaluator(clock),
        ready_playlists=lambda: service.ready_playlists,
        read_safety=lambda: SafetySnapshot(automation_configured=True, session_active=True),
        read_timetable=lambda: timetable,
        audio=playback,
        current_track_valid=playback.current_track_valid,
        continue_track=playback.ended,
    )
    entered, finish = Event(), Event()
    runtime.tick()
    original = playback.playing.path

    def read(request, cancelled):
        if request.path == original:
            entered.set()
            assert finish.wait(3)
            assert cancelled.is_set()
            return array("h", [-500, 300]).tobytes()
        return array("h", [-30, 20]).tobytes()

    monkeypatch.setattr(waveform, "read_envelope", read)
    controls = waveform.WaveformControls(playback)
    try:
        controls.refresh()
        qtbot.waitUntil(entered.is_set)
        assert controls.state == "processing"
        assert service.cache._pinned[original.stem] == 2
        runtime.playback_ended(1)
        controls.refresh()
        assert service.cache._pinned[original.stem] == 1
        assert controls.samples == []
        finish.set()

        def ready():
            controls.refresh()
            return controls.state == "ready"

        qtbot.waitUntil(ready)
        assert controls.samples == [-30, 20]
        assert original.stem not in service.cache._pinned
        runtime.request_stop()
        controls.refresh()
        assert controls.samples == [] and controls.state == "idle"
        assert service.ready_playlists == frozenset({key})
    finally:
        finish.set()
        controls.close()
