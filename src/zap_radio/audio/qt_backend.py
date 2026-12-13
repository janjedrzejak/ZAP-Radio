"""Enumerate Qt audio outputs and bind a muted player to a concrete device."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtMultimedia import QAudioDevice, QAudioOutput, QMediaDevices, QMediaPlayer

from zap_radio.audio.routing import OutputDevice, OutputRouteError
from zap_radio.scheduler.runtime import PlaybackBackendError


class QtAudioBackend(QObject):
    outputsChanged = Signal()
    bindingLost = Signal()
    playbackStarted = Signal(int)
    playbackEnded = Signal(int, bool)

    def __init__(
        self,
        enumerate_outputs: Callable[[], list[QAudioDevice]] = QMediaDevices.audioOutputs,
    ) -> None:
        super().__init__()
        self._media_devices = QMediaDevices(self)
        self._media_devices.audioOutputsChanged.connect(self._outputs_changed)
        self._enumerate_outputs = enumerate_outputs
        self._player = QMediaPlayer(self)
        self._output: QAudioOutput | None = None
        self._identifier: bytes | None = None
        self._media_generation: int | None = None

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

    @Slot()
    def _outputs_changed(self) -> None:
        if self._identifier is not None:
            try:
                available = self._identifier in self._devices()
            except OutputRouteError:
                available = False
            if not available:
                self._lose_binding()
        self.outputsChanged.emit()

    def is_available(self) -> bool:
        return self._player.isAvailable()

    def playback_status(self) -> tuple[int, int, int, str] | None:
        generation = self._media_generation
        if generation is None:
            return None
        states = QMediaPlayer.PlaybackState
        state = self._player.playbackState()
        mode = {states.PlayingState: "playing", states.PausedState: "paused"}.get(state, "loading")
        media = self._player.mediaStatus()
        if mode == "playing" and media in (
            QMediaPlayer.MediaStatus.StalledMedia,
            QMediaPlayer.MediaStatus.BufferingMedia,
        ):
            mode = "stalled"
        return generation, self._player.position(), self._player.duration(), mode

    def effective_gain(self) -> float:
        output = self._output
        return output.volume() if output is not None and not output.isMuted() else 0.0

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
            self._lose_binding()

    def _lose_binding(self) -> None:
        self.silence_and_detach()
        self.bindingLost.emit()

    def _bound_output(self) -> QAudioOutput:
        output = self._output
        if output is None or bytes(output.device().id()) != self._identifier:
            raise PlaybackBackendError("No selected audio output is bound")
        return output

    def require_output(self, identifier: bytes) -> None:
        if self._identifier != identifier:
            raise PlaybackBackendError("The authorized audio output is no longer bound")
        self._bound_output()
        if identifier not in self._devices():
            raise PlaybackBackendError("The authorized audio output disappeared")

    def start_muted(self, generation: int, source: Path) -> None:
        self.start_at_muted(generation, source, 0)

    def start_at_muted(self, generation: int, source: Path, position_ms: int) -> None:
        output = self._bound_output()
        if self._identifier not in self._devices():
            raise PlaybackBackendError("The selected audio output disappeared")
        self.stop_muted()
        previous = self._player
        previous.setAudioOutput(None)
        previous.deleteLater()
        player = self._player = QMediaPlayer(self)
        if not player.isAvailable():
            raise PlaybackBackendError("Qt Multimedia is unavailable")
        self._media_generation = generation
        player.setAudioOutput(output)
        player.playbackStateChanged.connect(lambda state: self._playback_state(generation, state))
        player.mediaStatusChanged.connect(lambda status: self._media_status(generation, status))
        player.errorOccurred.connect(
            lambda _error, _message: self._report_end(generation, failed=True)
        )
        if position_ms:

            def seek_loaded(status: QMediaPlayer.MediaStatus) -> None:
                if (
                    generation != self._media_generation
                    or status is not QMediaPlayer.MediaStatus.LoadedMedia
                ):
                    return
                player.mediaStatusChanged.disconnect(seek_loaded)
                if not player.isSeekable() or not 0 <= position_ms < player.duration():
                    self._report_end(generation, failed=True)
                    return
                player.setPosition(position_ms)
                if player.position() != position_ms:
                    self._report_end(generation, failed=True)
                    return
                player.play()

            player.mediaStatusChanged.connect(seek_loaded)
        player.setSource(QUrl.fromLocalFile(str(source)))
        if not position_ms and self._media_generation == generation:
            player.play()

    def _playback_state(self, generation: int, state: QMediaPlayer.PlaybackState) -> None:
        if (
            generation == self._media_generation
            and state is QMediaPlayer.PlaybackState.PlayingState
        ):
            self.playbackStarted.emit(generation)

    def _media_status(self, generation: int, status: QMediaPlayer.MediaStatus) -> None:
        if status is QMediaPlayer.MediaStatus.EndOfMedia:
            self._report_end(generation, failed=False)
        elif status is QMediaPlayer.MediaStatus.InvalidMedia:
            self._report_end(generation, failed=True)

    def _report_end(self, generation: int, *, failed: bool) -> None:
        if generation == self._media_generation:
            self.playbackEnded.emit(generation, failed)

    def set_gain(self, gain: float) -> None:
        output = self._bound_output()
        if gain == 0:
            output.setMuted(True)
            output.setVolume(0.0)
        else:
            output.setVolume(gain)
            output.setMuted(False)

    def stop_muted(self) -> None:
        self._media_generation = None
        if self._output is not None:
            self._output.setMuted(True)
            self._output.setVolume(0.0)
        self._player.stop()
        self._player.setSource(QUrl())

    def silence_and_detach(self) -> None:
        output, self._output = self._output, None
        self._identifier = None
        self._media_generation = None
        if output is not None:
            output.setMuted(True)
            self._player.stop()
            self._player.setAudioOutput(None)
            self._player.setSource(QUrl())
            output.deleteLater()
