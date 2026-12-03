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
