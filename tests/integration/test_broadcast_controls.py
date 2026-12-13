import sqlite3
import wave
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from time import perf_counter

import pytest
from PySide6.QtCore import QMetaObject, Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtWidgets import QFileDialog

from zap_radio.core.midi import MidiDevice, MidiPacket, MidiPoll, MidiPort, MidiTrigger
from zap_radio.core.safety import SafetyService, SafetySnapshot
from zap_radio.database.broadcast import BroadcastStore, MidiBinding, MidiMapping
from zap_radio.database.store import MIGRATIONS, Database
from zap_radio.library.forecast import OnAir, project_queue
from zap_radio.library.normalization import Loudness
from zap_radio.library.playlists import PlaylistPlayback, playlist_order
from zap_radio.library.service import LibraryService
from zap_radio.library.sources import FileStamp, Source, fingerprint
from zap_radio.main import load_shell
from zap_radio.scheduler.evaluator import PlaybackReason, ScheduleEvaluator
from zap_radio.scheduler.runtime import PlaybackBackendError, RuntimeCoordinator
from zap_radio.scheduler.timetable import CalendarException, ExceptionKind, Slot, Timetable
from zap_radio.ui.air_queue import AirQueueModel
from zap_radio.ui.broadcast import BroadcastControls
from zap_radio.ui.controller import ShellController
from zap_radio.ui.library import LibraryControls


class Clock:
    seconds = 0.0
    drift = 0.0
    start = datetime(2026, 12, 7, 8, tzinfo=UTC)

    def now(self):
        return self.start + timedelta(seconds=self.seconds + self.drift)


class Output:
    active = None
    position = 1234
    ready = True
    before_switch = None
    stop_failed = False

    def __init__(self):
        self.started = []
        self.confirmed = []

    def start_source(self, command, source):
        assert self.active is None
        assert source.parent.name == "normalized"
        self.active = command.generation
        self.started.append(command)

    def stop(self, generation):
        assert self.active in (None, generation)
        if self.stop_failed:
            raise PlaybackBackendError("unconfirmed stop")
        self.active = None

    def stop_with_position(self, generation):
        self.stop(generation)
        if self.before_switch:
            self.before_switch()
        return self.position

    def fade_out(self, command):
        assert self.active in (None, command.generation)


def register(service, title, seconds, *, ready=True):
    source = service.tracks.database.path.with_name(f"{title}.wav")
    source.write_bytes(title.encode())
    digest = fingerprint(source)
    service.tracks.register(
        source,
        Source(source, FileStamp.read(source), digest, title, "Wykonawca", seconds * 1000),
        "verified",
    )
    track = service.tracks.tracks()[-1]
    if ready:
        settings = service.normalization.settings()
        key = settings.key(digest)
        asset = service.cache.directory / f"{key}.wav"
        with wave.open(str(asset), "wb") as stream:
            stream.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
            stream.writeframes(b"\0" * (192000 * seconds))
        assert service.normalization.claim(key, 1)
        assert service.normalization.publish(
            key,
            FileStamp.read(asset),
            Loudness(-18, -2, 1, -28, 0),
            track.id,
            digest,
            settings,
            1,
        )
    return track.id


class Station:
    def __init__(self, library, table):
        self.library = library
        self.table = table
        self.clock = Clock()
        self.output = Output()
        self.safety = SafetySnapshot(automation_configured=True, session_active=True)
        self.evaluator = ScheduleEvaluator(self.clock)
        self.music = PlaylistPlayback(
            library,
            self.output,
            lambda: self.output.ready,
            now=lambda: self.clock.now().timestamp(),
            allow_started=lambda generation: self.runtime.accepts_start(generation),
            confirm_started=self.output.confirmed.append,
            storage_fault=self.storage_failed,
        )
        self.runtime = RuntimeCoordinator(
            clock=self.clock,
            monotonic=lambda: self.clock.seconds,
            evaluator=self.evaluator,
            read_safety=lambda: self.safety,
            read_timetable=lambda: self.table,
            ready_playlists=lambda: self.library.ready_playlists
            if self.output.ready
            else frozenset(),
            audio=self.music,
            continue_track=self.music.ended,
            current_track_valid=self.music.current_track_valid,
            complete_overlay=lambda generation, failed: self.music.complete_announcement(
                self.runtime, generation, failed
            ),
        )

    def storage_failed(self):
        self.safety = replace(self.safety, storage_available=False)
        self.runtime.tick()

    def observed_start(self):
        self.music.started(self.runtime.scheduled.generation)

    def advance(self, seconds):
        for _ in range(seconds):
            self.clock.seconds += 1
            self.runtime.tick()

    def titles(self):
        return [
            item.track.title
            for item in project_queue(
                self.library.snapshot,
                tuple(self.evaluator.occurrences(self.table, self.clock.now().date())),
                self.clock.now(),
                None,
            )
            if item.track is not None
        ]


@pytest.fixture
def station(tmp_path):
    database = Database(tmp_path / "profile.sqlite3")
    database.initialize()
    library = LibraryService(database, tmp_path / "tools")
    library.cache.recover()
    music = library.playlists.create("Pierwsza")
    second = library.playlists.create("Druga")
    for title in ("A", "B", "C"):
        library.playlists.add(music, register(library, title, 90))
    library.playlists.add(second, register(library, "X", 90))
    library.broadcast.add_announcement(register(library, "Zapowiedź", 5), "Zapowiedź")
    library._publish()
    table = Timetable(
        (
            (
                Slot("Pierwsza", 540, 541, music),
                Slot("Druga", 542, 543, second),
                Slot("Trzecia", 544, 545, music),
                Slot("Czwarta", 546, 547, music),
                Slot("Piąta", 548, 549, music),
            ),
            (),
            (),
            (),
            (),
            (),
            (),
        )
    )
    return Station(library, table)


@pytest.mark.parametrize("restart", [False, True])
def test_cut_track_advances_across_breaks_and_independent_playlists(station, restart):
    assert station.titles() == ["A", "X", "B", "C", "A"]
    station.runtime.tick()
    assert station.music.playing.track.title == "A"
    station.observed_start()
    station.advance(60)
    assert station.output.active is None
    if restart:
        database = station.library.tracks.database
        library = LibraryService(database, database.path.parent / "tools")
        library._publish()
        station = Station(library, station.table)
        station.clock.seconds = 60
    assert station.titles() == ["X", "B", "C", "A"]
    for target, title in ((120, "X"), (240, "B"), (360, "C"), (480, "A")):
        station.advance(target - int(station.clock.seconds))
        assert station.music.playing.track.title == title
        station.observed_start()


def test_queue_edits_skip_unavailable_and_shuffle_keeps_current_cycle(station):
    library = station.library
    key = station.table.weekdays[0][0].playlist_id
    a, b, c = library.snapshot.playlists[key].track_ids
    library.playlists.configure(key, shuffle=True, resume=True)
    library._publish()
    order = playlist_order(library.snapshot.playlists[key], 0)
    station.runtime.tick()
    station.observed_start()
    assert station.music.playing.track.id == order[0]
    station.advance(60)
    library.playlists.move(key, b, a)
    library.tracks.remove(order[0])
    library.snapshot.tracks[order[1]].path.unlink()
    library._publish()
    assert library.snapshot.playlists[key].cursor_order == order
    assert station.titles()[1] == library.snapshot.tracks[order[2]].title
    station.advance(180)
    assert station.music.playing.track.id == order[2]
    assert station.music.playing.track.id in (a, b, c)


def test_sequential_reorder_follows_anchor_and_removal_restarts_at_new_head(station):
    library = station.library
    key = station.table.weekdays[0][0].playlist_id
    a, b, c = library.snapshot.playlists[key].track_ids
    station.runtime.tick()
    station.observed_start()
    station.advance(60)
    library.playlists.move(key, c, b)
    library._publish()
    assert station.titles()[1] == "C"
    library.playlists.remove(key, a)
    library._publish()
    assert station.titles()[1] == "C"


def test_pause_announcement_and_resume_share_position_without_cursor_or_history_dup(station):
    runtime, music, output = station.runtime, station.music, station.output
    runtime.tick()
    station.observed_start()
    station.advance(2)
    assert music.toggle_pause(runtime)
    assert music.playing.paused and output.active is None
    assert music.playing.position_ms == 1234
    station.advance(3)
    assert runtime.active_countdown()[2] == 55000
    paused_generation = runtime.scheduled.generation
    assert music.announce(runtime) == "busy"
    assert music.playing.announcement
    station.observed_start()
    assert music.announce(runtime) == "busy"
    runtime.playback_ended(paused_generation)
    assert music.playing.announcement
    runtime.playback_ended(runtime.scheduled.generation)
    assert music.playing.paused and output.active is None
    assert music.toggle_pause(runtime)
    assert output.started[-1].position_ms == 1234
    assert all(c.monotonic_deadline == 60 for c in output.started)
    station.observed_start()
    station.library._flush_history()
    assert [(e.source, e.event) for e in station.library.playlists.history()] == [
        ("announcement", "ended"),
        ("announcement", "started"),
        ("music", "started"),
    ]
    assert len(output.confirmed) == 3


@pytest.mark.parametrize(
    "fault",
    [
        "stop_paused",
        "stop_overlay",
        "transition_stop",
        "stop_failure",
        "route",
        "clock",
        "expiry",
        "authorization",
        "source",
    ],
)
def test_fault_cancels_pending_music_and_rejects_stale_events(station, fault):
    runtime, music, output = station.runtime, station.music, station.output
    runtime.tick()
    station.observed_start()
    if fault == "transition_stop":
        output.before_switch = runtime.request_stop
        assert music.announce(runtime) == "switch_failed"
        assert runtime.reason == PlaybackReason.STOP
    elif fault == "stop_failure":
        output.stop_failed = True
        assert music.announce(runtime) == "switch_failed"
        assert runtime.reason == PlaybackReason.OUTPUT_STOP_FAILED and len(output.started) == 1
        output.stop_failed = False
        runtime.tick()
    elif fault in ("stop_paused", "expiry", "source"):
        assert music.toggle_pause(runtime)
        if fault == "stop_paused":
            runtime.request_stop()
        elif fault == "expiry":
            station.advance(60)
        else:
            music.playing.track.path.unlink()
            runtime.tick()
        assert not music.toggle_pause(runtime)
    else:
        assert music.announce(runtime) == "busy"
        station.observed_start()
        if fault == "stop_overlay":
            runtime.request_stop()
        elif fault == "route":
            output.ready = False
            runtime.tick()
        elif fault == "clock":
            station.clock.drift = -3600
            runtime.tick()
        else:
            station.safety = replace(station.safety, automation_configured=False)
            runtime.tick()
    generation = output.started[-1].generation
    runtime.playback_ended(generation)
    music.started(generation)
    assert output.active is None and music.playing is None
    assert len(output.started) == (
        2 if fault in ("stop_overlay", "route", "clock", "authorization") else 1
    )


def test_rejected_announcement_keeps_playing_and_write_fault_prevents_gain(station, monkeypatch):
    runtime, music, output = station.runtime, station.music, station.output
    runtime.tick()
    station.observed_start()
    original = output.active
    library = station.library
    library.broadcast.set_quick(
        library.broadcast.add_announcement(register(library, "Długi", 15), "Długi")
    )
    library._publish()
    station.advance(54)
    assert music.announce(runtime) == "too_long"
    assert output.active == original
    # A new station has enough room but only a verified source without a render.
    library.broadcast.set_quick(
        library.broadcast.add_announcement(
            register(library, "Nieprzygotowane", 5, ready=False), "Nieprzygotowane"
        )
    )
    library._publish()
    current = Station(library, station.table)
    current.runtime.tick()
    original = current.output.active
    current.observed_start()
    assert current.music.announce(current.runtime) == "unavailable"
    assert current.output.active == original

    def fail(_entry):
        raise sqlite3.OperationalError("disk is read only")

    blocked = Station(library, station.table)
    monkeypatch.setattr(library, "record_start", fail)
    blocked.runtime.tick()
    blocked.observed_start()
    assert blocked.output.active is None and blocked.output.confirmed == []
    assert blocked.safety.inhibited


def test_forecast_exception_active_track_cutoff_and_durations(station):
    now = station.clock.now()
    key = station.table.weekdays[0][0].playlist_id
    exception = CalendarException(now.date(), ExceptionKind.EVENT, (Slot("Inna", 540, 541, key),))
    station.table = Timetable(station.table.weekdays, (exception,))
    station.runtime.tick()
    station.observed_start()
    playing = station.music.playing
    rows = list(
        project_queue(
            station.library.snapshot,
            tuple(station.evaluator.occurrences(station.table, now.date())),
            now + timedelta(seconds=2),
            OnAir(
                playing.command.occurrence,
                playing.track,
                now,
                88000,
                2000,
                playing.queue_position,
                now + timedelta(seconds=2),
                True,
            ),
        )
    )
    assert rows[0].occurrence.slot.name == "Inna"
    assert rows[1].observed and rows[1].current and rows[1].conditional and rows[1].start == now
    assert rows[1].play_ms == 59950 and rows[1].track.duration_ms == 90000
    assert station.library.snapshot.playlists[key].cursor_track == playing.track.id


def test_announcement_uses_normalized_cache_when_music_uses_original_level(station):
    library = station.library
    expected = station.music._announcement_asset(library.snapshot)
    settings = replace(library.snapshot.settings, enabled=False)
    library.normalization.set_settings(settings)
    library._publish()
    assert expected is not None
    assert expected[0].id not in library.snapshot.ready_tracks
    assert station.music._announcement_asset(library.snapshot) == expected


def test_announcement_that_outlasts_switch_budget_restores_music(station):
    station.runtime.tick()
    station.observed_start()
    station.advance(54)

    def consume_switch_time():
        station.clock.seconds += 0.8

    station.output.before_switch = consume_switch_time
    assert station.music.announce(station.runtime) == "too_long"
    assert station.music.playing.track.title == "A"
    assert station.output.started[-1].position_ms == station.output.position
    assert len(station.output.started) == 2
    station.observed_start()
    key = station.table.weekdays[0][0].playlist_id
    assert station.library.snapshot.playlists[key].cursor_track == station.music.playing.track.id


def test_midi_learn_release_hold_reconnect_and_screen_use_the_same_gate(station):
    runtime, music = station.runtime, station.music
    runtime.tick()
    station.observed_start()
    seen = []
    saved = []

    def trigger(_mapping):
        seen.append(music.announce(runtime))

    def learn(binding):
        saved.append(binding)
        midi.configure((MidiMapping(1, "one", binding, "announce"),), after=0)

    def poll(session, *messages):
        return MidiPoll(ports=(MidiPort("one", session, messages),))

    midi = MidiTrigger(learn, trigger)
    on = MidiPacket(0x7F3C90, 1)
    off = MidiPacket(0x003C90, 1)
    midi.receive(poll(1))
    midi.learn("one", after=0)
    midi.receive(poll(1, on, on))
    assert saved == [MidiBinding(0x90, 0, 60)] and seen == []
    midi.receive(poll(1, off))
    assert music.announce(runtime) == "busy"
    midi.receive(poll(1, on, on, off, on))
    assert seen == ["busy"] and len(station.output.started) == 2
    station.observed_start()
    runtime.playback_ended(runtime.scheduled.generation)
    station.observed_start()
    midi.receive(poll(1, off, on), suppress_through=2)
    assert len(station.output.started) == 3
    midi.receive(poll(2, off, on, on))
    assert len(station.output.started) == 3
    midi.receive(poll(2, off, on))
    assert seen == ["busy", "busy"] and len(station.output.started) == 4


def test_dashboard_connects_pause_announcement_and_air_queue(qapp, qtbot, station):
    class DisconnectedMidi:
        def poll(self, device_id):
            return MidiPoll()

        def close(self):
            pass

    safety = SafetyService(station.library.tracks.database)
    library = LibraryControls(station.library, station.music)
    broadcast = BroadcastControls(
        station.runtime, station.music, DisconnectedMidi(), station.storage_failed
    )
    queue = AirQueueModel(
        station.clock,
        station.evaluator,
        lambda: station.table,
        station.runtime,
        station.music,
        lambda: library.nowPlaying,
    )
    controller = ShellController(
        safety, station.runtime, library=library, broadcast=broadcast, air_queue=queue
    )
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    pause = window.findChild(QQuickItem, "pauseMusicButton")
    announce = window.findChild(QQuickItem, "sendAnnouncementButton")
    air_queue = window.findChild(QQuickItem, "airQueue")
    try:
        controller.refresh_runtime()
        controller.playback_started(station.runtime.scheduled.generation)

        def refresh():
            queue.refresh()
            return (
                queue.rowCount() >= 10
                and queue.data(queue.index(1), next(iter(queue.roleNames())))["observed"]
            )

        qtbot.waitUntil(refresh)
        assert air_queue.property("count") == queue.rowCount()
        assert pause.isEnabled() and announce.isEnabled()
        assert QMetaObject.invokeMethod(pause, "clicked")
        assert pause.property("text") == "Wznów" and station.output.active is None
        assert QMetaObject.invokeMethod(announce, "clicked")
        assert not announce.isEnabled() and station.music.playing.announcement
        window.setProperty("currentPage", 5)
        choose = window.findChild(QQuickItem, "chooseAnnouncementButton")
        assert QMetaObject.invokeMethod(choose, "clicked")
        (picker,) = [
            widget
            for widget in qapp.topLevelWidgets()
            if isinstance(widget, QFileDialog) and widget.isVisible()
        ]
        assert picker.windowModality() == Qt.WindowModality.NonModal
        stop = window.findChild(QQuickItem, "emergencyStopButton")
        assert stop.isEnabled() and QMetaObject.invokeMethod(stop, "clicked")
        assert station.output.active is None and not pause.isEnabled()
    finally:
        controller.close_runtime()
        queue.close()
        broadcast.close()
        window.close()
        safety.finish()


def test_v10_upgrade_enables_continuation_once_and_preserves_safety(tmp_path):
    database = Database(tmp_path / "existing.sqlite3")
    with database.transaction() as connection:
        for migration in MIGRATIONS[:10]:
            for statement in migration:
                connection.execute(statement)
        connection.execute("PRAGMA user_version=10")
        connection.execute("INSERT INTO playlists(id,name,name_key) VALUES('key','Old','old')")
        connection.execute("UPDATE safety_state SET emergency_stop=1")
    database.initialize()
    library = LibraryService(database, tmp_path / "tools")
    assert library.playlists.playlists()[0].resume
    assert library.broadcast.read().quick_id is None
    library.playlists.configure("key", shuffle=False, resume=False)
    database.initialize()
    assert not library.playlists.playlists()[0].resume
    assert library.playlists.playlists()[0].cursor_track is None
    assert database.start_safety_session("b" * 32).emergency_stop


@pytest.mark.parametrize("version", [11, 12])
@pytest.mark.parametrize("with_track", [False, True])
def test_migrate_saved_announcement_and_midi_signal(tmp_path, version, with_track):
    database = Database(tmp_path / "legacy.sqlite3")
    with database.transaction() as connection:
        for migration in MIGRATIONS[:version]:
            for statement in migration:
                connection.execute(statement)
        connection.execute(f"PRAGMA user_version={version}")
        connection.execute(
            """INSERT INTO tracks(id,path,path_key,title,status)
                VALUES(7,'legacy.wav','legacy','Dzwonek','missing')"""
        )
        connection.execute(
            """UPDATE broadcast_controls SET announcement_track=?,midi_device='10:11:Deck',
                midi_family=176,midi_channel=3,midi_control=87""",
            (7 if with_track else None,),
        )
        connection.execute("UPDATE safety_state SET emergency_stop=1")
    database.initialize()
    store = BroadcastStore(database)
    settings = store.read()
    assert settings.device_id == "10:11:Deck"
    (mapping,) = settings.mappings
    assert mapping == MidiMapping(
        1, "10:11:Deck", MidiBinding(176, 3, 87), "announce", 1 if with_track else None
    )
    if with_track:
        assert settings.announcement().track_id == 7
        assert settings.announcement().name == "Dzwonek"
    else:
        assert settings.announcement() is None
    database.initialize()
    assert store.read() == settings
    assert database.start_safety_session("b" * 32).emergency_stop


def test_mapping_editor_dispatches_multiple_devices_and_actions_without_overlap(qapp, station):
    class SimulatedMidi:
        def close(self):
            pass

    library = station.library
    custom = library.broadcast.add_announcement(register(library, "Drugi", 4), "Drugi")
    quick = library.broadcast.read().quick_id
    library._publish()
    broadcast = BroadcastControls(
        station.runtime, station.music, SimulatedMidi(), station.storage_failed
    )
    first, second = "1:2:Pad", "3:4:Keys"
    devices = (MidiDevice(first, "Pad"), MidiDevice(second, "Keys"))

    def events(*messages, device=first, session=1):
        poll = MidiPoll(
            devices,
            (
                MidiPort(
                    first,
                    session,
                    tuple(MidiPacket(packet, perf_counter()) for packet in messages)
                    if device == first
                    else (),
                ),
                MidiPort(
                    second,
                    2,
                    tuple(MidiPacket(packet, perf_counter()) for packet in messages)
                    if device == second
                    else (),
                ),
            ),
        )
        broadcast._poll = poll
        broadcast._controls.receive(poll, suppress_through=broadcast._midi_suppress_through)
        broadcast.refresh()

    note_off, note_on = 0x003C90, 0x7F3C90
    pause_off, pause_on = 0x0013B1, 0x7F13B1
    try:
        station.runtime.tick()
        station.observed_start()
        events()
        broadcast.selectDevice(first)
        broadcast.learnMapping(0, first, "announce", custom)
        events(note_on, note_off, note_on)
        assert not station.music.playing.announcement
        (learned,) = library.broadcast.read().mappings
        assert learned.announcement_id == custom
        assert not broadcast.saveMapping(0, first, 144, 1, 60, "resume", 0)
        assert broadcast.data["editResult"] == "duplicate_mapping"
        assert broadcast.saveMapping(0, second, 144, 1, 60, "resume", 0)
        assert broadcast.saveMapping(0, first, 176, 2, 19, "pause", 0)

        events(note_on)
        assert not station.music.playing.announcement
        events(note_off, note_on, note_on)
        assert station.music.playing.announcement_id == custom
        broadcast.sendAnnouncement()
        assert station.music.playing.announcement_id == custom
        assert len(station.output.started) == 2
        station.observed_start()
        station.runtime.playback_ended(station.runtime.scheduled.generation)
        station.observed_start()
        broadcast.refresh()

        events(pause_off, pause_on, pause_on)
        assert station.music.playing.paused and station.output.active is None
        events(note_off, note_on, device=second)
        assert not station.music.playing.paused
        assert station.music.playing.position_ms == station.output.position
        station.observed_start()
        assert broadcast.saveMapping(learned.id, first, 144, 1, 60, "announce", quick)
        events(note_off, note_on, session=3)
        assert not station.music.playing.announcement
        events(note_off, note_on, session=3)
        assert station.music.playing.announcement_id == quick
        generation = station.runtime.scheduled.generation
        station.safety = replace(station.safety, emergency_stop=True)
        station.runtime.tick()
        events(note_off, note_on, device=second, session=3)
        broadcast.sendSelectedAnnouncement(custom)
        assert station.output.active is None and station.output.started[-1].generation == generation

        broadcast.removeMapping(learned.id)
        assert learned.id not in {item.id for item in library.broadcast.read().mappings}
        library.broadcast.remove_announcement(custom)
        assert library.broadcast.read().quick_id == quick
    finally:
        broadcast.close()
