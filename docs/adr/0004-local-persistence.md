# ADR 0004 · Local storage and migration

**Status** Accepted and extended in M1-01.

SQLite stores application state under per-user AppLocalDataLocation. Migrations
are ordered statements with an atomic schema and user_version update. Reject
unsupported schema versions and invalid safety state. Use SQLite integrity and
backup APIs for the planned backup workflow and retain original data if recovery
fails. Normalized files live outside the database and can be rebuilt locally.

## Safety session protocol

Schema v2 adds a nullable session ID and a recovery latch to the singleton safety
row. A fresh database is disarmed. The v1 migration preserves emergency STOP and
disarms any legacy automation configuration, with an explicit recovery latch if
that configuration was enabled. Migration, validation and session acquisition
run in a single immediate SQLite transaction at startup.

1. Hold the profile's single-instance lock. Open a safety session by persisting a
   unique session ID before granting any safety authorization. A prior active ID
   means termination was unverified, so latch recovery and disable automation in
   the same transaction. An unreadable or invalid database produces inhibition.
2. On STOP, inhibit in memory immediately. The SQLite transaction writes emergency
   STOP and disables automation together. A failed or unconfirmed write leaves
   the current process inhibited and the session ID in place. The next startup
   latches recovery, even when interruption occurred before a STOP commit.
3. Finish the session only after orderly termination and confirmed audio shutdown.
   A completed session clears its ID without clearing STOP or recovery. A process
   that fails a safety write leaves its ID in place even during normal application
   exit. Runtime updates require the current session ID, so a stale process cannot
   modify a later session's safety state.
4. An explicit acknowledgement can clear saved STOP and recovery. The same
   transaction keeps automation disabled. An operator UI and a separate validated
   automation enable action belong to later tasks. Configuration restore must
   preserve existing STOP or latch recovery, and write automation disabled before
   making the restored database available to the application.

The protocol uses SQLite transactions with full synchronous durability and the
single-instance guard. It covers interrupted commits and failed writes under
normal filesystem semantics. Replacing the whole database outside the application
is outside the supported recovery flow. The M0 application rejects the newer schema.

## Timetable storage

Schema v3 adds scoped weekday slots, unique local-date exceptions and replacement
slots. Time boundaries use integer minutes from local midnight with an exclusive
end. The exclusive boundary `1440` represents the following midnight. Empty
exception slots close that date. A replacement applies to its date only.

Schedule changes replace a day or exception in a single immediate transaction.
Enabled and disabled slots share overlap validation. The database enforces interval
limits and overlap constraints during inserts and updates, and the domain validates
the ordered intervals again when reading all tables in one snapshot. Slot playlist
IDs are opaque references until the catalog exists. Creating or migrating a
database starts with an empty timetable and preserves the existing safety state.
