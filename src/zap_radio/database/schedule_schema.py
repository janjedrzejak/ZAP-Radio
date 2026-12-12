"""SQLite v3 timetable schema and overlap constraints."""

from typing import Final

_SLOT_COLUMNS: Final = """
        start_minute INTEGER NOT NULL CHECK (start_minute >= 0),
        end_minute INTEGER NOT NULL CHECK (start_minute < end_minute AND end_minute <= 1440),
        name TEXT NOT NULL CHECK (length(trim(name)) > 0),
        playlist_id TEXT NOT NULL CHECK (length(trim(playlist_id)) > 0),
        enabled INTEGER NOT NULL CHECK (enabled IN (0, 1))
"""


def _overlap_trigger(table: str, scope: str, operation: str) -> str:
    ignore_old_row = ""
    if operation == "UPDATE":
        ignore_old_row = f"AND NOT ({scope} = OLD.{scope} AND start_minute = OLD.start_minute)"
    return f"""CREATE TRIGGER {table}_{operation.lower()}_overlap
        BEFORE {operation} ON {table}
        WHEN EXISTS (
            SELECT 1 FROM {table}
            WHERE {scope} = NEW.{scope}
                AND start_minute < NEW.end_minute AND end_minute > NEW.start_minute
                {ignore_old_row}
        )
        BEGIN SELECT RAISE(ABORT, 'Overlapping schedule slots'); END"""


SCHEDULE_MIGRATION: Final = (
    f"""CREATE TABLE weekly_slots (
        weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
        {_SLOT_COLUMNS},
        PRIMARY KEY (weekday, start_minute)
    ) STRICT""",
    """CREATE TABLE calendar_exceptions (
        local_date TEXT PRIMARY KEY NOT NULL CHECK (length(local_date) = 10),
        kind TEXT NOT NULL CHECK (kind IN ('holiday', 'school_holiday', 'exam', 'event'))
    ) STRICT""",
    f"""CREATE TABLE exception_slots (
        local_date TEXT NOT NULL REFERENCES calendar_exceptions(local_date) ON DELETE CASCADE,
        {_SLOT_COLUMNS},
        PRIMARY KEY (local_date, start_minute)
    ) STRICT""",
    *(
        _overlap_trigger(table, scope, operation)
        for table, scope in (("weekly_slots", "weekday"), ("exception_slots", "local_date"))
        for operation in ("INSERT", "UPDATE")
    ),
)
