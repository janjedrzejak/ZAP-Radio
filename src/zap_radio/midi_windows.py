"""Read Windows MIDI input via WinMM without external runtime dependencies."""

import ctypes
import sys
from collections import Counter
from dataclasses import dataclass
from queue import Empty, Full, Queue
from time import perf_counter

from zap_radio.core.midi import MidiDevice, MidiPacket, MidiPoll, MidiPort

MIM_CLOSE = 0x3C2
MIM_DATA = 0x3C3
MIM_ERROR = 0x3C5
MIM_MOREDATA = 0x3CC
CALLBACK_FUNCTION = 0x30000
MIDI_IO_STATUS = 0x20
MAX_EVENT_AGE = 0.5


class _MidiCaps(ctypes.Structure):
    _fields_ = [
        ("manufacturer", ctypes.c_uint16),
        ("product", ctypes.c_uint16),
        ("version", ctypes.c_uint32),
        ("name", ctypes.c_wchar * 32),
        ("support", ctypes.c_uint32),
    ]


@dataclass(slots=True)
class _Connection:
    endpoint: tuple[MidiDevice, int]
    handle: ctypes.c_void_p
    callback: object
    messages: Queue[MidiPacket]
    session: int
    fault: bool = False


class WindowsMidiInput:
    def __init__(self) -> None:
        self._dll = None
        self._connections: dict[str, _Connection] = {}
        self._retired: list[_Connection] = []
        self._session = 0
        self._retry_after: dict[str, float] = {}
        if sys.platform == "win32":
            try:
                dll = ctypes.WinDLL("winmm.dll", winmode=0x800)
            except OSError:
                return
            dll.midiInGetNumDevs.argtypes = []
            dll.midiInGetNumDevs.restype = ctypes.c_uint
            dll.midiInGetDevCapsW.argtypes = [
                ctypes.c_size_t,
                ctypes.POINTER(_MidiCaps),
                ctypes.c_uint,
            ]
            dll.midiInOpen.argtypes = [
                ctypes.POINTER(ctypes.c_void_p),
                ctypes.c_uint,
                ctypes.c_size_t,
                ctypes.c_size_t,
                ctypes.c_uint32,
            ]
            for operation in (dll.midiInStart, dll.midiInStop, dll.midiInClose):
                operation.argtypes = [ctypes.c_void_p]
            self._dll = dll

    def _endpoints(self) -> tuple[tuple[MidiDevice, int], ...]:
        endpoints = []
        for index in range(self._dll.midiInGetNumDevs()):
            caps = _MidiCaps()
            if self._dll.midiInGetDevCapsW(index, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                identifier = f"{caps.manufacturer}:{caps.product}:{caps.name}"
                endpoints.append((MidiDevice(identifier, caps.name), index))
        counts = Counter(device.identifier for device, _index in endpoints)
        return tuple(
            (device, index) for device, index in endpoints if counts[device.identifier] == 1
        )

    def _open(self, endpoint: tuple[MidiDevice, int]) -> _Connection:
        callback_type = ctypes.WINFUNCTYPE(
            None,
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.c_size_t,
            ctypes.c_size_t,
            ctypes.c_size_t,
        )
        self._session += 1
        connection = _Connection(
            endpoint, ctypes.c_void_p(), None, Queue(maxsize=64), self._session
        )

        @callback_type
        def receive(_handle, notification, _instance, datum, _timestamp):
            if notification == MIM_DATA:
                try:
                    connection.messages.put_nowait(MidiPacket(datum, perf_counter()))
                except Full:
                    connection.fault = True
            elif notification in (MIM_CLOSE, MIM_ERROR, MIM_MOREDATA):
                connection.fault = True

        connection.callback = receive
        pointer = ctypes.cast(receive, ctypes.c_void_p).value
        if self._dll.midiInOpen(
            ctypes.byref(connection.handle),
            endpoint[1],
            pointer,
            0,
            CALLBACK_FUNCTION | MIDI_IO_STATUS,
        ):
            raise OSError("Could not open the selected MIDI input")
        if self._dll.midiInStart(connection.handle):
            self._close_connection(connection)
            raise OSError("Could not start the selected MIDI input")
        return connection

    def poll(self, device_ids: frozenset[str]) -> MidiPoll:
        if self._dll is None:
            return MidiPoll(error=True)
        self._retired = [item for item in self._retired if self._dll.midiInClose(item.handle)]
        endpoints = self._endpoints()
        devices = tuple(device for device, _index in endpoints)
        wanted = {
            item[0].identifier: item for item in endpoints if item[0].identifier in device_ids
        }
        for key, connection in tuple(self._connections.items()):
            if connection.endpoint != wanted.get(key) or connection.fault:
                self._close_connection(self._connections.pop(key))
                self._retry_after[key] = perf_counter() + 0.5
        self._retry_after = {
            key: until for key, until in self._retry_after.items() if key in device_ids
        }
        retired = {item.endpoint[0].identifier for item in self._retired}
        ports = []
        for key, endpoint in wanted.items():
            connection = self._connections.get(key)
            if connection is None:
                if key in retired or perf_counter() < self._retry_after.get(key, 0):
                    continue
                try:
                    connection = self._connections[key] = self._open(endpoint)
                except OSError:
                    self._retry_after[key] = perf_counter() + 1
                    continue
            messages = self._drain(connection)
            if not connection.fault:
                ports.append(MidiPort(key, connection.session, messages))
        return MidiPoll(devices, tuple(ports))

    def _drain(self, connection: _Connection) -> tuple[MidiPacket, ...]:
        messages = []
        try:
            while len(messages) < 64:
                message = connection.messages.get_nowait()
                if perf_counter() - message.received_at > MAX_EVENT_AGE:
                    connection.fault = True
                    break
                messages.append(message)
        except Empty:
            pass
        return tuple(messages)

    def close(self) -> None:
        for connection in self._connections.values():
            self._close_connection(connection)
        self._connections.clear()

    def _close_connection(self, connection: _Connection) -> None:
        self._dll.midiInStop(connection.handle)
        if self._dll.midiInClose(connection.handle):
            # The driver still owns the callback. Keep it alive until close succeeds.
            self._retired.append(connection)
