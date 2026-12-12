# Risk register

| ID | Risk | Severity | Mitigation and verification | Owner / gate |
| --- | --- | --- | --- | --- |
| R01 | Music plays during lessons following a resume, clock jump or stale callback. | Critical | Reconcile every boundary and tick; fail closed; invalidate old commands; test jump and resume on Windows. | Engineering · M1/M6 |
| R02 | PA announcement or microphone priority differs from expected behavior. | Critical | Verify actual amplifier and every relevant announcement path with school staff. | School AV · M6 |
| R03 | Excessive loudness from peak overshoot, encoding or gain. | Critical | Post-process measured acceptance, device cap and witnessed analog calibration. | Engineering and AV · M3/M6 |
| R04 | STOP cannot be written due to permissions, locks or disk failure. | Critical | Mute first; surface persistence error; validate restart, interrupted writes and recovery semantics before arming. | Engineering · M1/M2 |
| R05 | Output disappears or Windows uses an unexpected default. | High | Bind explicit device, stop on disappearance and require explicit selection before a different output is used. | Engineering · M2 |
| R06 | Qt or FFmpeg licensing/bundling evidence is incomplete. | High | Record binary hashes, exact sources, configure flags, dependency notices, and replacement test. Gate distribution. | Release engineering · M5 |
| R07 | Storage fills or app stops responding during background work. | High | Bounded queues, disk quotas, timeouts, LRU and worker isolation. Verify contention and cleanup. | Engineering · M3 |
| R08 | Existing database is lost or downgraded during update. | High | Transactional migrations, verified backup, restore in safe mode and clean rollback rehearsal. | Engineering · M1/M5 |
| R09 | Private GitHub publication and admin policy cannot be verified. | Medium | Preserve the local repo; use the personal account when authorized and record plan and permissions. | Product Owner and engineering · M0 |
| R10 | Original UX files unavailable. | Medium | Use PRD and official logo for M0; reconcile with supplied references before M4 UX acceptance. | Product Owner · M4 |
| R11 | OS sleep, locked session or lid behavior stops monitoring. | High | Document operational settings and test resume, lock screen and reboot on school hardware. | School IT · M6 |
| R12 | Public performance rights or branding approvals are unresolved. | High | School validates media use and branding before pilot and distribution. | Product Owner · M6 |
