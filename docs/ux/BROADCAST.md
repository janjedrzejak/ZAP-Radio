# Broadcast interface design tokens

`Theme.qml` centralizes the operator palette for both local themes. The
official Product Owner PNG retains its original colors, transparency and
aspect ratio in the shared header.

| Role | Dark | Light |
| --- | --- | --- |
| Window | #0C121C | #F3F6FA |
| Panel | #151F2D | #FFFFFF |
| Navigation and chrome | #101927 | #E8EFF6 |
| Border | #31455B | #CFDAE6 |
| Accent and focus | #00D4C7 | #006C73 |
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
