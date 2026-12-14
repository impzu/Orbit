# Progress (so work can resume after an interruption)
Spec: Premiere CEP panel + Resolve Studio script. Windows only. See README.md.

## Current tasks
- [x] Remove Mac files; review fixes (buffer mismatch stop, nest length check, show renders in media pool)
- [ ] Log fills the panel height
- [ ] Every video clip goes into the XML, including disabled ones and nests / multicam / merged clips
- [ ] Carry disabled(V|A|A&V) through Resolve and apply it to the nests in Premiere
- [ ] Raw sources (.braw) fall back to ProRes 422 HQ under "Original"

## Not yet confirmed in the real apps
- Premiere nesting and effect copy (tested only against a mock)
- Resolve Relayer and export (tested only against a mock)
