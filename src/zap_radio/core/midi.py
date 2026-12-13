"""Interpret MIDI button presses independently of the input driver and GUI."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

from zap_radio.database.broadcast import MidiBinding, MidiMapping


@dataclass(frozen=True, slots=True)
class MidiDevice:
    identifier: str
    name: str


@dataclass(frozen=True, slots=True)
class MidiPacket:
    value: int
    received_at: float


@dataclass(frozen=True, slots=True)
class MidiPort:
    device: str
    session: int
    messages: tuple[MidiPacket, ...] = ()


@dataclass(frozen=True, slots=True)
class MidiPoll:
    devices: tuple[MidiDevice, ...] = ()
    ports: tuple[MidiPort, ...] = ()
    error: bool = False


class MidiInput(Protocol):
    def poll(self, device_ids: frozenset[str]) -> MidiPoll: ...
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
    def __init__(
        self, save: Callable[[MidiBinding], None], trigger: Callable[[MidiMapping], None]
    ) -> None:
        self._save = save
        self._trigger = trigger
        self.sessions: dict[str, int] = {}
        self.learning: str | None = None
        self._after = float("-inf")
        self._mappings: dict[tuple[str, MidiBinding], MidiMapping] = {}
        self._armed: set[tuple[str, MidiBinding]] = set()

    def configure(self, mappings: Iterable[MidiMapping], *, after: float) -> None:
        self._mappings = {(item.device, item.binding): item for item in mappings}
        self._armed.clear()
        self._after = after

    def learn(self, device: str | None, *, after: float) -> None:
        self.learning = device
        self._armed.clear()
        self._after = after

    def receive(self, poll: MidiPoll, *, suppress_through: float = float("-inf")) -> None:
        ports = poll.ports if not poll.error else ()
        sessions = {port.device: port.session for port in ports}
        stable = {
            device for device, session in sessions.items() if self.sessions.get(device) == session
        }
        self.sessions = sessions
        self._armed = {key for key in self._armed if key[0] in stable}
        if self.learning is not None and self.learning not in stable:
            self.learning = None
            return
        packets = sorted(
            (
                (port.device, packet)
                for port in ports
                if port.device in stable
                for packet in port.messages
            ),
            key=lambda item: item[1].received_at,
        )
        used = False
        for device, packet in packets:
            if packet.received_at <= self._after:
                continue
            event = button_event(packet.value)
            if event is None:
                continue
            binding, pressed = event
            if self.learning is not None:
                if device == self.learning and pressed:
                    self.learning = None
                    self._save(binding)
                    return
                continue
            key = device, binding
            if key not in self._mappings:
                continue
            if not pressed:
                self._armed.add(key)
            elif key in self._armed:
                self._armed.remove(key)
                if not used and packet.received_at > suppress_through:
                    self._trigger(self._mappings[key])
                    used = True
