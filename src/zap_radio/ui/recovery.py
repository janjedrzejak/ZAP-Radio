"""Polish recovery controls for the desktop shell."""

from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import Property, QDate, QObject, QStandardPaths, Qt, QThreadPool, Signal, Slot
from PySide6.QtWidgets import QFileDialog, QMessageBox

from zap_radio.database.recovery import ConfigurationRecovery, RecoveryError, RecoveryProblem

_PROBLEM_MESSAGES = {
    RecoveryProblem.INVALID_COPY: "Plik jest uszkodzony lub zawiera niepełną konfigurację.",
    RecoveryProblem.UNSUPPORTED_VERSION: "Wersja danych nie jest obsługiwana przez tę aplikację.",
    RecoveryProblem.FILE_UNAVAILABLE: "Nie można odczytać lub zapisać pliku w wybranym miejscu.",
    RecoveryProblem.BUSY: (
        "Pliki danych są zajęte. Zamknij programy, które je otwierają, i spróbuj ponownie."
    ),
}
_BACKUP_FOLDER_UNAVAILABLE = "Nie można zapisać kopii w wybranym folderze. Wybierz inny folder."


class RecoveryControls(QObject):
    stateChanged = Signal()
    restoreRequested = Signal()
    _backupFinished = Signal(str, bool)

    def __init__(self, recovery: ConfigurationRecovery) -> None:
        super().__init__()
        self._recovery = recovery
        self._chooser: QFileDialog | None = None
        self._workers = QThreadPool(self)
        self._backupFinished.connect(self._show_backup_result)
        self._busy = False
        self._message = ""
        self._failed = False
        self._selected_copy: Path | None = None
        self.restore_source: Path | None = None

    @Property(bool, notify=stateChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(str, notify=stateChanged)
    def message(self) -> str:
        return self._message

    @Property(bool, notify=stateChanged)
    def failed(self) -> bool:
        return self._failed

    @Property(str, notify=stateChanged)
    def selectedCopy(self) -> str:
        return str(self._selected_copy) if self._selected_copy is not None else ""

    @Slot()
    def chooseBackupFolder(self) -> None:
        self._open_chooser("Wybierz folder na kopię", QFileDialog.FileMode.Directory, self._backup)

    @Slot()
    def chooseRestoreFile(self) -> None:
        self._open_chooser(
            "Wybierz kopię konfiguracji", QFileDialog.FileMode.ExistingFile, self._select_restore
        )

    def _open_chooser(
        self, title: str, mode: QFileDialog.FileMode, selected: Callable[[Path], None]
    ) -> None:
        if self._busy or self._chooser is not None:
            return
        chooser = QFileDialog()
        chooser.setOption(QFileDialog.Option.DontUseNativeDialog)
        chooser.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        chooser.setWindowTitle(title)
        chooser.setFileMode(mode)
        chooser.setLabelText(QFileDialog.DialogLabel.Accept, "Wybierz")
        chooser.setLabelText(QFileDialog.DialogLabel.Reject, "Anuluj")
        for location in (
            QStandardPaths.StandardLocation.DocumentsLocation,
            QStandardPaths.StandardLocation.HomeLocation,
        ):
            directory = QStandardPaths.writableLocation(location)
            if directory and Path(directory).is_dir():
                chooser.setDirectory(directory)
                break
        if mode == QFileDialog.FileMode.ExistingFile:
            chooser.setNameFilter("Kopie konfiguracji (*.sqlite3)")
        chooser.fileSelected.connect(lambda path: selected(Path(path)))
        chooser.finished.connect(self._release_chooser)
        self._chooser = chooser
        chooser.show()  # A non-modal picker keeps the shell's STOP button accessible.

    @Slot()
    def _release_chooser(self) -> None:
        if self._chooser is not None:
            self._chooser.deleteLater()
            self._chooser = None

    def _backup(self, directory: Path) -> None:
        stamp = QDate.currentDate().toString("yyyy-MM-dd")
        destination = directory / f"ZAP-Radio-{stamp}-{uuid4().hex[:12]}.sqlite3"
        self._busy, self._message, self._failed = True, "Zapisywanie kopii konfiguracji…", False
        self.stateChanged.emit()

        def copy() -> None:
            try:
                self._recovery.backup(destination)
            except RecoveryError as error:
                message = (
                    _BACKUP_FOLDER_UNAVAILABLE
                    if error.problem is RecoveryProblem.FILE_UNAVAILABLE
                    else _PROBLEM_MESSAGES[error.problem]
                )
                self._backupFinished.emit(message, True)
            else:
                self._backupFinished.emit(f"Zapisano kopię konfiguracji\n{destination}", False)

        self._workers.start(copy)

    @Slot(str, bool)
    def _show_backup_result(self, message: str, failed: bool) -> None:
        self._busy, self._message, self._failed = False, message, failed
        self.stateChanged.emit()

    def _select_restore(self, path: Path) -> None:
        self._selected_copy = path
        self.stateChanged.emit()

    @Slot()
    def cancelRestore(self) -> None:
        self._selected_copy = None
        self.stateChanged.emit()

    @Slot()
    def confirmRestore(self) -> None:
        if self._selected_copy is not None and not self._busy and self.restore_source is None:
            self.restore_source = self._selected_copy
            self.restoreRequested.emit()

    def finish_backup(self) -> None:
        if self._chooser is not None:
            self._chooser.close()
        self._workers.waitForDone()

    def finish_restore(self, *, output_stopped: bool) -> int:
        if self.restore_source is None:
            return 0
        if not output_stopped:
            QMessageBox.warning(
                None, "ZAP Radio", "Nie potwierdzono zatrzymania dźwięku. Dane pozostały bez zmian."
            )
            return 1
        try:
            rescue = self._recovery.restore_offline(self.restore_source)
        except RecoveryError as error:
            reason = _PROBLEM_MESSAGES[error.problem]
            QMessageBox.warning(None, "ZAP Radio", f"Nie przywrócono konfiguracji. {reason}")
            return 1
        message = (
            "Przywrócono konfigurację. Uruchom ZAP Radio ponownie i sprawdź ustawienia. "
            "Automatyzacja pozostanie wyłączona."
        )
        if rescue is not None:
            message += f"\n\nPoprzednie dane zapisano tutaj\n{rescue}"
        QMessageBox.information(None, "ZAP Radio", message)
        return 0
