"""Safety decisions for the lifetime of a single application instance."""

from dataclasses import dataclass, replace
from typing import Protocol
from uuid import uuid4


class SafetyStorageError(RuntimeError):
    """The durable safety state could not be read or changed."""


@dataclass(frozen=True, slots=True)
class SafetySnapshot:
    emergency_stop: bool = False
    automation_configured: bool = False
    recovery_required: bool = False
    storage_available: bool = True
    session_active: bool = False
    stop_pending: bool = False
    commissioning_key: str | None = None
    stop_check_key: str | None = None

    @property
    def inhibited(self) -> bool:
        return (
            not self.storage_available
            or not self.session_active
            or self.emergency_stop
            or self.recovery_required
            or self.stop_pending
        )

    @property
    def automation_allowed(self) -> bool:
        return self.automation_configured and not self.inhibited


class SafetyRepository(Protocol):
    def start_safety_session(self, session_id: str) -> SafetySnapshot: ...
    def engage_emergency_stop(self, session_id: str) -> SafetySnapshot: ...
    def acknowledge_safety_lockout(self, session_id: str) -> SafetySnapshot: ...
    def finish_safety_session(self, session_id: str) -> SafetySnapshot: ...
    def save_stop_check(self, session_id: str, key: str) -> SafetySnapshot: ...
    def configure_automation(self, session_id: str, key: str | None) -> SafetySnapshot: ...


class SafetyService:
    def __init__(self, repository: SafetyRepository) -> None:
        self._repository = repository
        self._session_id = uuid4().hex
        try:
            self._snapshot = repository.start_safety_session(self._session_id)
        except SafetyStorageError:
            self._snapshot = SafetySnapshot(storage_available=False)

    @property
    def snapshot(self) -> SafetySnapshot:
        return self._snapshot

    def request_stop(self) -> None:
        if (
            not self._snapshot.session_active
            or not self._snapshot.storage_available
            or self._snapshot.emergency_stop
            or self._snapshot.stop_pending
        ):
            return
        self._snapshot = replace(self._snapshot, automation_configured=False, stop_pending=True)
        try:
            self._snapshot = self._repository.engage_emergency_stop(self._session_id)
        except SafetyStorageError:
            self._snapshot = SafetySnapshot(storage_available=False)

    def inhibit_after_storage_failure(self) -> None:
        self._snapshot = replace(
            self._snapshot, storage_available=False, automation_configured=False
        )

    def acknowledge_lockout(self) -> None:
        """Clear a confirmed lockout after an explicit operator acknowledgement."""
        if not self._snapshot.session_active or not self._snapshot.storage_available:
            return
        if self._snapshot.stop_pending:
            return
        if not (self._snapshot.emergency_stop or self._snapshot.recovery_required):
            return
        try:
            self._snapshot = self._repository.acknowledge_safety_lockout(self._session_id)
        except SafetyStorageError:
            self._snapshot = SafetySnapshot(storage_available=False)

    def confirm_stop_check(self, key: str) -> None:
        if self._snapshot.session_active and self._snapshot.emergency_stop:
            try:
                self._snapshot = self._repository.save_stop_check(self._session_id, key)
            except SafetyStorageError:
                self._snapshot = SafetySnapshot(storage_available=False)

    def configure_automation(self, key: str | None) -> bool:
        if self._snapshot.inhibited:
            return False
        if key is None:
            self._snapshot = replace(self._snapshot, automation_configured=False)
        try:
            self._snapshot = self._repository.configure_automation(self._session_id, key)
        except SafetyStorageError:
            self._snapshot = SafetySnapshot(storage_available=False)
            return False
        return True

    def finish(self) -> None:
        """Record normal termination once all application audio has stopped."""
        if (
            not self._snapshot.session_active
            or not self._snapshot.storage_available
            or self._snapshot.stop_pending
        ):
            return  # Keep the durable session marker after an uncertain write.
        self._snapshot = replace(self._snapshot, session_active=False)
        try:
            self._snapshot = self._repository.finish_safety_session(self._session_id)
        except SafetyStorageError:
            self._snapshot = SafetySnapshot(storage_available=False)
