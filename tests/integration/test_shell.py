import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QDateTime, QLockFile, QMetaObject, QObject, Qt

from zap_radio.core.safety import SafetyService, SafetyStorageError
from zap_radio.database.store import Database
from zap_radio.main import load_shell, run_instance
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
    assert Path(window.property("schoolLogo").toLocalFile()).is_file()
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
