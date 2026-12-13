"""Interpret a single MIDI button independently of the input driver and GUI."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from zap_radio.database.broadcast import MidiBinding


@dataclass(frozen=True, slots=True)
class MidiDevice:
    identifier: str
    name: str


@dataclass(frozen=True, slots=True)
class MidiPacket:
    value: int
    received_at: float


@dataclass(frozen=True, slots=True)
class MidiPoll:
    devices: tuple[MidiDevice, ...] = ()
    session: int | None = None
    messages: tuple[MidiPacket, ...] = ()
    error: bool = False


class MidiInput(Protocol):
    def poll(self, device_id: str | None) -> MidiPoll: ...
    def close(self) -> None: ...


def button_event(message: int) -> tuple[MidiBinding, bool] | None:
    family, channel = message & 0xF0, message & 0x0F
    control, value = (message >> 8) & 0xFF, (message >> 16) & 0xFF
    if control > 127 or value > 127:
        return None
    if family in (0x80, 0x90):
        return MidiBinding(0x90, channel, control), family == 0x90 and value > 0
    if family == 0xB0 and value in (0, 127):
        return MidiBinding(family, channel, control), value == 127
    return None


class MidiTrigger:
    def __init__(self, save: Callable[[MidiBinding], bool], trigger: Callable[[], None]) -> None:
        self._save = save
        self._trigger = trigger
        self.session: int | None = None
        self.binding: MidiBinding | None = None
        self.learning = False
        self.armed = False

    def reset(self, binding: MidiBinding | None = None) -> None:
        self.session = None
        self.binding = binding
        self.learning = False
        self.armed = False

    def receive(self, poll: MidiPoll, *, suppress_through: float = float("-inf")) -> None:
        if poll.session != self.session:
            self.session = poll.session
            self.armed = False
            self.learning = False
            return
        if self.session is None or poll.error:
            self.armed = False
            self.learning = False
            return
        # A buffered burst can contain several press/release pairs. At most one
        # pair in that burst can request emission, even if the request is rejected.
        used = False
        for packet in poll.messages:
            event = button_event(packet.value)
            if event is None:
                continue
            binding, pressed = event
            if self.learning and pressed:
                self.armed = False
                self.learning = False
                if self._save(binding):
                    self.binding = binding
                used = True
            elif not self.learning and binding == self.binding:
                if not pressed:
                    self.armed = True
                elif self.armed:
                    self.armed = False
                    if not used and packet.received_at > suppress_through:
                        self._trigger()
                        used = True
