"""Persist the opaque identifier of the explicitly selected output."""

import sqlite3

from zap_radio.audio.routing import OutputStorageError
from zap_radio.audio.test_signal import CALIBRATION_MAX_PERCENT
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
                    """INSERT INTO audio_output_selection (id, device_id) VALUES (1, ?)
                        ON CONFLICT(id) DO UPDATE SET
                            device_id = excluded.device_id, calibrated_percent = NULL
                        WHERE audio_output_selection.device_id != excluded.device_id""",
                    (identifier,),
                )
        except (OSError, sqlite3.Error, SchemaError) as error:
            raise OutputStorageError("The audio output selection could not be saved") from error

    def read_calibration(self, identifier: bytes) -> int | None:
        try:
            with self._database.connect() as connection:
                self._database.require_current_schema(connection)
                row = connection.execute(
                    "SELECT device_id, calibrated_percent FROM audio_output_selection WHERE id = 1"
                ).fetchone()
                if row is None or row[0] != identifier:
                    raise OutputStorageError("The selected output changed")
                percent = row[1]
                if percent is not None and (
                    type(percent) is not int or not 1 <= percent <= CALIBRATION_MAX_PERCENT
                ):
                    raise OutputStorageError("The audio calibration is invalid")
                return percent
        except (OSError, sqlite3.Error, SchemaError) as error:
            raise OutputStorageError("The audio calibration could not be read") from error

    def save_calibration(self, identifier: bytes, percent: int) -> None:
        if type(percent) is not int or not 1 <= percent <= CALIBRATION_MAX_PERCENT:
            raise OutputStorageError("The audio calibration limit is invalid")
        try:
            with self._database.transaction() as connection:
                self._database.require_current_schema(connection)
                cursor = connection.execute(
                    """UPDATE audio_output_selection SET calibrated_percent = ?
                        WHERE id = 1 AND device_id = ?""",
                    (percent, identifier),
                )
                if cursor.rowcount != 1:
                    raise OutputStorageError("The selected output changed")
        except (OSError, sqlite3.Error, SchemaError) as error:
            raise OutputStorageError("The audio calibration could not be saved") from error
