from datetime import UTC, datetime
from unittest.mock import Mock

from PySide6.QtCore import QMetaObject
from PySide6.QtQuick import QQuickItem

from zap_radio.core.safety import SafetyService
from zap_radio.database.playlists import HistoryEntry
from zap_radio.database.schedule_store import ScheduleStorageError, ScheduleStore
from zap_radio.database.store import Database
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.service import LibraryService
from zap_radio.main import load_shell
from zap_radio.scheduler.evaluator import Clock, ScheduleEvaluator
from zap_radio.scheduler.timetable import Weekday
from zap_radio.ui.controller import ShellController
from zap_radio.ui.library import LibraryControls
from zap_radio.ui.schedule import ScheduleControls


def test_schedule_editor_writes_and_validates_operator_changes(qapp, tmp_path, monkeypatch):
    database = Database(tmp_path / "profile.sqlite3")
    safety = SafetyService(database)
    service = LibraryService(database, tmp_path / "tools")
    playlist = service.playlists.create("Poranek")
    service._publish()
    library = LibraryControls(service, PlaylistPlayback(service, Mock(), lambda: False))
    clock = Mock(spec=Clock)
    clock.now.return_value = datetime(2026, 12, 7, 8, tzinfo=UTC)
    store = ScheduleStore(database)
    schedule = ScheduleControls(store, ScheduleEvaluator(clock), library.playlist_names)
    controller = ShellController(safety, library=library, schedule=schedule)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()

    def item(name):
        return window.findChild(QQuickItem, name)

    try:
        window.setProperty("currentPage", 1)
        assert QMetaObject.invokeMethod(item("addScheduleSlot"), "clicked")
        for field, value in (
            ("scheduleSlotName", "Duża przerwa"),
            ("scheduleSlotStart", "09:00"),
            ("scheduleSlotEnd", "09:10"),
        ):
            item(field).setProperty("text", value)
        item("scheduleSlotPlaylist").setProperty("currentIndex", 0)
        save = item("saveScheduleSlot")
        assert save.isEnabled()
        assert QMetaObject.invokeMethod(save, "clicked")
        assert schedule.message == "saved"
        assert store.read().weekdays[Weekday.MONDAY][0].playlist_id == playlist
        assert not schedule.saveSlot(0, "", -1, "Overlap", "09:09", "09:30", playlist, True)
        assert not schedule.saveSlot(0, "", -1, "Invalid", "24:01", "24:05", playlist, True)
        assert not schedule.saveSlot(0, "", -1, "Missing", "10:00", "10:15", "gone", True)
        assert len(store.read().weekdays[Weekday.MONDAY]) == 1
        assert schedule.copyDay(0, 1)
        assert schedule.week[0] == schedule.week[1]
        assert not schedule.saveException("2026-02-29", "exam", False)
        assert schedule.saveException("2026-12-08", "exam", False)
        assert schedule.exceptions[0]["slots"] == []
        assert schedule.saveSlot(1, "2026-12-08", -1, "Inna", "12:30", "12:45", playlist, False)
        assert not schedule.exceptions[0]["slots"][0]["enabled"]
        assert schedule.removeException("2026-12-08")
        assert not schedule.exceptions
        assert schedule.saveException("2027-03-28", "event", False)
        assert not schedule.saveSlot(6, "2027-03-28", -1, "DST", "02:30", "03:30", playlist, True)
        with monkeypatch.context() as blocked:
            blocked.setattr(store, "replace_weekday", Mock(side_effect=ScheduleStorageError))
            assert not schedule.removeSlot(0, "", 0)
            assert schedule.message == "storage_error"
            assert schedule.current is None
        assert schedule.removeSlot(0, "", 0)
        assert schedule.current is not None
        assert not schedule.week[0]
    finally:
        window.close()
        safety.finish()


def test_history_filters_the_latest_events_in_the_operator_view(qapp, qtbot, tmp_path):
    database = Database(tmp_path / "profile.sqlite3")
    safety = SafetyService(database)
    service = LibraryService(database, tmp_path / "tools")
    instant = int(datetime(2026, 12, 7, 8, tzinfo=UTC).timestamp())
    service.playlists.write_history(
        (
            HistoryEntry(instant, "Poranek", "Sygnał", "started"),
            HistoryEntry(instant + 1, "Obiad", "Instrumentalny", "failed"),
        ),
        instant + 1,
    )
    service._publish()
    library = LibraryControls(service, PlaylistPlayback(service, Mock(), lambda: False))
    controller = ShellController(safety, library=library)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    try:
        window.setProperty("currentPage", 4)
        history = window.findChild(QQuickItem, "historyEntries")
        query = window.findChild(QQuickItem, "historySearch")
        event = window.findChild(QQuickItem, "historyEventFilter")
        qtbot.waitUntil(lambda: history.property("count") == 2)
        assert library.history[0]["when"] == "07.12.2026 09:00"
        query.setProperty("text", "oBiaD")
        qtbot.waitUntil(lambda: history.property("count") == 1)
        event.setProperty("currentIndex", 1)
        qtbot.waitUntil(lambda: history.property("count") == 0)
        query.setProperty("text", "")
        qtbot.waitUntil(lambda: history.property("count") == 1)
    finally:
        window.close()
        safety.finish()
