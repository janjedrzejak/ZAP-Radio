"""Enumerate Qt audio outputs and bind a muted player to a concrete device."""

from collections.abc import Callable

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtMultimedia import QAudioDevice, QAudioOutput, QMediaDevices, QMediaPlayer

from zap_radio.audio.routing import OutputDevice, OutputRouteError


class QtAudioBackend(QObject):
    outputsChanged = Signal()
    bindingLost = Signal()

    def __init__(
        self,
        enumerate_outputs: Callable[[], list[QAudioDevice]] = QMediaDevices.audioOutputs,
    ) -> None:
        super().__init__()
        self._media_devices = QMediaDevices(self)
        self._media_devices.audioOutputsChanged.connect(self.outputsChanged)
        self._enumerate_outputs = enumerate_outputs
        self._player = QMediaPlayer(self)
        self._output: QAudioOutput | None = None
        self._identifier: bytes | None = None

    def _devices(self) -> dict[bytes, QAudioDevice]:
        devices = {}
        for device in self._enumerate_outputs():
            identifier = bytes(device.id())
            if not device.isNull() and identifier:
                if identifier in devices:
                    raise OutputRouteError("The audio backend returned duplicate output IDs")
                devices[identifier] = device
        return devices

    def outputs(self) -> tuple[OutputDevice, ...]:
        return tuple(
            sorted(
                (
                    OutputDevice(identifier, device.description())
                    for identifier, device in self._devices().items()
                ),
                key=lambda device: (device.description.casefold(), device.identifier),
            )
        )

    def is_available(self) -> bool:
        return self._player.isAvailable()

    def bind_muted(self, identifier: bytes) -> None:
        self.silence_and_detach()
        device = self._devices().get(identifier)
        if device is None:
            raise OutputRouteError("The selected audio output is no longer available")

        if not self.is_available():
            raise OutputRouteError("Qt Multimedia could not initialize its playback backend")

        output = QAudioOutput(device, self)
        output.setMuted(True)
        output.setVolume(0.0)
        if output.device().isNull() or bytes(output.device().id()) != identifier:
            output.deleteLater()
            raise OutputRouteError("Qt Multimedia rejected the selected audio output")

        self._player.setAudioOutput(output)
        self._output, self._identifier = output, identifier
        output.deviceChanged.connect(self._check_binding)

    @Slot()
    def _check_binding(self) -> None:
        if self._output is not None and bytes(self._output.device().id()) != self._identifier:
            self.silence_and_detach()
            self.bindingLost.emit()

    def silence_and_detach(self) -> None:
        output, self._output = self._output, None
        self._identifier = None
        if output is not None:
            output.setMuted(True)
            self._player.stop()
            self._player.setAudioOutput(None)
            self._player.setSource(QUrl())
            output.deleteLater()
