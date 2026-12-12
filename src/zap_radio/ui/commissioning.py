"""Coordinate deliberate opt-in and fail closed as prerequisites change."""

from dataclasses import replace

from PySide6.QtCore import Property, QObject, Signal, Slot

from zap_radio.core.commissioning import (
    CommissioningState,
    check_commissioning,
    output_check_key,
    scheduled_playlists,
)
from zap_radio.core.safety import SafetyService, SafetySnapshot
from zap_radio.library.service import LibraryService
from zap_radio.scheduler.evaluator import Clock, ScheduleEvaluator
from zap_radio.scheduler.runtime import RuntimeCoordinator
from zap_radio.ui.audio_output import AudioOutputControls
from zap_radio.ui.operator_audio import OperatorAudioControls
from zap_radio.ui.schedule import ScheduleControls


class CommissioningControls(QObject):
    changed = Signal()

    def __init__(
        self,
        safety: SafetyService,
        runtime: RuntimeCoordinator,
        clock: Clock,
        evaluator: ScheduleEvaluator,
        schedule: ScheduleControls,
        output: AudioOutputControls,
        operator_audio: OperatorAudioControls,
        library: LibraryService,
    ) -> None:
        super().__init__()
        self._safety = safety
        self._runtime = runtime
        self._clock = clock
        self._evaluator = evaluator
        self._schedule = schedule
        self._output = output
        self._operator_audio = operator_audio
        self._library = library
        self._previously_enabled = safety.snapshot.automation_allowed
        self._state = CommissioningState(False, False, False, False, False)
        self._view: dict = {}

    @Property(bool, constant=True)
    def previouslyEnabled(self) -> bool:
        return self._previously_enabled

    @Property("QVariantMap", notify=changed)
    def checks(self) -> dict:
        return self._view

    def runtime_safety(self) -> SafetySnapshot:
        snapshot = self._safety.snapshot
        if self._state.key is None or self._state.key != snapshot.commissioning_key:
            return replace(snapshot, automation_configured=False)
        return snapshot

    def _inspect(self, *, validate_files: bool = False) -> CommissioningState:
        library = self._library.snapshot
        timetable = self._schedule.current
        ready = (
            self._library.validate_playlists(scheduled_playlists(timetable))
            if validate_files
            else self._library.ready_playlists
        )
        healthy = (
            library.loaded
            and not library.error
            and not library.busy
            and not library.progress.active
            and self._library.tools_available
        )
        try:
            now = self._clock.now()
        except (OSError, OverflowError, TypeError, ValueError):
            now = None
        return check_commissioning(
            safety=self._safety.snapshot,
            output=self._output.ready_identifier(),
            percent=self._operator_audio.calibratedPercent,
            timetable=timetable,
            ready_playlists=ready,
            normalization_key=library.settings.key("") if healthy else None,
            evaluator=self._evaluator,
            now=now,
        )

    def refresh(self) -> None:
        safety = self._safety.snapshot
        if safety.automation_allowed:
            self._schedule.read()
        self._state = self._inspect()
        library = self._library.snapshot
        if (
            safety.automation_allowed
            and not self.runtime_safety().automation_allowed
            and (library.loaded or library.error or not self._state.output)
        ):
            self._runtime.pause_automation()
            self._safety.configure_automation(None)
        self._publish()

    def _publish(self) -> None:
        state = self._state
        snapshot = self._safety.snapshot
        view = {
            "output": state.output,
            "normalization": state.normalization,
            "timetable": state.timetable,
            "calibration": state.calibration,
            "stopCheck": state.stop_check,
            "ready": state.key is not None and self._runtime.can_acknowledge_lockout(),
            "enabled": self.runtime_safety().automation_allowed,
            "locked": snapshot.inhibited,
            "manual": self._operator_audio.manual_check_at_gain(),
        }
        if view != self._view:
            self._view = view
            self.changed.emit()

    def stop_test_candidate(self) -> str | None:
        identifier = self._output.ready_identifier()
        if identifier is not None and self._operator_audio.manual_check_at_gain():
            return output_check_key(identifier, self._operator_audio.calibratedPercent)
        return None

    def confirm_stop_test(self, tested: str | None) -> None:
        identifier = self._output.ready_identifier()
        if (
            tested is not None
            and identifier is not None
            and tested == output_check_key(identifier, self._operator_audio.calibratedPercent)
            and self._runtime.can_acknowledge_lockout()
        ):
            self._safety.confirm_stop_check(tested)
        self.refresh()

    @Slot(bool)
    def enable(self, confirmed: bool) -> None:
        if not confirmed or not self._runtime.can_acknowledge_lockout():
            return
        self._schedule.read()
        state = self._inspect(validate_files=True)
        if state.key is not None:
            self._safety.configure_automation(state.key)
        self.refresh()

    @Slot()
    def pause(self) -> None:
        self._runtime.pause_automation()
        self._safety.configure_automation(None)
        self.refresh()
