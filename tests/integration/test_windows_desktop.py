from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import QMetaObject, QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QSystemTrayIcon

from zap_radio.core.safety import SafetyService
from zap_radio.database.store import Database
from zap_radio.diagnostics import local_diagnostics
from zap_radio.main import LOGO, load_shell
from zap_radio.ui import desktop as adapter
from zap_radio.ui.controller import ShellController


class Tray(QObject):
    activated = Signal(QSystemTrayIcon.ActivationReason)
    ActivationReason = QSystemTrayIcon.ActivationReason
    available = True

    def __init__(self, _icon, parent):
        super().__init__(parent)
        self.setContextMenu = Mock()
        self.setToolTip = Mock()
        self.show = Mock()
        self.hide = Mock()

    @classmethod
    def isSystemTrayAvailable(cls):
        return cls.available


def test_tray_hide_show_stop_and_exit(qapp, qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(adapter, "QSystemTrayIcon", Tray)
    quit_app = Mock()
    monkeypatch.setattr(qapp, "quit", quit_app)
    safety = SafetyService(Database(tmp_path / "radio.sqlite3"))
    controller = ShellController(safety)
    with local_diagnostics(tmp_path) as diagnostics:
        controls = adapter.DesktopControls(
            qapp, QIcon(str(LOGO)), controller.requestStop, None, diagnostics
        )
        engine = load_shell(controller, desktop=controls)
        (window,) = engine.rootObjects()
        controls.bind_window(window, background=True)
        try:
            assert not window.isVisible()
            controls._tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
            assert window.isVisible()
            window.showMinimized()
            qtbot.waitUntil(lambda: not window.isVisible())
            stop = next(action for action in controls._menu.actions() if "STOP" in action.text())
            stop.trigger()
            assert controller.stopSaved and not controller.automationAllowed
            controls.showWindow()
            window.close()
            dialog = window.findChild(QObject, "closeChoice")
            assert window.isVisible() and dialog.property("visible")
            assert QMetaObject.invokeMethod(
                window.findChild(QObject, "keepRunningButton"), "clicked"
            )
            assert not window.isVisible()
            controls.showWindow()
            window.close()
            assert QMetaObject.invokeMethod(
                window.findChild(QObject, "exitFromCloseButton"), "clicked"
            )
            quit_app.assert_called_once()
            assert controls.exiting
        finally:
            controls.close()
            controls.requestExit()
            window.close()
            safety.finish()


def test_background_launch_stays_visible_when_tray_is_unavailable(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(adapter, "QSystemTrayIcon", Tray)
    monkeypatch.setattr(Tray, "available", False)
    safety = SafetyService(Database(tmp_path / "radio.sqlite3"))
    controller = ShellController(safety)
    with local_diagnostics(tmp_path) as diagnostics:
        controls = adapter.DesktopControls(
            qapp, QIcon(str(LOGO)), controller.requestStop, None, diagnostics
        )
        engine = load_shell(controller, desktop=controls)
        (window,) = engine.rootObjects()
        try:
            controls.bind_window(window, background=True)
            assert window.isVisible()
            assert not controls.trayAvailable
        finally:
            controls.close()
            window.close()
            safety.finish()


def test_startup_setting_preserves_readback_on_failure(qapp, tmp_path):
    startup = SimpleNamespace(state=Mock(return_value="off"), set_enabled=Mock())
    with local_diagnostics(tmp_path) as diagnostics:
        controls = adapter.DesktopControls(qapp, QIcon(), Mock(), startup, diagnostics)
        try:
            startup.state.return_value = "on"
            controls.setStartup(True)
            startup.set_enabled.assert_called_once_with(True)
            assert controls.startupState == "on"
            startup.set_enabled.side_effect = PermissionError
            controls.setStartup(False)
            assert controls.startupState == "on"
            assert controls.message == "startup_error"
        finally:
            controls.close()
    log = (tmp_path / "diagnostics" / "radio.log").read_text(encoding="utf-8")
    assert "startup_enabled" in log and "startup_write_failed" in log
