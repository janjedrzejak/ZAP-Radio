"""Expose the audio output selector and routing status to QML."""

from PySide6.QtCore import Property, QObject, Signal, Slot

from zap_radio.audio.qt_backend import QtAudioBackend
from zap_radio.audio.qt_thread import QtAudioThread
from zap_radio.audio.routing import OutputConfiguration, OutputRouter, OutputState


class AudioOutputControls(QObject):
    stateChanged = Signal()

    def __init__(
        self, backend: QtAudioBackend | QtAudioThread, configuration: OutputConfiguration
    ) -> None:
        super().__init__()
        self._backend = backend
        self._router = OutputRouter(backend, configuration)
        backend.outputsChanged.connect(self.refresh)
        backend.bindingLost.connect(self._binding_lost)

    @Property("QVariantList", notify=stateChanged)
    def devices(self) -> list[dict[str, str]]:
        return [
            {"identifier": device.identifier.hex(), "description": device.description}
            for device in self._router.devices
        ]

    @Property(int, notify=stateChanged)
    def selectedIndex(self) -> int:
        return next(
            (
                index
                for index, device in enumerate(self._router.devices)
                if device.identifier == self._router.selected_id
            ),
            -1,
        )

    @Property(str, notify=stateChanged)
    def state(self) -> str:
        return self._router.state.value

    def ready_identifier(self) -> bytes | None:
        return self._router.selected_id if self._router.state is OutputState.READY else None

    @Slot()
    def refresh(self) -> None:
        self._router.refresh()
        self.stateChanged.emit()

    @Slot(str)
    def selectDevice(self, identifier: str) -> None:
        try:
            device_id = bytes.fromhex(identifier)
        except ValueError:
            return
        self._router.select(device_id)
        self.stateChanged.emit()

    @Slot()
    def _binding_lost(self) -> None:
        self._router.binding_lost()
        self.stateChanged.emit()

    def close(self) -> None:
        self._backend.outputsChanged.disconnect(self.refresh)
        self._backend.bindingLost.disconnect(self._binding_lost)
        self._router.close()
