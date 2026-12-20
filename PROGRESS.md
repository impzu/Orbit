# Progress (so work can resume after an interruption)
Spec: Premiere CEP panel + Resolve Studio script. Windows only. See README.md.

## Current tasks
- [x] Remove Mac files; review fixes (buffer mismatch stop, nest length check, show renders in media pool)
- [x] Log fills the panel height
- [x] Every video clip goes into the XML, including disabled ones and nests / multicam / merged clips
- [x] Carry disabled(V|A|A&V) through Resolve and apply it to the nests in Premiere
- [x] Raw sources (.braw) fall back to ProRes 422 HQ under "Original"

- [x] Theme color picker in both panels

- [x] Renamed to Orbit; logo in assets/

- [x] Main tab with centered logo banner in both panels

- [x] Tighter, centered banner; blood red theme

- [x] Settings in AppData\orbit; per-project xml and graded folders

- [x] Renamed everything to Orbit; default paths shown as placeholders; new README
- [x] Black video goes into the XML as a generated black file
- [x] Resolve: Import XML button; XML folder setting removed; theme colors the buttons
- [x] Relayer only uses another track when handles would collide; export no longer stops on unlinked clips; log saved to orbit_log.txt
- [x] User confirmed Import XML and Relayer in real Resolve
- [x] Export: renders stills as ProRes 4444 with alpha, sets render settings in groups, carries on past a failed clip
- [ ] User to confirm Export in real Resolve
- [x] Import XML rejoins stereo clips that arrive as two mono copies
- [ ] User to confirm stereo rejoin in real Resolve
- [ ] Speed changes are lost by scripted XML import (offer: write OTIO for Resolve instead)

## Not yet confirmed in the real apps
- Premiere nesting and effect copy (tested only against a mock)
- Resolve Relayer and export (tested only against a mock)

- [x] orbit_project.json: per-project folder settings in the orbit folder; Premiere records gradedFolder in orbit_clips.json for Resolve
- [ ] User to confirm orbit_project.json in real Premiere and Resolve

## Next batch (requested 2026-12-16)
DONE: item 2 (frame snapping in host.jsx: orbitAt/orbitSnap, buffer rounded to whole frames) and item 3 (Video and Audio tabs, export_options). Item 4 (two-planet logo) done too. Still to do: item 1 (speed).
User asked for five things. Say "continue from PROGRESS.md" to resume.

1. **XML at original speed, Premiere applies speed on re-import.**
   - xmlclean.js: drop the `timeremap` filter on every clip; for kept clips and their linked audio set `end = start + source duration` (use seconds from the manifest, `srcOut - srcIn`, converted to sequence frames) so the clip covers its whole used source range at 100%. Keep `start` unchanged (Resolve's Relayer matches on `start`).
   - Lengthened clips can overlap a neighbour on the same track. Plan: move the lengthened clip (and its audio) to a spare/new track in the cleaner, then rewrite every `<link>` trackindex/clipindex. Not yet known how Resolve handles same-track overlaps in XML.
   - Re-import: nest content stays at 100%; the nest instance on the timeline needs speed `s` (and reverse). **Research result: Premiere has no supported scripting call to set clip speed.** Adobe staff say the QE DOM is undocumented and "it's currently not possible to set a clip's speed". No QE `setSpeed` signature was found. Options to decide: (a) try QE `setSpeed` in try/catch and verify the resulting length, else warn "set speed by hand: N%"; (b) keep the original clip's own speed inside the nest (current behaviour) and ask the user to accept speed set by hand on the nest. Tell the user plainly which one works.
   - Resolve side: remove the "CHECK SPEED BY EYE" and "SPEED CHANGES ARE MISSING" logs; buffer now means 1s of source at 100%.
2. **24 vs 23.976 audit (+1 frame shift suspected).** Check every seconds<->frames conversion: host.jsx `orbitFps` (TICKS/timebase), main.js `Math.round(c.start * res.fps)`, xmlclean `<=1` start tolerance, Orbit.py `timeline_fps`, `match_clip`, `origin = tl.GetStartFrame()`, Relayer `SetPosition` (+h shift), export MarkIn/MarkOut (`end - 1`), handles.js frames/fps, `bodyFrames`/`headFrames` in sidecar. Test with 24, 23.976 and mixed-rate clips. Resolve timelines start at 01:00:00:00 (86400 frames at 24, 86314 at 23.976 non-drop) - check the offset is not off by one.
3. **Expand the Resolve export menu** with fine-tune controls (keep the presets): codec/profile, quality or bitrate, resolution, frame rate, audio codec/bit depth/sample rate, alpha, hardware encode, etc. Add to the Settings tab; store in orbit_resolve.json; apply in `apply_settings`.
4. **Logo: two planets.** Keep the rocket and trail. One planet for the Premiere side, one for the Resolve side. Do NOT redraw the real Adobe or Blackmagic logos; make two original planets (distinct colors/bands, no "Pr" lettering) and say so once. Update assets/make_logo.py, banner, Resolve banner.png, README images.
5. User said thanks; reply warmly and briefly.


## MAJOR REVISION (requested 2026-12-20) - resume from here
Design agreed with the user:
- XML for Resolve is already FLAT: every kept video clip on V1 one after another (original speed, no effects, all enabled), its linked audio beside it, unlinked audio dropped. Manifest gets `flatStart` (frames) per clip; Resolve matches on it.
- Resolve Relayer: every clip on V1 and its audio on A1 (first track of each audio type), handles added, a gap between clips (Settings > Gap between clips, default 1 s). No track-by-track logic. Everything is enabled in Resolve; the disabled(A|V|A&V) note stays in the manifest and sidecar.
- Speed and reverse are dropped for Resolve and re-applied in Premiere by baking them into the graded file with ffmpeg (Premiere has no script call to set clip speed).
- Premiere nest: only the specified clip's video and audio. Build with createSubsequence, then prune everything else. Audio: linked audio; if unsynced, move it in line with the video timecode; if missing, rebuild it from the source in the nest. Option: use the original clip's audio instead of Resolve's.
- Any STOPPED/FAILED line carries step, clip, file, frames, settings and the underlying error.
- Export order by timeline time with an "n of N" counter.
- Last step: rescan every file for timecode, 23.976 vs 24, and speed errors.

Checklist:
- [x] Stage 1: xmlclean.js flat XML + original speed + all enabled; main.js manifest flatStart (tests/test_xmlclean.py, tests/test_real_xml.py pass). Work is on branch `major-revision`; merge to main only when all stages are done.
- [x] Stage 2: Resolve flat Relayer, match by flatStart, gap setting, export order + counter, full-context errors, remove speed/black warnings (tests/test_resolve.py passes)
- [x] Stage 3: Premiere nest keeps only one clip (prune), audio relink/rebuild, original-audio option, speed/reverse bake in handles.js (tests/test_bake.js, tests/test_host.js pass)
- [x] Stage 4: error context in Premiere, README, tests, rescan (exact NTSC rates in ffmpeg), merged to main

## Public release checklist
- [ ] Fix the Premiere freeze during long imports (see README, Known issues)
- [ ] Choose a license and add a `LICENSE` file
- [ ] Rename the repository from `ColorsRoundtrip` to `orbit` and update the README clone URL
- [ ] Add screenshots of both panels to the README
- [ ] Test on a clean Windows machine (fresh Premiere 26, Resolve Studio, no dev tools)
- [ ] Decide which Premiere and Resolve versions are supported, and say so
- [ ] Tag a first release and add release notes
- [ ] Remove the ALPHA banner when the full round trip is reliable

## 2026-12-20 simplification (main)
- Removed buffers, handles, reversed frames and all audio transport. Only picture goes to Resolve; audio stays in Premiere.
- Resolve: Relayer puts every clip flat on V1 with a gap. Export is picture-only, pins the timeline frame rate, checks each render's frame count and rate.
- Premiere: XML has no audio; each clip is its exact source range at 100%. Nest = original (picture off, audio on) + graded picture above, starting at 0. ffmpeg bakes speed/reverse into the graded file (verified against real encodes, 23.976 and 29.97).
- Cause of the "choppy H.264" clips: files rendered at the source's 29.97 fps on a 23.976 timeline (seen in C047, C049, JHN_0242). Fixed by pinning the render rate; not yet confirmed in real Resolve.
- Removed the recovery branch.
