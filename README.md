# Alpha Preview - Version 0.8

<p align="center"><img src="assets/orbit-banner.svg" alt="Orbit." width="1000"></p>

# Orbit

**A round trip plugin for building a sequence in Adobe Premiere, converting the timeline for DaVinci Resolve, then automatically reimporting the colored files into Premiere.**

Orbit is two panels, one inside Premiere and one inside Resolve. They pass your cut back and forth, so you edit in
Premiere, grade in Resolve, and finish in Premiere again without rebuilding anything by hand.

Windows only for now. This is an alpha: work on a copy of your project.

---

# Getting started

## What you need
- Windows 10 or 11
- Adobe Premiere Pro 26
- DaVinci Resolve **Studio** (the free version cannot run the panel)
- [Python 3](https://www.python.org/downloads/windows/), 64-bit (Resolve uses it)
- [ffmpeg](https://ffmpeg.org/download.html): `winget install ffmpeg`

`install_or_update.bat` checks for all of these and prints a download link for anything that is missing.

## Install
1. Download the latest ZIP from the [Releases page](https://github.com/impzu/orbit/releases) and unzip it.
   (Or `git clone https://github.com/impzu/orbit` if you use Git.)
2. Close Premiere and Resolve.
3. Double-click `install_or_update.bat` and accept the administrator prompt.
4. Open the panels:
   - Premiere: **Window > Extensions > Orbit**
   - Resolve: **Workspace > Scripts > Utility > Orbit**

**To update:** if you cloned with Git, just double-click `install_or_update.bat` again. It pulls the newest version, installs it, and checks that Resolve will load the new script. If you used the ZIP, download the new ZIP and run `install_or_update.bat` from it. Either way, quit Premiere and Resolve completely and reopen them. Resolve keeps the old script until it is fully closed.

## How to use it
Only the **picture** goes to Resolve. Your audio never leaves Premiere.

| Step | Where | What to do |
|---|---|---|
| 1 | Premiere | **Export timeline XML** |
| 2 | Resolve | **Import XML**, then pick the file from step 1 |
| 3 | Resolve | **Relayer**. This puts every clip on one track with a gap between them |
| 4 | Resolve | **Grade** every shot |
| 5 | Resolve | **Export Timeline**, or **Export Selected Clips** |
| 6 | Premiere | **Import** the whole timeline, or just the selected clips |

In step 6 each original clip is replaced by a *nest* (a small timeline inside a clip) named `NEST_<clip name>`.
The nest keeps the original effects and label color, with your graded picture on top. Audio is not touched.

**Export Selected Clips:** press **I** and **O** on the Resolve timeline first. Every clip touching that range is exported.
**STOP** ends the render in progress. **Open Folder** shows the latest export.

## First test
Try Orbit on a copy of a project with about five clips: one plain, one with scale/position and color effects,
one at 200% speed, one starting on the first frame of its file, and two cut from the same file.
Go through every step **without grading**. Put the original over the result with the Difference blend mode:
the picture should be black.

## Need help?
See [Troubleshooting](#troubleshooting) below. Anything that says `STOPPED` or `FAILED` in a panel's log names the step,
clip and settings. Copy all of it into a [GitHub issue](https://github.com/impzu/orbit/issues), along with
`%APPDATA%\orbit\orbit_log.txt`.

---

# The details

Everything below is reference. You do not need it to get started.

## What each step does
1. **Export timeline XML (Premiere).** Orbit writes an XML file (a text description of your timeline) that is
   already *flat*: every video clip on video track 1, end to end with a gap between them, with no audio, effects,
   transforms, transitions or adjustment layers, and at **100% speed**. Each clip is exactly the part of its file
   that the clip uses. Speed, reverse and disabled state are saved in a clip list, `orbit_clips.json`.
2. **Import XML (Resolve).** Creates the timeline from that file.
3. **Relayer (Resolve).** On a copy of the timeline, puts every clip on V1 with a gap between them. Clips that are
   not part of the Premiere export are removed. Everything is switched on so you can grade it all, even clips that
   were disabled in Premiere.
4. **Export (Resolve).** Every clip is rendered on its own: exactly that clip's frames, picture only, at the
   timeline's frame rate. Orbit checks every finished file for the right frame count and rate, and stops if one is
   wrong. Don't edit the timeline while it exports.
5. **Import (Premiere).** Replaces each original with a nest in the `ORBIT/NESTS` bin (graded files go in
   `ORBIT/GRADED`). A nest holds only that one clip's picture. Inside, the original picture is switched
   off and the graded file plays on the track above, starting where the original starts.

There are no handles, buffers or reversed frames.

## Settings
| Setting | Where | What it does |
|---|---|---|
| XML folder | Premiere, per project | Where the XML and clip list go |
| Video folder | Premiere, per project | Where graded clips go. Resolve renders to the same place |
| ffmpeg | Premiere | Full path, if it is not found automatically |
| File name | Resolve | Default `COLOR_{name}_v{version}`; also `{timeline}` and `{date}` |
| Export preset | Resolve | See [Export presets](#export-presets) |
| Gap between clips | Resolve | Space between clips after Relayer, in seconds (default 1) |
| Theme color | both | Accent color of the panel. Violet is the default |
| Reset Path, Clear Log | both | Reset Path puts `orbit_log.txt`, the one log file both panels share, back in the default folder. Clear Log empties it |

## Where files go
Leave the folder boxes empty to use the defaults. Orbit makes an `orbit` folder next to your Premiere project file:

```
H:\FilmName\Adobe\
  filmname.prproj
  orbit\
    orbit_project.json       this project's folder settings
    xml\                     one folder per export
      timeline_2026-12-20_013000\   the XML and its clip list (orbit_clips.json)
    graded\                  one folder per Resolve export
      cut_2026-12-20_034607\       the graded clips and their .orbit.json files
```

- Every export gets its own timestamped folder, so an older export is never overwritten. Resolve names them `timeline_<date>_<time>` (whole timeline) or `selected_<date>_<time>` (just the clips between your In and Out).
- Inside each nest the original picture is on V1 (switched off) and the graded picture is on V2. The nest keeps the original's label color and effects.
- Graded files are named `COLOR_<clip>_v01`. The version goes up each time the same clip is exported again.
  Premiere's import uses each clip's newest graded file from any of those folders, so re-exporting only a few clips works.
- Keep the small `.orbit.json` file beside each graded clip. Premiere reads it.
- `orbit_project.json` holds the folder boxes for that project. Edit the boxes in Premiere, not the file.
  Folders inside `orbit` are stored relative to it, so you can move the whole project.
- If the project has never been saved, Orbit uses `%APPDATA%\orbit\projects\<project name>\` until it is.
- Other settings (theme and so on) are in `%APPDATA%\orbit\` (`orbit_premiere.json`, `orbit_resolve.json`).
- `%APPDATA%\orbit\last_export.json` remembers where the last export went. Empty folder boxes show it in grey,
  **Browse** and Resolve's **Import XML** open there, and Premiere's import buttons read it first.
- Resolve reads the clip list from beside the XML you import and renders into the graded folder Premiere recorded in it.
  The Video folder box in Resolve's own Settings overrides that.

## Export presets
- **Original** tries to match each source file's format. It stops if that would lose quality
  (for example 10-bit H.264). It is still a re-encode. MP4 sources are saved as `.mov`.
- **QuickTime/H.264** makes smaller files.
- **ProRes 422 HQ** makes large files and is the safest choice for keeping the grade exactly as you see it.

Raw footage (such as `.braw`) and nested clips always export as ProRes 422 HQ under *Original*.
Still images always export as ProRes 4444, so transparent areas stay transparent.

Every preset renders at the **timeline's frame rate**. Resolve otherwise keeps the rate of its last render,
and a file at the wrong rate looks choppy in Premiere.

The **Video tab** in Resolve fine-tunes the export. Every option starts on **Auto**, which is what Orbit normally does.
You can set resolution, frame rate (Auto or Custom), quality or bitrate, encoding profile, multi-pass, network
optimization, alpha, and color and gamma tags. If Resolve refuses an option, that clip still renders and the log
says which value it ignored. Leave Frame rate on Auto.

## How it handles...
- **Speed changes.** Resolve works on every clip at 100%. On import, Orbit re-encodes each speed-changed or reversed
  graded clip with ffmpeg so it is exactly as long as the clip on the timeline, then puts it on top of the original in
  the nest. The re-encoded copy is ProRes (`..._x160_96f.mov`, next to the graded file) and is reused if nothing
  changed. A clip whose speed changes during the clip (a ramp) gets its average speed, and the log warns.
  Reversed clips are limited to 900 frames; longer ones need the speed set by hand.
- **Audio.** Orbit never selects, copies or moves audio. It stays on the timeline exactly where it was.
  Nests are picture only.
- **Disabled clips** are sent too. Grade them; their nests come back disabled.
- **23.976 and other non-whole frame rates.** A 1 second gap is 24 frames at 23.976. Orbit snaps every nest
  position to whole frames, so clips do not land a frame off.
- **Importing the whole timeline** works on a copy named `<timeline>_COLOR_v1`, then `_v2` and so on each time.
  Running it from a `_COLOR` copy still counts from the original name, so names never stack.
  New grade versions: import again from your original timeline; clips already nested are skipped.
- **One clip per nest.** Premiere's nesting also grabs other clips that overlap the range, so Orbit removes
  everything that is not this clip's picture right after making the nest.
- **Effects** are re-applied using undocumented Premiere scripting. Check masks, curves and third-party effects.
- **Transitions** are not re-added to the nests. Add them again afterwards.
- **Left out:** titles, graphics, color mattes, adjustment layers, black video and loose audio. Premiere keeps them
  where they are, and the log lists each one.
- **Nests, multicam and merged clips** are included but are the least tested.
- **A failed clip.** If one clip fails to export, the others still render. The log ends with a `NOT EXPORTED` list,
  and Orbit stops only after three failures in a row.
- **A refused render setting.** If Resolve refuses a setting (an odd frame size), Orbit falls back and logs a
  `CHECK SIZE` line. If it refuses the frame rate, that clip is not rendered.
- **A render that does not match its clip.** A file with the wrong frame count or rate (for example 29.97 on a
  23.976 timeline, which plays unevenly) is deleted and the export stops, with the reason in the log.

## Known issues
- **Premiere can freeze partway through a long import** (seen after about 38 of 81 nests on a 4K timeline). Orbit
  pauses between nests, saves the project every 10 nests, and writes every step to `orbit_log.txt`, so a freeze names
  its step. The cause is still being tracked down. If it happens, send the log.
- Windows only for now.

## Troubleshooting
| Problem | Try |
|---|---|
| Orbit is missing from Premiere's Extensions menu | Run the installer again, then restart Premiere |
| Orbit is missing from Resolve's Scripts menu | Check you have Resolve Studio and 64-bit Python 3 |
| The Resolve panel still behaves like the old version after an update | Close and reopen Resolve. It keeps the old script loaded until it restarts |
| `ffmpeg not found` | Enter the full path to `ffmpeg.exe` in Premiere's settings and press **Test** |
| `No clips matched` | Export again from Premiere and import the new XML |
| `This clip list was made by an older Orbit` | Export the timeline again from Premiere, then Import XML, Relayer and export from Resolve |
| **Export Selected Clips** says there is no In/Out range | Press **I** and **O** on the timeline around the clips, then try again |
| `CHECK`, `FAILED` or `NOT EXPORTED` in the Resolve log | Check the clips it names. Send the log if it keeps happening |
| Premiere stops responding partway through **Import** | Known issue (see above). Force-close Premiere, delete the half-made `_COLOR` copy, and import again |
| A panel closes or Premiere stops responding | Send `%APPDATA%\orbit\orbit_log.txt`. Both panels add to this one file and never clear it. Each time a panel opens, and each action, gets a marker line (`[Premiere]` or `[Resolve]`) |

## What's in this repo
| Path | Contents |
|---|---|
| `premiere/com.orbit.panel/` | Premiere panel (HTML, JavaScript and ExtendScript) |
| `resolve/Orbit.py` | Resolve panel (Python) |
| `tests/` | Automatic checks (`python3 tests/test_xmlclean.py`, `node tests/test_bake.js` and so on) |
| `assets/` | Logo files and the scripts that draw them |
| `install_or_update.bat` | Installs Orbit, and updates it first if this is a Git copy (Windows) |
| `PROGRESS.md` | Development notes |

The logo is a ship flying a figure eight around two planets, one for each app. The planets are original artwork.
The "Orbit." title uses the [Outfit](https://fonts.google.com/specimen/Outfit) typeface (SIL Open Font License).
