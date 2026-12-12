"""Qt tray, window lifecycle, startup preference and diagnostics entry points."""

from collections.abc import Callable

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QIcon, QWindow
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from zap_radio.diagnostics import Diagnostics
from zap_radio.windows import StartupRegistration


class DesktopControls(QObject):
    changed = Signal()

    def __init__(
        self,
        app: QApplication,
        icon: QIcon,
        stop: Callable[[], None],
        startup: StartupRegistration | None,
        diagnostics: Diagnostics,
    ) -> None:
        super().__init__()
        self._app = app
        self._quit_on_close = app.quitOnLastWindowClosed()
        self._diagnostics = diagnostics
        self._startup = startup
        self._startup_state = "unavailable"
        self._message = ""
        self._exiting = False
        self._maximized = False
        self._window: QWindow | None = None
        self._tray = QSystemTrayIcon(icon, self)
        self._menu = QMenu()
        self._menu.addAction("Pokaż okno", self.showWindow)
        self._menu.addAction("Ukryj okno w zasobniku", self.hideWindow)
        self._menu.addSeparator()
        self._menu.addAction("STOP awaryjny", stop)
        self._menu.addSeparator()
        self._menu.addAction("Zakończ ZAP Radio", self.requestExit)
        self._tray.setContextMenu(self._menu)
        self._tray.setToolTip("ZAP Radio")
        self._tray.activated.connect(self._activate)
        self._tray_available = not icon.isNull() and QSystemTrayIcon.isSystemTrayAvailable()
        self._read_startup()

    @Property(bool, constant=True)
    def trayAvailable(self) -> bool:
        return self._tray_available

    @Property(bool, notify=changed)
    def exiting(self) -> bool:
        return self._exiting

    @Property(str, notify=changed)
    def startupState(self) -> str:
        return self._startup_state

    @Property(str, notify=changed)
    def message(self) -> str:
        return self._message

    @Property(bool, notify=changed)
    def diagnosticsAvailable(self) -> bool:
        return self._diagnostics.available

    def bind_window(self, window: QWindow, *, background: bool) -> None:
        self._window = window
        if self._tray_available:
            self._app.setQuitOnLastWindowClosed(False)
            self._tray.show()
            window.visibilityChanged.connect(self._visibility_changed)
            if background:
                self.hideWindow()

    def close(self) -> None:
        self._tray.hide()
        self._tray.setContextMenu(None)
        self._menu.close()
        self._app.setQuitOnLastWindowClosed(self._quit_on_close)

    def set_status(self, label: str) -> None:
        self._tray.setToolTip(f"ZAP Radio · {label}")

    @Slot(QWindow.Visibility)
    def _visibility_changed(self, visibility: QWindow.Visibility) -> None:
        if visibility == QWindow.Visibility.Minimized:
            QTimer.singleShot(0, self._hide_if_minimized)
        elif visibility in (QWindow.Visibility.Windowed, QWindow.Visibility.Maximized):
            self._maximized = visibility == QWindow.Visibility.Maximized

    def _hide_if_minimized(self) -> None:
        if self._window is not None and self._window.visibility() == QWindow.Visibility.Minimized:
            self.hideWindow()

    def _activate(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.showWindow()

    @Slot()
    def showWindow(self) -> None:
        window = self._window
        if window is not None and not self._exiting:
            if self._maximized:
                window.showMaximized()
            else:
                window.showNormal()
            window.raise_()
            window.requestActivate()

    @Slot()
    def hideWindow(self) -> None:
        if self._tray_available and self._window is not None:
            self._window.hide()

    @Slot()
    def requestExit(self) -> None:
        if not self._exiting:
            self._exiting = True
            self.changed.emit()
            self._app.quit()

    def _read_startup(self) -> None:
        if self._startup is not None:
            try:
                self._startup_state = self._startup.state()
            except OSError:
                self._startup_state = "error"

    @Slot(bool)
    def setStartup(self, enabled: bool) -> None:
        if self._startup is None:
            return
        try:
            self._startup.set_enabled(enabled)
        except OSError:
            self._message = "startup_error"
            self._diagnostics.event("startup_write_failed")
        else:
            self._message = "startup_saved"
            self._diagnostics.event("startup_enabled" if enabled else "startup_disabled")
        self._read_startup()
        self.changed.emit()

    @Slot()
    def openDiagnostics(self) -> None:
        if self._diagnostics.available and not QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self._diagnostics.folder))
        ):
            self._message = "diagnostics_error"
            self.changed.emit()
