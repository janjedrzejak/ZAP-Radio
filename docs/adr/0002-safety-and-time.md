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
identity.

[Python zoneinfo](https://docs.python.org/3.12/library/zoneinfo.html) ·
[tzdata 2026.6](https://pypi.org/project/tzdata/2026.6/)

## Runtime reconciliation

The Qt driver requests a fresh decision at least every scheduled 250 ms pulse
and at a known start, fade or end when that boundary comes sooner. The
coordinator samples UTC and a monotonic clock. A missed pulse longer than two
seconds, a backward UTC sample, a mismatch over half a second between elapsed
times, or an explicit resume event revokes the active generation. A fresh
decision can authorize a later occurrence at the next pulse. The pulse also
detects a gap after the Windows event loop resumes.

The coordinator retains the latest started occurrence for the process. It
does not restart a retired occurrence or replay an earlier one after a clock
rewind. A clean process restart may enter the current break once authorization
is validated again. A new generation replaces the old one only after stopping
it. A failed stop is retried and prevents any further start while output is
unconfirmed. Completion callbacks apply only to the active generation.

Every start command carries an absolute monotonic cutoff. The media loop
checks the deadline independently of the GUI on a 20 ms precise timer. It
targets mute 50 ms before the deadline to allow for normal timer and command
latency. Fade-in begins when the player reports that the current generation is
playing. Fade-out uses the slot boundary and never increases gain once it
begins. The cap and requested gain are fixed for the generation. Scheduled
playback uses the validated catalog and the saved limit for the selected output.

Qt timers can run late under system load or suspension. Driver buffering and
audible cutoff timing require hardware acceptance. A local Windows test with
a silent WAV measured Qt output state and clock timing during STOP and deadline
expiry. It exercised the media loop while the GUI event loop was idle.

[Qt timer accuracy](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QTimer.html)

## Operator audio checks

The operator can request a five-second calibration or a ten-second manual
check when no generation is active, the selected output is ready, and safety
permits it. Both use a locally generated, amplitude-limited PCM test signal
and the same generation counter, fade-in, fade-out and independent audio
cutoff as scheduled playback. A calibration audition uses the selected value
between 1% and 10% of linear Qt gain. The operator can save it only after
the current generation has reached that gain and stopped successfully with
the same output selected. A manual check requires the saved limit and uses
it as its gain cap. These percentages are provisional software settings.

An operator check can run with automation disabled. An active check and
scheduled playback are mutually exclusive. Cancel, STOP, route loss, an
invalid clock and detected suspension invalidate the active check. STOP
latches for both modes and its acknowledgement leaves automation disabled.
The PCM test signal is generated on demand in a temporary directory and
removed after audio shutdown. School staff acceptance covers the actual
amplifier path and acoustic level.

## Automation commissioning

The operator first selects an available endpoint, builds playlists with
validated normalized tracks, saves a timetable with at least one enabled
slot, and calibrates the endpoint. Pressing global STOP during a manual
test can record evidence for that endpoint and cap. The current generation
must have reached the test gain and the runtime must confirm shutdown. The
operator clears the saved lockout and explicitly opts in through the
Automation panel. The panel suggests incomplete settings without imposing
an order for unrelated actions.
The enable action checks current source and artifact stamps in the scheduled
playlists before committing the opt-in.

On clean restart, the application waits silently for the library snapshot and
compares the live prerequisites with the committed fingerprint. A missing
device, unavailable schedule, loss of a scheduled playlist's ready tracks, or
a timetable, normalization or calibrated limit change that invalidates the
fingerprint silences scheduled output and revokes opt-in. The normal playback
path continues to check source and cache validity at transitions and runtime
pulses. After a successful pause or STOP, a new opt-in is required. Recovery
requires a new STOP trial. A failed safety write inhibits the process.

## Broadcast time and master output

The Warsaw clock uses the evaluator's unique boundary resolver. The UI displays
the next configured occurrence even when the profile cannot authorize playback.
The active countdown observes the runtime's current monotonic grant. The
scheduled display can reach zero and the media loop retains its independent
50 ms guard. A paused or stalled media sample cannot project a cutoff into the
track.

The master fader maps 0–100% directly to linear amplitude. Display dB relative
to the calibration cap as `20 × log10(amplitude)`, with −∞ at zero. Scheduled
Qt output uses the calibrated gain and fade envelope multiplied by the master
amplitude. Once fading out, the effective master ceiling can only decrease for
that grant. MUTE silences the output immediately, retaining the master position
and the current scheduled media clock. Unmute revalidates the existing grant
without issuing another. The media loop still enforces the generation and
deadline. The application does not change Windows volume.

Calibration and the finite manual STOP test use their own approved trial gains.
MUTE blocks new trials and cancels an active trial. The trial must be started
again explicitly. Scheduled and trial gain are both subordinate to STOP, route
loss and expiry.

## Scheduled source switches

Music pause parks the media offset and keeps the occurrence and its original
monotonic deadline. The media loop synchronously captures the position and
stops muted. A parked source or a source held for an announcement resumes in
a fresh generation after rechecking the schedule, clock, authorization,
calibrated endpoint and source stamps. Audio stays muted through media load
and seeking. New source transitions stop once the break fade begins.
STOP, failed authorization, a discontinuity, route loss and expiry cancel the
temporary state. Pause does not change automation opt-in.

Announcements use the verified PCM frame count and reserve a 300 ms start
allowance including the media loop's cutoff margin. The sound thread enforces
the last acceptable gain start as well as the original break deadline.
The UI action and MIDI input use the same checks. A too-long or unavailable
announcement leaves the music session in place. If the remaining time becomes
insufficient during a confirmed stop, the runtime can restore the music offset
subject to the same authorization. A completed announcement can restore
previously paused music to its parked state. Announcement failure stays silent.
Master MUTE, the calibration cap and STOP apply to every scheduled source.

Pause and resume mappings express a desired state. Repeating the same action
does not invert that state. Resume requires the parked track and current
scheduled grant. A selected announcement uses the same switching path as the
quick button and retains its own identity until the transition ends. Changing
the quick selection has no effect on a different announcement already on air.

The air queue simulates the timetable and selection logic against a library
snapshot in a worker. It uses no audio or persistence operations. Future times
are estimates because decoder startup, operator actions and file availability
can change them. During pause the displayed order and baseline depend on when
music resumes. Other school audio sources retain their separate hardware gate.
