import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

from PySide6.QtCore import QDateTime, QLockFile, QMetaObject, QObject, QPointF, Qt
from PySide6.QtGui import QColor
from PySide6.QtQuick import QQuickItem

from zap_radio import main as app_main
from zap_radio.core.safety import SafetyService, SafetyStorageError
from zap_radio.database.schedule_store import ScheduleStore
from zap_radio.database.store import Database
from zap_radio.main import load_shell, run_instance
from zap_radio.scheduler.evaluator import Clock, PlaybackReason, ScheduleEvaluator
from zap_radio.scheduler.runtime import PlaybackPort, RuntimeCoordinator
from zap_radio.scheduler.timetable import Slot, Weekday
from zap_radio.ui.controller import ShellController


def test_qml_shell_loads_and_stop_persists(qapp, qtbot, tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    safety = SafetyService(database)
    controller = ShellController(safety)
    engine = load_shell(controller)
    windows = engine.rootObjects()
    assert len(windows) == 1
    window = windows[0]
    assert window.title() == "ZAP Radio"
    logo_url = window.property("schoolLogo")
    if app_main.LOGO.is_file():
        assert Path(logo_url.toLocalFile()) == app_main.LOGO
    else:
        assert logo_url.isEmpty()
    window.setProperty("currentTime", QDateTime.fromString("2026-12-03T12:00:00", Qt.ISODate))
    assert "3 grudnia 2026" in window.findChild(QObject, "dashboardClock").property("text")
    button = window.findChild(QObject, "emergencyStopButton")
    assert button is not None
    with qtbot.waitSignal(controller.stateChanged, timeout=1000):
        assert QMetaObject.invokeMethod(button, "clicked")
    assert controller.stopActive
    assert controller.stopSaved
    window.close()
    safety.finish()
    assert ShellController(SafetyService(database)).stopSaved


def test_unbranded_shell_uses_a_generic_tray_icon(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(app_main, "LOGO", tmp_path / "absent.png")
    safety = SafetyService(Database(tmp_path / "state.sqlite3"))
    controller = ShellController(safety)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    try:
        assert window.property("schoolLogo").isEmpty()
        assert not app_main.tray_icon(qapp).isNull()
    finally:
        window.close()
        safety.finish()


def test_theme_switch_stays_at_bottom_left_when_resizing(qapp, qtbot, tmp_path):
    safety = SafetyService(Database(tmp_path / "state.sqlite3"))
    controller = ShellController(safety)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    sidebar = window.findChild(QQuickItem, "navigationSidebar")
    switch = window.findChild(QQuickItem, "themeSwitch")
    stop = window.findChild(QQuickItem, "emergencyStopButton")

    def controls_are_in_their_corners():
        sidebar_top = sidebar.mapToScene(QPointF()).y()
        position = switch.mapToItem(sidebar, QPointF())
        bottom_gap = sidebar.height() - (position.y() + switch.height())
        stop_position = stop.mapToScene(QPointF())
        return (
            abs(sidebar_top + sidebar.height() - window.height()) < 1
            and switch.isVisible()
            and 0 <= position.x() <= 24
            and 0 <= bottom_gap <= 24
            and stop_position.y() < sidebar_top
            and stop_position.x() >= window.width() * 2 / 3
            and stop_position.x() + stop.width() <= window.width()
        )

    try:
        for width, height in ((840, 540), (1366, 768), (1920, 1080)):
            window.resize(width, height)
            qtbot.waitUntil(controls_are_in_their_corners, timeout=1500)

        assert switch.setProperty("checked", True)
        qtbot.waitUntil(lambda: window.color() == QColor("#0C121C"), timeout=1500)
        assert switch.setProperty("checked", False)
        qtbot.waitUntil(lambda: window.color() == QColor("#F3F6FA"), timeout=1500)
    finally:
        window.close()
        safety.finish()


def test_shell_reports_invalid_database_and_locks_out(qapp, tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    database.path.write_bytes(b"corrupt")
    controller = ShellController(SafetyService(database))
    assert controller.stopActive
    assert not controller.storageAvailable


def test_shell_reports_unsaved_stop_and_remains_locked(qapp, tmp_path, monkeypatch):
    database = Database(tmp_path / "state.sqlite3")
    safety = SafetyService(database)
    controller = ShellController(safety)

    def fail_write(session_id):
        assert safety.snapshot.stop_pending
        assert safety.snapshot.inhibited
        assert not safety.snapshot.emergency_stop
        raise SafetyStorageError("read-only storage")

    monkeypatch.setattr(database, "engage_emergency_stop", fail_write)
    engine = load_shell(controller)
    window = engine.rootObjects()[0]
    controller.requestStop()
    assert controller.stopActive
    assert not controller.storageAvailable
    assert not controller.stopSaved
    status = window.findChild(QObject, "safetyStatusCard")
    assert status.property("value") == "Błąd danych bezpieczeństwa"
    window.close()
    safety.finish()
    assert SafetyService(database).snapshot.recovery_required


def test_shell_reports_unclean_shutdown_separately_from_saved_stop(qapp, tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    SafetyService(database)
    safety = SafetyService(database)
    controller = ShellController(safety)
    engine = load_shell(controller)
    window = engine.rootObjects()[0]
    assert controller.storageAvailable
    assert controller.recoveryRequired
    assert not controller.stopSaved
    assert window.findChild(QObject, "safetyStatusCard").property("value") == (
        "Wymagana kontrola po restarcie"
    )
    window.close()
    safety.finish()


def test_source_entry_point_runs_with_a_temporary_profile():
    subprocess.run([sys.executable, "-m", "zap_radio", "--smoke-test"], check=True, timeout=15)


def test_second_instance_cannot_open_the_database(qapp, tmp_path):
    first_instance = QLockFile(str(tmp_path / "instance.lock"))
    assert first_instance.tryLock(0)
    try:
        assert run_instance(qapp, tmp_path, smoke_test=True) == 2
        assert not (tmp_path / "radio.sqlite3").exists()
    finally:
        first_instance.unlock()


def test_qt_runtime_ticks_from_database_and_silences_before_persisting_stop(qapp, qtbot, tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    database.initialize()
    with database.transaction() as connection:
        connection.execute("UPDATE safety_state SET automation_enabled = 1")
    safety = SafetyService(database)
    store = ScheduleStore(database)
    store.replace_weekday(Weekday.MONDAY, (Slot("Morning break", 540, 550, "ready"),))
    clock = Mock(spec=Clock)
    clock.now.return_value = datetime(2026, 12, 7, 7, 59, 59, 875000, tzinfo=UTC)
    elapsed = Mock(return_value=100.0)
    backend = Mock(spec=PlaybackPort)

    def observe_stop(generation):
        assert generation == backend.start.call_args.args[0].generation
        assert not safety.snapshot.emergency_stop

    backend.stop.side_effect = observe_stop
    runtime = RuntimeCoordinator(
        clock=clock,
        monotonic=elapsed,
        evaluator=ScheduleEvaluator(clock),
        read_safety=lambda: safety.snapshot,
        read_timetable=store.read,
        ready_playlists=lambda: frozenset({"ready"}),
        audio=backend,
    )
    controller = ShellController(safety, runtime)
    engine = load_shell(controller)
    window = engine.rootObjects()[0]
    try:
        controller.refresh_runtime()
        assert controller.scheduleReason == PlaybackReason.OUTSIDE_SLOT.value
        assert runtime.next_delay_ms() == 125
        clock.now.return_value = datetime(2026, 12, 7, 8, tzinfo=UTC)
        elapsed.return_value = 100.125
        qtbot.waitUntil(lambda: backend.start.call_count == 1, timeout=1500)
        button = window.findChild(QObject, "emergencyStopButton")
        assert QMetaObject.invokeMethod(button, "clicked")
        backend.stop.assert_called_once()
        assert controller.stopSaved
        assert controller.scheduleReason == PlaybackReason.STOP.value
    finally:
        controller.close_runtime()
        window.close()
        safety.finish()
