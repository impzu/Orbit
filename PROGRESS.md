# Progress

Orbit: a Premiere Pro panel and a Resolve Studio panel for a color-grading round trip. Windows only. See README.md.

## How it works now (main)
- Only the picture goes to Resolve. Audio stays in Premiere.
- Premiere exports a flat XML: every clip on V1 with a gap between, no audio, no effects, 100% speed, exactly the source range the clip uses. Speed, reverse and disabled state go in `orbit_clips.json`.
- Resolve: Import XML, Relayer (every clip flat on V1 with a gap), grade, Export Timeline / Export Selected Clips (In-Out range) with STOP and Open Folder (picture only, one file per clip, timeline frame rate, each file checked for frame count and rate).
- Premiere: Import builds `NEST_<clip>` nests. Original picture off, original audio on, graded picture above it. ffmpeg bakes speed and reverse into the graded file.
- No buffers, handles or reversed frames.

## Test status
- Mock-tested: Resolve panel (`tests/test_resolve.py`), Premiere nesting (`tests/test_host.js`).
- Tested on real data: XML cleaner (`tests/test_xmlclean.py`, `tests/test_real_xml.py`), speed bake against real ffmpeg encodes at 23.976 and 29.97 fps (`tests/test_bake.js`).
- Not yet run in the real apps since the simplification (2026-12-20): everything above.

## Open items
- [ ] Run the small test in the real apps: about 5 clips, one sped up, one disabled, one 29.97 fps. Ungraded, then check with the Difference blend mode.
- [ ] Confirm Resolve renders every clip at the timeline frame rate in a full export. The 2026-12-20 test run rendered 29.97 fps clips at 29.97 because Frame rate was on "Match source" (now removed). Export now stops on any file that is off.
- [ ] Premiere can freeze partway through a long import (seen after about 38 of 81 nests). Cause unknown. See README, Known issues.
- [ ] Speed changes during a clip (ramps) get their average speed.

## Public release checklist
- [ ] Fix the long-import freeze
- [ ] Choose a license and add `LICENSE`
- [x] Update remaining `ColorsRoundtrip` references (only the installer's cleanup of the old names is left)
- [ ] Screenshots of both panels in the README
- [ ] Test on a clean Windows machine (fresh Premiere 26 and Resolve Studio, no dev tools)
- [ ] Decide which Premiere and Resolve versions are supported, and say so
- [ ] Tag a first release with notes
- [ ] Remove the ALPHA banner once the full round trip is reliable

## History
- 2026-12-20: Export Timeline / Export Selected Clips (In-Out), STOP and Open Folder. Frame rate is always the timeline's ("Match source" removed); a render with the wrong frame count or rate is deleted and stops the export. Log follows the newest line.
- 2026-12-20: simplified to picture-only with no handles. Removed Copy grades (it could overwrite grades). Removed the recovery branch.
- 2026-12-20: flat relayer, one clip per nest, full error context in both panels.
- Earlier: Orbit rename, per-project folders, theme colors, expanded export menu, two-planet logo.

