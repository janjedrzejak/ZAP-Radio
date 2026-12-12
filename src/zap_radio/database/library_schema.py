"""Catalog and playlist migrations."""

CATALOG_MIGRATION = (
    """CREATE TABLE tracks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT NOT NULL,
        path_key TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL,
        artist TEXT NOT NULL DEFAULT '',
        duration_ms INTEGER NOT NULL DEFAULT 0 CHECK(duration_ms >= 0),
        size INTEGER NOT NULL DEFAULT 0 CHECK(size >= 0),
        modified_ns INTEGER NOT NULL DEFAULT 0,
        changed_ns INTEGER NOT NULL DEFAULT 0,
        digest TEXT NOT NULL DEFAULT '' CHECK(length(digest) IN (0, 64)),
        status TEXT NOT NULL CHECK(status IN ('verified', 'missing', 'invalid', 'unavailable')),
        error TEXT NOT NULL DEFAULT ''
    ) STRICT""",
)

CACHE_MIGRATION = (
    """CREATE TABLE normalization_settings (
        id INTEGER PRIMARY KEY CHECK(id=1),
        target_lufs INTEGER NOT NULL CHECK(target_lufs BETWEEN -30 AND -12),
        maximum_dbtp INTEGER NOT NULL CHECK(maximum_dbtp BETWEEN -9 AND -1)
    ) STRICT""",
    "INSERT INTO normalization_settings VALUES (1,-18,-2)",
    """CREATE TABLE normalized_audio (
        key TEXT PRIMARY KEY NOT NULL CHECK(length(key)=64 AND key NOT GLOB '*[^0-9a-f]*'),
        status TEXT NOT NULL CHECK(status IN ('pending','working','ready','failed')),
        attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 3),
        retry_at INTEGER NOT NULL DEFAULT 0,
        error TEXT NOT NULL DEFAULT '',
        size INTEGER NOT NULL DEFAULT 0 CHECK(size >= 0),
        modified_ns INTEGER NOT NULL DEFAULT 0,
        changed_ns INTEGER NOT NULL DEFAULT 0,
        integrated REAL,
        true_peak REAL,
        range_lu REAL,
        used_at INTEGER NOT NULL DEFAULT 0
    ) STRICT""",
    "CREATE INDEX normalized_audio_lru ON normalized_audio(status,used_at)",
)

PLAYLIST_MIGRATION = (
    """CREATE TABLE playlists (
        id TEXT PRIMARY KEY NOT NULL,
        name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 100),
        name_key TEXT NOT NULL UNIQUE,
        shuffle INTEGER NOT NULL DEFAULT 0 CHECK(shuffle IN (0,1)),
        resume INTEGER NOT NULL DEFAULT 0 CHECK(resume IN (0,1)),
        cursor_track INTEGER REFERENCES tracks(id) ON DELETE SET NULL,
        cursor_cycle INTEGER NOT NULL DEFAULT 0 CHECK(cursor_cycle>=0)
    ) STRICT""",
    """CREATE TABLE playlist_tracks (
        playlist_id TEXT NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
        track_id INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK(position>=0),
        PRIMARY KEY(playlist_id,track_id),
        UNIQUE(playlist_id,position)
    ) STRICT""",
    "CREATE INDEX playlist_tracks_source ON playlist_tracks(track_id)",
    """CREATE TABLE playback_history (
        id INTEGER PRIMARY KEY,
        occurred_at INTEGER NOT NULL,
        playlist_name TEXT NOT NULL,
        track_title TEXT NOT NULL,
        event TEXT NOT NULL CHECK(event IN ('started','ended','failed','stopped'))
    ) STRICT""",
    "CREATE INDEX playback_history_time ON playback_history(occurred_at)",
)
