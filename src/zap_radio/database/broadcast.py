"""Persist prepared announcements and MIDI assignments."""

from dataclasses import dataclass

from zap_radio.database.store import Database, SchemaError


@dataclass(frozen=True, slots=True)
class MidiBinding:
    family: int
    channel: int
    control: int


@dataclass(frozen=True, slots=True)
class MidiMapping:
    id: int
    device: str
    binding: MidiBinding
    action: str
    announcement_id: int | None = None


@dataclass(frozen=True, slots=True)
class Announcement:
    id: int
    track_id: int
    name: str


@dataclass(frozen=True, slots=True)
class BroadcastSettings:
    quick_id: int | None = None
    device_id: str | None = None
    announcements: tuple[Announcement, ...] = ()
    mappings: tuple[MidiMapping, ...] = ()

    def announcement(self, identifier: int | None = None) -> Announcement | None:
        selected = self.quick_id if identifier is None else identifier
        return next((item for item in self.announcements if item.id == selected), None)


class BroadcastStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def read(self) -> BroadcastSettings:
        with self._database.connect() as connection:
            connection.execute("BEGIN")
            self._database.require_current_schema(connection)
            row = connection.execute(
                "SELECT quick_announcement,midi_device FROM broadcast_controls WHERE id=1"
            ).fetchone()
            if row is None:
                raise SchemaError("Missing broadcast controls settings")
            announcements = tuple(
                Announcement(*item)
                for item in connection.execute(
                    "SELECT id,track_id,name FROM announcements ORDER BY id"
                )
            )
            rows = connection.execute(
                """SELECT id,device,family,channel,control,action,announcement_id
                    FROM midi_mappings ORDER BY id"""
            )
            mappings = tuple(
                MidiMapping(
                    identifier, device, MidiBinding(family, channel, control), action, target
                )
                for identifier, device, family, channel, control, action, target in rows
            )
            return BroadcastSettings(*row, announcements, mappings)

    def add_announcement(self, track_id: int, name: str) -> int:
        with self._database.transaction() as connection:
            self._database.require_current_schema(connection)
            identifier = connection.execute(
                "INSERT INTO announcements(track_id,name) VALUES (?,?)", (track_id, name)
            ).lastrowid
            connection.execute(
                """UPDATE broadcast_controls SET quick_announcement=?
                    WHERE id=1 AND quick_announcement IS NULL""",
                (identifier,),
            )
            return identifier

    def rename_announcement(self, identifier: int, name: str) -> None:
        with self._database.transaction() as connection:
            self._database.require_current_schema(connection)
            connection.execute("UPDATE announcements SET name=? WHERE id=?", (name, identifier))

    def remove_announcement(self, identifier: int) -> None:
        with self._database.transaction() as connection:
            self._database.require_current_schema(connection)
            connection.execute("DELETE FROM announcements WHERE id=?", (identifier,))

    def set_quick(self, identifier: int | None) -> None:
        with self._database.transaction() as connection:
            self._database.require_current_schema(connection)
            connection.execute(
                """UPDATE broadcast_controls SET quick_announcement=? WHERE id=1
                    AND (? IS NULL OR EXISTS (SELECT 1 FROM announcements WHERE id=?))""",
                (identifier, identifier, identifier),
            )

    def select_device(self, device: str | None) -> None:
        with self._database.transaction(timeout=0.1) as connection:
            self._database.require_current_schema(connection)
            connection.execute("UPDATE broadcast_controls SET midi_device=? WHERE id=1", (device,))

    def save_mapping(self, mapping: MidiMapping) -> MidiMapping | None:
        """Return the committed mapping, or None if the signal or target is unavailable."""
        fields = (
            mapping.device,
            mapping.binding.family,
            mapping.binding.channel,
            mapping.binding.control,
            mapping.action,
            mapping.announcement_id,
        )
        with self._database.transaction(timeout=0.1) as connection:
            self._database.require_current_schema(connection)
            if (
                mapping.announcement_id is not None
                and not connection.execute(
                    "SELECT 1 FROM announcements WHERE id=?", (mapping.announcement_id,)
                ).fetchone()
            ):
                return None
            if connection.execute(
                """SELECT 1 FROM midi_mappings WHERE device=? AND family=? AND channel=?
                    AND control=? AND id<>?""",
                (*fields[:4], mapping.id),
            ).fetchone():
                return None
            if mapping.id:
                result = connection.execute(
                    """UPDATE midi_mappings SET device=?,family=?,channel=?,control=?,action=?,
                        announcement_id=? WHERE id=?""",
                    (*fields, mapping.id),
                )
                return mapping if result.rowcount == 1 else None
            identifier = connection.execute(
                """INSERT INTO midi_mappings(device,family,channel,control,action,announcement_id)
                    VALUES (?,?,?,?,?,?)""",
                fields,
            ).lastrowid
            return MidiMapping(
                identifier, mapping.device, mapping.binding, mapping.action, mapping.announcement_id
            )

    def remove_mapping(self, identifier: int) -> None:
        with self._database.transaction(timeout=0.1) as connection:
            self._database.require_current_schema(connection)
            connection.execute("DELETE FROM midi_mappings WHERE id=?", (identifier,))
