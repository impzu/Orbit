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

- [x] Settings in AppData\Orbit; per-project xml and graded folders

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
