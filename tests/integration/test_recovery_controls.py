from threading import Event

import pytest
from PySide6.QtCore import QLockFile, QMetaObject, QObject, QPointF, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtQuick import QQuickItem
from PySide6.QtWidgets import QFileDialog, QMessageBox

from zap_radio.core.safety import SafetyService
from zap_radio.database.recovery import ConfigurationRecovery, RecoveryError, RecoveryProblem
from zap_radio.database.schedule_store import ScheduleStore
from zap_radio.database.store import Database
from zap_radio.main import load_shell, run_instance
from zap_radio.scheduler.timetable import Slot, Weekday
from zap_radio.ui.controller import ShellController
from zap_radio.ui.recovery import RecoveryControls


def click(window, name):
    button = window.findChild(QObject, name)
    assert button.isVisible()
    assert button.isEnabled()
    assert QMetaObject.invokeMethod(button, "clicked")


def test_stop_fits_in_a_narrow_recovery_window(qapp, qtbot, tmp_path):
    font = qapp.font()
    qapp.setFont(QFont("Segoe UI", 11))
    database = Database(tmp_path / "radio.sqlite3")
    safety = SafetyService(database)
    controller = ShellController(safety)
    controls = RecoveryControls(ConfigurationRecovery(database))
    engine = load_shell(controller, controls)
    (window,) = engine.rootObjects()
    try:
        window.setProperty("currentPage", 5)
        controls._select_restore(tmp_path / ("Backup-" + "x" * 140 + ".sqlite3"))
        window.resize(840, 540)
        stop = window.findChild(QQuickItem, "emergencyStopButton")

        def stop_is_inside_window():
            return stop.mapToScene(QPointF()).x() + stop.width() <= window.width()

        qtbot.waitUntil(stop_is_inside_window)
        click(window, "emergencyStopButton")
        assert controller.stopSaved
    finally:
        window.close()
        safety.finish()
        qapp.setFont(font)


def test_stop_stays_available_in_picker_and_during_backup(qapp, qtbot, tmp_path, monkeypatch):
    database = Database(tmp_path / "profile" / "radio.sqlite3")
    safety = SafetyService(database)
    controller = ShellController(safety)
    recovery = ConfigurationRecovery(database)
    controls = RecoveryControls(recovery)
    engine = load_shell(controller, controls)
    (window,) = engine.rootObjects()
    window.setProperty("currentPage", 5)
    start_copy = Event()
    release_copy = Event()
    actual_backup = recovery.backup

    def wait_then_backup(destination):
        start_copy.set()
        release_copy.wait(5)
        actual_backup(destination)

    monkeypatch.setattr(recovery, "backup", wait_then_backup)
    try:
        click(window, "backupConfigurationButton")
        (chooser,) = [
            widget for widget in qapp.topLevelWidgets() if isinstance(widget, QFileDialog)
        ]
        assert chooser.windowModality() == Qt.WindowModality.NonModal
        assert window.findChild(QObject, "emergencyStopButton").isEnabled()
        chooser.fileSelected.emit(str(tmp_path))
        chooser.reject()
        qtbot.waitUntil(start_copy.is_set)
        assert controls.busy
        click(window, "emergencyStopButton")
        assert controller.stopSaved
        release_copy.set()
        qtbot.waitUntil(lambda: not controls.busy, timeout=3000)
        assert not controls.failed
        assert controls.message.startswith("Zapisano kopię konfiguracji")
        assert len(list(tmp_path.glob("ZAP-Radio-*.sqlite3"))) == 1
    finally:
        release_copy.set()
        controls.finish_backup()
        window.close()
        safety.finish()


def test_backup_reports_denied_folder_and_allows_retry(qapp, qtbot, tmp_path, monkeypatch):
    profile = tmp_path / "profile"
    documents = tmp_path / "Documents"
    documents.mkdir()
    denied = tmp_path / "denied"
    denied.mkdir()
    database = Database(profile / "radio.sqlite3")
    safety = SafetyService(database)
    controller = ShellController(safety)
    recovery = ConfigurationRecovery(database)
    controls = RecoveryControls(recovery)
    engine = load_shell(controller, controls)
    (window,) = engine.rootObjects()
    window.setProperty("currentPage", 5)
    actual_backup = recovery.backup

    def deny_first_folder(destination):
        if destination.parent == denied:
            raise RecoveryError(RecoveryProblem.FILE_UNAVAILABLE)
        actual_backup(destination)

    monkeypatch.setattr(recovery, "backup", deny_first_folder)
    monkeypatch.setattr(QStandardPaths, "writableLocation", lambda location: str(documents))

    def choose_folder(directory):
        click(window, "backupConfigurationButton")
        (chooser,) = [
            widget
            for widget in qapp.topLevelWidgets()
            if isinstance(widget, QFileDialog) and widget.isVisible()
        ]
        assert chooser.directory().absolutePath() == documents.as_posix()
        chooser.setDirectory(str(directory))
        chooser.accept()
        assert controls.busy
        qtbot.waitUntil(lambda: not controls.busy, timeout=3000)

    try:
        choose_folder(denied)
        assert controls.failed
        assert (
            controls.message == "Nie można zapisać kopii w wybranym folderze. Wybierz inny folder."
        )
        assert not list(denied.iterdir())
        choose_folder(documents)
        assert not controls.failed
        assert controls.message.startswith("Zapisano kopię konfiguracji")
        assert len(list(documents.glob("ZAP-Radio-*.sqlite3"))) == 1
    finally:
        controls.finish_backup()
        window.close()
        safety.finish()


@pytest.mark.parametrize("output_stopped", [True, False])
def test_restore_in_normal_entry_point_requires_confirmed_output_stop(
    qapp, tmp_path, monkeypatch, output_stopped
):
    profile = tmp_path / "profile"
    database = Database(profile / "radio.sqlite3")
    database.initialize()
    store = ScheduleStore(database)
    morning = Slot("Morning break", 540, 550, "morning")
    store.replace_weekday(Weekday.MONDAY, (morning,))
    archive = tmp_path / "configuration.sqlite3"
    ConfigurationRecovery(database).backup(archive)
    store.replace_weekday(Weekday.MONDAY, ())
    safety = SafetyService(database)
    safety.request_stop()
    safety.finish()

    messages = []
    restore_attempts = []
    original_restore = ConfigurationRecovery.restore_offline

    def observe_restore(recovery, selected):
        contender = QLockFile(str(profile / "instance.lock"))
        assert not contender.tryLock(0)
        with database.connect() as connection:
            assert connection.execute("SELECT active_session FROM safety_state").fetchone() == (
                None,
            )
        restore_attempts.append(selected)
        return original_restore(recovery, selected)

    def operate_shell(controller, controls):
        engine = load_shell(controller, controls)
        (window,) = engine.rootObjects()
        window.setProperty("currentPage", 5)
        controls._select_restore(archive)
        QTimer.singleShot(0, lambda: click(window, "confirmRestoreButton"))
        return engine

    monkeypatch.setattr("zap_radio.main.load_shell", operate_shell)
    monkeypatch.setattr(ShellController, "close_runtime", lambda self: output_stopped)
    monkeypatch.setattr(ConfigurationRecovery, "restore_offline", observe_restore)
    for action in ("information", "warning"):
        monkeypatch.setattr(QMessageBox, action, lambda parent, title, text: messages.append(text))

    watchdog = QTimer()
    watchdog.setSingleShot(True)
    watchdog.timeout.connect(qapp.quit)
    watchdog.start(3500)
    try:
        exit_code = run_instance(qapp, profile)
    finally:
        watchdog.stop()
    if output_stopped:
        assert exit_code == 0
        assert restore_attempts == [archive]
        assert store.read().weekdays[Weekday.MONDAY] == (morning,)
        restored = SafetyService(database)
        assert restored.snapshot.emergency_stop
        assert restored.snapshot.recovery_required
        assert not restored.snapshot.automation_allowed
        restored.finish()
        assert "Przywrócono konfigurację" in messages[0]
    else:
        assert exit_code == 1
        assert not restore_attempts
        assert not store.read().weekdays[Weekday.MONDAY]
        assert "Nie potwierdzono zatrzymania dźwięku" in messages[0]
