"""Local assignment of a prepared announcement and one MIDI control."""

from dataclasses import dataclass

from zap_radio.database.store import Database, SchemaError


@dataclass(frozen=True, slots=True)
class MidiBinding:
    family: int
    channel: int
    control: int


@dataclass(frozen=True, slots=True)
class BroadcastSettings:
    track_id: int | None = None
    device_id: str | None = None
    binding: MidiBinding | None = None


class BroadcastStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def read(self) -> BroadcastSettings:
        with self._database.connect() as connection:
            self._database.require_current_schema(connection)
            row = connection.execute(
                """SELECT announcement_track,midi_device,midi_family,midi_channel,midi_control
                    FROM broadcast_controls WHERE id=1"""
            ).fetchone()
            if row is None:
                raise SchemaError("Missing broadcast controls settings")
            track, device, family, channel, control = row
            return BroadcastSettings(
                track, device, None if family is None else MidiBinding(family, channel, control)
            )

    def assign(self, track_id: int | None) -> None:
        with self._database.transaction() as connection:
            self._database.require_current_schema(connection)
            connection.execute(
                "UPDATE broadcast_controls SET announcement_track=? WHERE id=1", (track_id,)
            )

    def select_device(self, device_id: str | None) -> None:
        with self._database.transaction() as connection:
            self._database.require_current_schema(connection)
            connection.execute(
                """UPDATE broadcast_controls SET midi_device=?,midi_family=NULL,
                    midi_channel=NULL,midi_control=NULL WHERE id=1""",
                (device_id,),
            )

    def bind(self, device_id: str, binding: MidiBinding) -> None:
        with self._database.transaction(timeout=0.1) as connection:
            self._database.require_current_schema(connection)
            result = connection.execute(
                """UPDATE broadcast_controls SET midi_family=?,midi_channel=?,midi_control=?
                    WHERE id=1 AND midi_device=?""",
                (binding.family, binding.channel, binding.control, device_id),
            )
            if result.rowcount != 1:
                raise SchemaError("The MIDI device changed during assignment")
