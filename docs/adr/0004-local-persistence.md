# ADR 0004 · Local storage and migration

**Status** Accepted for M0.

SQLite stores application state under per-user AppLocalDataLocation. Migrations
are ordered statements with an atomic schema and user_version update. Reject
unsupported schema versions and invalid safety state. Use SQLite integrity and
backup APIs for the planned backup workflow and retain original data if recovery
fails. Normalized files live outside the database and can be rebuilt locally.
