"""Keep a single output bound to the operator's explicit selection."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class OutputState(StrEnum):
    UNSELECTED = "unselected"
    READY = "ready"
    MISSING = "missing"
    ROUTE_ERROR = "route_error"
    STORAGE_ERROR = "storage_error"


class OutputRouteError(RuntimeError):
    """The selected device cannot be bound safely."""


class OutputStorageError(RuntimeError):
    """The operator's selection could not be read or saved."""


@dataclass(frozen=True, slots=True)
class OutputDevice:
    identifier: bytes
    description: str


class OutputConfiguration(Protocol):
    def read(self) -> bytes | None: ...
    def save(self, identifier: bytes) -> None: ...


class OutputBackend(Protocol):
    def outputs(self) -> tuple[OutputDevice, ...]: ...
    def bind_muted(self, identifier: bytes) -> None: ...
    def silence_and_detach(self) -> None: ...


class OutputRouter:
    def __init__(self, backend: OutputBackend, configuration: OutputConfiguration) -> None:
        self._backend = backend
        self._configuration = configuration
        self._bound: bytes | None = None
        self.selected_id: bytes | None = None
        self.state = OutputState.UNSELECTED
        try:
            self.selected_id = configuration.read()
        except OutputStorageError:
            self.state = OutputState.STORAGE_ERROR
        self.refresh()

    def refresh(self) -> None:
        try:
            self.devices = self._backend.outputs()
        except OutputRouteError:
            self.devices = ()
            self._detach()
            if self.state is not OutputState.STORAGE_ERROR:
                self.state = OutputState.ROUTE_ERROR
            return

        if self.state is OutputState.STORAGE_ERROR:
            return
        identifier = self.selected_id
        if identifier is None or all(device.identifier != identifier for device in self.devices):
            self._detach()
            self.state = OutputState.UNSELECTED if identifier is None else OutputState.MISSING
        elif self._bound != identifier:
            self._detach()
            try:
                self._backend.bind_muted(identifier)
            except OutputRouteError:
                self.state = OutputState.ROUTE_ERROR
            else:
                self._bound = identifier
                self.state = OutputState.READY

    def select(self, identifier: bytes) -> None:
        self.refresh()
        if not identifier or all(device.identifier != identifier for device in self.devices):
            return
        if self._bound == identifier:
            return

        self._detach()
        try:
            self._configuration.save(identifier)
        except OutputStorageError:
            self.state = OutputState.STORAGE_ERROR
            return
        self.selected_id = identifier
        self.state = OutputState.UNSELECTED
        self.refresh()

    def binding_lost(self) -> None:
        # The platform has already muted and detached the invalid output.
        self._bound = None
        if self.state is not OutputState.STORAGE_ERROR:
            self.state = OutputState.ROUTE_ERROR

    def close(self) -> None:
        self._detach()

    def _detach(self) -> None:
        if self._bound is not None:
            self._backend.silence_and_detach()
            self._bound = None
