from datetime import UTC, date, datetime
from unittest.mock import Mock

from PySide6.QtCore import Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from zap_radio.core.safety import SafetyService
from zap_radio.database.store import Database
from zap_radio.main import load_shell
from zap_radio.scheduler.evaluator import Clock, ScheduleEvaluator
from zap_radio.scheduler.timetable import CalendarException, ExceptionKind, Slot, Timetable, Weekday
from zap_radio.ui.controller import ShellController
from zap_radio.ui.dashboard import DashboardControls


def test_dashboard_shows_warsaw_break_and_next_effective_date(qapp, tmp_path):
    safety = SafetyService(Database(tmp_path / "dashboard.sqlite3"))
    clock = Mock(spec=Clock)
    clock.now.return_value = datetime(2026, 12, 7, 8, 2, tzinfo=UTC)
    break_slot = Slot("Przerwa poranna", 540, 550, "school")
    week = [()] * 7
    week[Weekday.MONDAY] = week[Weekday.TUESDAY] = (break_slot,)
    timetable = Timetable(tuple(week), (CalendarException(date(2026, 12, 8), ExceptionKind.EXAM),))
    dashboard = DashboardControls(
        clock, ScheduleEvaluator(clock), lambda: timetable, lambda: {"school": "Poranek"}
    )
    dashboard.refresh()
    assert dashboard.data["time"] == "09:02:00"
    assert dashboard.data["current"]["playlist"] == "Poranek"
    assert dashboard.data["secondsLeft"] == 480
    assert dashboard.data["next"]["date"] == "2026-12-14"
    controller = ShellController(safety, dashboard=dashboard)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    try:
        assert "09:02:00" in window.findChild(QQuickItem, "dashboardClock").property("text")
        for page in range(6):
            window.setProperty("currentPage", page)
            assert window.findChild(QQuickItem, "emergencyStopButton").isVisible()
    finally:
        window.close()
        safety.finish()


def test_keyboard_navigates_between_sections_and_triggers_global_stop(qapp, qtbot, tmp_path):
    safety = SafetyService(Database(tmp_path / "keyboard.sqlite3"))
    controller = ShellController(safety)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()

    def find_item(parent, name):
        if parent.objectName() == name:
            return parent
        for child in parent.childItems():
            if (item := find_item(child, name)) is not None:
                return item
        return None

    try:
        window.requestActivate()
        qtbot.waitUntil(window.isActive)
        first = find_item(window.contentItem(), "navigation0")
        second = find_item(window.contentItem(), "navigation1")
        first.forceActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_Tab)
        assert second.hasActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_Space)
        assert window.property("currentPage") == 1
        QTest.keyClick(window, Qt.Key.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
        qtbot.waitUntil(lambda: controller.stopSaved)
    finally:
        window.close()
        safety.finish()


def test_warsaw_clock_uses_summer_and_winter_offsets_across_an_exception(qapp):
    clock = Mock(spec=Clock)
    slot = Slot("Poniedziałek", 540, 550, "school")
    week = [(slot,), (), (), (), (), (), ()]
    timetable = Timetable(tuple(week), (CalendarException(date(2026, 10, 26), ExceptionKind.EXAM),))
    display = DashboardControls(clock, ScheduleEvaluator(clock), lambda: timetable, dict)
    clock.now.return_value = datetime(2026, 10, 24, 21, 59, 59, tzinfo=UTC)
    display.refresh()
    assert display.data["zone"] == "CEST"
    assert display.data["next"]["date"] == "2026-11-02"
    assert (
        display.data["nextSeconds"]
        == (datetime(2026, 11, 2, 8, tzinfo=UTC) - clock.now.return_value).total_seconds()
    )
    assert "activeMode" not in display.data
    clock.now.return_value = datetime(2026, 10, 25, 1, 0, tzinfo=UTC)
    display.refresh()
    assert display.data["zone"] == "CET"
    assert display.data["time"] == "02:00:00"
