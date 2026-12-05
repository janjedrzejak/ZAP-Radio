"""Persist the opaque identifier of the explicitly selected output."""

import sqlite3

from zap_radio.audio.routing import OutputStorageError
from zap_radio.database.store import Database, SchemaError


class AudioOutputStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def read(self) -> bytes | None:
        try:
            with self._database.connect() as connection:
                self._database.require_current_schema(connection)
                rows = connection.execute(
                    "SELECT id, device_id FROM audio_output_selection LIMIT 2"
                ).fetchall()
                if not rows:
                    return None
                if len(rows) == 1 and rows[0][0] == 1:
                    identifier = rows[0][1]
                    if isinstance(identifier, bytes) and identifier:
                        return identifier
                raise OutputStorageError("Invalid stored audio output")
        except (OSError, sqlite3.Error, SchemaError) as error:
            raise OutputStorageError("The audio output selection could not be read") from error

    def save(self, identifier: bytes) -> None:
        try:
            with self._database.transaction() as connection:
                self._database.require_current_schema(connection)
                connection.execute(
                    """INSERT INTO audio_output_selection VALUES (1, ?)
                        ON CONFLICT(id) DO UPDATE SET device_id = excluded.device_id""",
                    (identifier,),
                )
        except (OSError, sqlite3.Error, SchemaError) as error:
            raise OutputStorageError("The audio output selection could not be saved") from error
