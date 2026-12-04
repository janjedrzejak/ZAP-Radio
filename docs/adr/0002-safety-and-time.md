# ADR 0002 · Safety gates and time reconciliation

**Status** Accepted. M1 and M2 own the implementation and verification gates.

Reconcile desired playback against the authorized slot and safety state frequently,
and react to boundaries and relevant events. This handles restarts, suspension and
clock changes that can bypass a single scheduled callback. Use UTC instants to
compare uniquely resolved Europe/Warsaw boundaries, a separate monotonic timer
for elapsed durations, and interval-end exclusion. Invalid calendars and unsafe
runtime state return silence with a reason.

Persist STOP and disabled automation atomically. Stop the local player before
persistence. Restored data also starts disabled, pending deliberate review.
One generation per playback intent prevents duplicate sessions and stale
transitions. Clearing STOP and arming automation require explicit operator
actions. The [durable session protocol](0004-local-persistence.md) inhibits
startup after an unverified prior session. An independent hardware check verifies
announcement priority.

## Timetable authorization

The evaluator receives a timezone-aware clock, an immutable timetable, the current
safety snapshot and the IDs of playlists with playable tracks. The default zone is
`Europe/Warsaw`. Windows distributions include pinned IANA data from `tzdata`.
The frozen startup smoke verifies that the Warsaw zone is readable offline.

Safety inhibits authorization before any timetable checks. A date-specific plan
replaces its weekday, including closure with an empty replacement. Disabled slots
are ignored. Enabled boundaries must resolve to one UTC instant each. A local
time in a daylight saving gap or fold has zero or two distinct round-trip
instants, so the evaluator returns silence for the affected date. Minutes from
midnight may reach `1440` at the exclusive end of the day. A break authorizes
playback on `[start, end)` with a five-second default fade lead clamped to the
break duration. Authorization also requires the assigned playlist to be ready.

Decisions carry a reason and the current occurrence when applicable. Repeated
evaluations of the same slot use the same local date and start minute as its
identity. The runtime coordinator owns periodic evaluation, detection of clock
discontinuities and application of the decision to audio.

[Python zoneinfo](https://docs.python.org/3.12/library/zoneinfo.html) ·
[tzdata 2026.6](https://pypi.org/project/tzdata/2026.6/)
