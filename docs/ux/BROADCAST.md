# Broadcast interface design tokens

`Theme.qml` centralizes the operator palette for both local themes. The
official Product Owner PNG retains its original colors, transparency and
aspect ratio in the shared header.

| Role | Dark | Light |
| --- | --- | --- |
| Window | #0C121C | #F3F6FA |
| Panel | #151F2D | #FFFFFF |
| Navigation | #081827 | #E8EFF6 |
| Header and sidebar highlight | #0B2437 | #E1EFF6 |
| Studio surface top / base | #16354B / #0B2031 | #FFFFFF / #F2F8FC |
| Recessed surface top / base | #081927 / #06131F | #F7FBFE / #EAF3F8 |
| Panel outline | #3D627C | #ADC3D1 |
| Border | #31455B | #CFDAE6 |
| Accent and focus | #41DDEB | #006C73 |
| Filled action | #007B83 | #126675 |
| Main text | #EAF0F7 | #152B43 |
| Secondary text | #A9BDD0 | #435974 |
| Ready | #52D6A9 | #17633F |
| Deadline and warning | #EFB45B | #805000 |
| Emergency STOP | #B8263B | #B8263B |

Segoe UI is used for controls and prose. Consolas aligns changing numerical
readouts. The header, sidebar and diagnostic strip stay available while
content scrolls. A visible text label accompanies every critical state.
The clock and fader use shared components and scale with the available
Qt layout width.

The mockup refinement aligns the logo column with navigation and separates the
broadcast status, Warsaw clock and STOP in the shared header. The dashboard
groups the current track, waveform and progress bar beside a master faceplate.
The weekly overview shows all supported days and the selected day's actual slots.
The audio page separates the route, calibration and manual test. Settings and
diagnostics use paired cards on wide windows and stack on narrow windows.

The waveform display scales its vertical viewport by the absolute peak of the
actual envelope with a 25% full-scale floor. All bins for the track use the same
scale. Time, media position and the cutoff remain on the media-duration axis.
