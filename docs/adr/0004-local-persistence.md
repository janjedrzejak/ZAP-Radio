# ADR 0004 · Local storage and migration

**Status** Accepted and extended through schema v13.

SQLite stores application state under per-user AppLocalDataLocation. Migrations
are ordered statements with an atomic schema and user_version update. Reject
unsupported schema versions and invalid safety state. The backup workflow uses
SQLite integrity checks and the online backup API. Normalized files live outside
the database and can be rebuilt locally.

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
   transaction keeps automation disabled. The operator can acknowledge from the
   shell after output shutdown is confirmed. A separate validated automation
   enable action validates commissioning. Configuration restore must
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

## Audio output selection

Schema v4 adds an optional singleton `audio_output_selection` row. It stores
the exact Qt endpoint ID as a nonempty BLOB. An absent row means the operator
has not selected an output. Migrating v1 through v3 creates the empty table
and preserves existing settings and STOP. An archive can restore a selection
for an endpoint absent on the current machine. Such a selection remains
unavailable until the matching endpoint returns or the operator chooses a
different one.

Schema v5 adds a nullable `calibrated_percent` to that row. The schema limits
it to integer percentages from 1 to 10. A v4 selection migrates with a null
limit and requires calibration. Saving a different output clears the limit in
the same write. Saving a calibrated value requires the same selected ID in
the database. The archive retains the value with its output ID and the
restored profile requires review before output checks can begin.

## Configuration backup and restore

- Export to a new file in the operator's chosen folder. The worker takes an
  incremental SQLite snapshot of committed changes, including changes in a live
  WAL. On persistent contention it returns an error. It stages the copy beside
  its final destination and publishes it without replacing an existing backup.
  Staging uses a single exclusive directory creation. A denied NTFS write
  returns an error to the backup control, which can accept another destination.
  The application thread remains available for STOP.
- Accept standalone SQLite archives for schemas v1 through v13. In a private
  staging directory, compare the SQLite schema with the shipped migrations and
  check database integrity and foreign keys. Migrate the staged copy and
  validate the safety and timetable data. The selected archive is read-only.
  Recovery refuses unresolved journal sidecars and future schema versions.
- The operator explicitly confirms restore. The shell quits its event loop and
  verifies that output has stopped before replacing data. All database workers
  finish first and the profile lock stays held through recovery. Only the staged
  file receives changes. Both exports and restored files have automation off,
  require review, and carry no live session ID. Restore preserves a saved STOP
  in either the current profile or the archive.
- Publish one rolling rescue copy of the previous profile before replacing the
  current database with a same-volume file replacement. A failed replacement
  leaves the original in place. A corrupt original can be preserved byte for
  byte while the restored profile starts locked for review. If the original is
  cleanly closed, no app code accesses it between the rescue and replacement.
  Operators can retain exported copies across upgrades.

Schema v6 adds the local catalog, v7 adds the normalization settings and
job metadata, and v8 adds playlists and bounded playback history. A profile
copy includes those records and local source paths. Rebuildable PCM files are
outside the snapshot and are revalidated or recreated on the destination.

Validation covers normal local filesystem behavior and failed file operations
in tests. Power-loss durability across a filesystem rename and concurrent
database access by programs outside the profile lock are outside the verified
recovery contract. The rollback journal format keeps a backup self-contained.

[SQLite Online Backup API](https://www.sqlite.org/backup.html) ·
[SQLite integrity and foreign-key checks](https://www.sqlite.org/pragma.html#pragma_integrity_check) ·
[Python file replacement](https://docs.python.org/3.12/library/os.html#os.replace)

## Commissioning and automation

Schema v9 extends the safety singleton with the SHA-256 fingerprint of the
commissioned timetable, normalization recipe and tested output/cap, and a
separate fingerprint of the output/cap on which STOP was verified. Migration
disarms any older opt-in. The current session owns both writes. The STOP test
fingerprint is saved only with the emergency latch engaged and after confirmed
shutdown. Cleared STOP preserves that evidence so the operator can opt in.
An interrupted session, backup and restore clear both fingerprints. Clean
termination preserves the opt-in for revalidation on startup.

## Master preferences

Schema v10 adds a strict singleton with integer amplitude percent and independent
mute. New and migrated profiles start at 100% of the calibrated cap with MUTE
engaged. An export or restore preserves the fader position and engages MUTE
alongside the existing backup/restore lockout. A clean restart reads the committed
preference before runtime scheduling. A missing, invalid or failed preference
inhibits the process and keeps the existing durable session marker for recovery.

Only one coalesced preferences write is active. MUTE silences before submitting
the save. A gain or unmute result may be applied only after the latest requested
preference commits. The audio thread independently coalesces updates. STOP and a
failed write both take the synchronous path to silence. Rolling back across the
schema change requires the retained pre-upgrade v9 backup.

## Queue and broadcast controls

Schema v11 enables continuation for existing playlists in the migration.
Playlist creation explicitly enables it. A later opt-out is kept across
startup and clears that playlist's cursor. A valid saved cursor and cycle from
v10 are reused. The first new start saves the shuffle order so subsequent
membership edits can retain the current cycle. Cursor and history commits are
atomic. Live parked media positions belong to the current process and grant.

The singleton broadcast settings reference one catalog track and store one
MIDI endpoint and binding. A migrated profile starts without either assignment.
Playback history distinguishes music and announcements using a source field.
Routine upgrade retains commissioned safety and master preferences. The
existing export and restore rules still disarm automation and engage MUTE.
Rolling back the app across schema v11 requires a pre-upgrade v10 backup.

## Loudness correction preference

Schema v12 enables correction for new and existing profiles. It preserves
saved targets, peak limits and the keys of existing normalized artifacts.
The preference is included in backups. Changing it in the application
requires explicit reauthorization of scheduled playback. Rolling back across
schema v12 requires a pre-upgrade v11 backup.

## Named announcements and MIDI mappings

Schema v13 creates named announcement rows with stable IDs and catalog
references, a quick selection, and multiple MIDI mappings. It copies the
legacy track to the quick selection using its catalog title. The previous
device and learned note or CC are copied into an announcement action using
that ID. If the track is absent, the old signal still refers to the quick
selection and becomes usable once the operator assigns one.

Each device, message family, channel and number tuple is unique. Removing a
named announcement clears the quick selection if necessary and deletes
mappings pointing directly to it. Failure to save a mapping due to a storage
fault inhibits emissions. A rejected duplicate leaves the existing mappings
intact. Upgrade retains the safety state and normalized cache keys. Rolling
back requires a configuration backup from before the v13 migration.
