# ALPHA PREVIEW - EXPECT LARGE ERRORS

<p align="center"><img src="assets/orbit-logo-title.png" alt="Orbit." width="360"></p>

# Orbit

**Edit in Adobe Premiere Pro, color grade in DaVinci Resolve, and get the color back into your edit without rebuilding it by hand.**

Orbit is two panels: one inside Premiere and one inside Resolve. They pass your cut back and forth.

> **Status: beta.** Every step has been run on a real project, and the checks are automatic, but the newest
> simplified version (picture only, no handles) has not yet been through a full round trip on a long timeline.
> Expect rough edges, and work on a copy of your project.

## Why it exists
Premiere is where many people edit. Resolve is where many people color. Moving a finished cut between them
usually means exporting a file, fixing what did not survive, rendering shots one by one and lining them up
again. Orbit automates those steps.

## How it works
Only the **picture** goes to Resolve. Audio never leaves Premiere.

1. **Premiere: Export timeline XML.** Orbit writes an XML file (a text description of your timeline) that is
   already *flat*: every video clip sits on video track 1, end to end with a gap between them, with no audio, no
   effects, transforms, transitions or adjustment layers, and **at 100% speed**. Each clip is exactly the part of
   the file the clip uses. Speed, reverse and disabled state are saved in the clip list (`orbit_clips.json`).
2. **Resolve: press Import XML** and pick the file. Orbit creates the timeline.
3. **Resolve: press Relayer.** On a copy of the timeline, Orbit puts every clip on V1, end to end with a gap
   between them. Clips that are not part of the Premiere export are removed. Everything is switched on, so you
   can grade it all.
4. **Grade** each shot, including disabled ones.
5. **Resolve: Export.** Every clip is rendered on its own: exactly that clip's frames, picture only, at the
   timeline's frame rate. Orbit checks every finished file for the right frame count and rate, and stops if one is wrong.
   - **Export Timeline** renders every clip.
   - **Export Selected Clips** renders the clips touching the timeline's In to Out range. Press **I** and **O** on
     the timeline first. (Resolve does not let scripts see which clips are highlighted, so the range is used instead.)
   - **STOP** ends the render in progress and starts nothing further. **Open Folder** shows the latest export.
   - Do not edit the timeline while it exports.
6. **Premiere: Import** the whole timeline or just selected clips. Each original is replaced by a *nest*
   (a timeline inside a clip) named `NEST_<clip>`, placed in an `ORBIT/NESTS` bin (graded files go in `ORBIT/GRADED`)
   with the original's label color and effects. A nest holds only that one clip's picture and audio, nothing else
   from the timeline. Inside, the original picture is switched off, the original audio stays on, and the graded
   file plays on the track above, starting where the original starts. If a clip was sped up, slowed down or
   reversed, Orbit puts that back into the graded file with ffmpeg (see below).

There are no handles, buffers or reversed frames.

## What you need
- Windows 10 or 11
- Adobe Premiere Pro 26
- DaVinci Resolve **Studio** (tested on 21.2; the free version will not run the panel)
- [Python 3](https://www.python.org/downloads/) (64-bit), used by Resolve
- [ffmpeg](https://ffmpeg.org/), used to put speed changes back into graded clips: `winget install ffmpeg`
- [Git](https://git-scm.com/download/win), if you want to update with one command

## Install
```
git clone https://github.com/impzu/orbit
```
No Git? Use **Code > Download ZIP** on GitHub and unzip it.

Close Premiere and Resolve, then right-click `install_windows.bat` and choose **Run as administrator**.
The installer also allows unsigned Adobe extensions (`PlayerDebugMode`), which this panel needs.

- In Premiere: **Window > Extensions > Orbit**
- In Resolve: **Workspace > Scripts > Utility > Orbit**

**To update:** `git pull`, run the installer again, restart both apps.

## Settings
| Setting | Where | What it does |
|---|---|---|
| XML folder | Premiere, per project | Where the XML and clip list go |
| Video folder | Premiere, per project | Where graded clips go. Resolve renders to the same place |
| ffmpeg | Premiere | Full path, if it is not found automatically |
| File name | Resolve | Default `COLOR_{name}_v{version}`; also `{timeline}` and `{date}` |
| Export preset | Resolve | See below |
| Gap between clips | Resolve | Space between clips after Relayer, in seconds (default 1) |
| Theme color | both | Accent color of the panel. Violet is the default |
| Reset Path, Clear Log | both (Settings) | Reset Path puts `orbit_log.txt`, the one log file both panels share, back in the default folder (the other panel follows). Clear Log empties it |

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

`orbit_project.json` is made the first time you export or save settings. The XML and Video folder boxes in
Premiere's Settings tab belong to the open project and are saved in this file, so each project keeps its own.
Folders inside `orbit` are stored relative to it, so you can move the whole project. Edit the boxes in
Premiere rather than the file.

Every Export timeline XML makes a new folder named after the timeline and the time, and everything from that
export goes inside it: the XML, the clip list and the working files. Every Resolve **Export** does the
same inside the graded folder, so an older export is never overwritten. Graded files are named
`COLOR_<clip>_v01`; the version goes up each time the same clip is exported again. Import in Premiere uses, for each
clip, its newest graded file from any of those folders, so re-exporting only a few clips works.

If the project has never been saved, Orbit uses `%APPDATA%\orbit\projects\<project name>\` until it is.
Other settings (theme and so on) stay in `%APPDATA%\orbit\` (`orbit_premiere.json`, `orbit_resolve.json`).

`%APPDATA%\orbit\last_export.json` remembers where the last export went: the XML export folder and the folder
that holds it (`xml`, `xmlRoot`), and the graded export folder and the folder that holds it (`graded`, `gradedRoot`).
It is used the same way everywhere:
- **Folder boxes:** leave a box empty and the grey text shows the folder Orbit will use. In Premiere that is the
  folder from this project's last export, or the default if there is none. In Resolve it is the graded folder of
  the current timeline's clip list, or the last graded folder.
- **Browse** opens at that folder.
- **Resolve's Import XML** opens inside the last XML export folder.
- **Premiere's import buttons** read the last XML and graded folders first. The log shows which were used.

Resolve reads the clip list from beside the XML you import, and renders into the graded folder Premiere recorded in
it. The Video folder box in Resolve's own Settings overrides that.

## Export presets
- **Original** tries to match each source file's format. It stops if that would lose quality
  (for example 10-bit H.264). It is still a re-encode. MP4 sources are saved as `.mov`.
- **QuickTime/H.264** makes smaller files.
- **ProRes 422 HQ** makes large files and is the safest choice for keeping the grade as you see it.

Raw footage (such as `.braw`) and nested clips always export as ProRes 422 HQ under *Original*.
Still images always export as ProRes 4444.

Every preset renders at the **timeline's frame rate**. Resolve otherwise keeps the rate of its last render, and a file
at the wrong rate looks choppy in Premiere.

## First test
If you are trying Orbit for the first time, use a copy of a project with about five clips: one plain, one with scale/position and color effects,
one at 200% speed, one starting on the first frame of its file, and two cut from the same file.
Go through all the steps **without grading**. Put the original over the result with the Difference blend
mode: the picture should be black.

## Good to know
- **Import whole timeline** works on a copy named `<timeline>_COLOR_v1`, then `_v2` and so on each time you run it.
  Running it from a `_COLOR` copy still counts from the original name, so names never stack.
- **Inside each nest,** the original picture is switched off and its audio stays on.
- **Only that clip goes in each nest.** Premiere's nesting also grabs other clips that overlap the range, so Orbit
  removes everything that is not this clip's picture and its audio right after making the nest.
- **Audio that is linked and in sync** is used as it is. If it is out of sync, or missing, Orbit remakes it inside
  the nest from the source file, lined up with the picture's timecode. A speed-changed clip's audio cannot be
  remade this way; the log says so.
- **Disabled clips** are sent too. Grade them; their nests come back disabled.
- **Speed changes:** Resolve works on every clip at 100%. On import, Orbit re-encodes each speed-changed (or
  reversed) graded clip with ffmpeg so it is exactly as long as the clip on the timeline, then puts that on top of
  the original in the nest. The re-encoded copy is ProRes (`..._x160_96f.mov` next to the graded file) and is reused
  if nothing changed. A clip whose speed changes during the clip (a ramp) gets its average speed, and the log
  warns. Reversed clips are limited to 900 frames; longer ones need the speed set by hand.
- **Transitions** are not re-added to the nests. Add them again afterwards.
- **Effects** are re-applied using undocumented Premiere scripting. Check masks, curves and third-party effects.
- **Nests, multicam and merged clips** are included but are the least tested.
- **J and L cuts:** audio that does not start with its picture stays on the timeline unchanged.
- **Black video and loose audio** are not sent. Premiere keeps them where they are.
- **Video tab (Resolve)** fine-tunes the export. The presets stay, and every option starts on **Auto**, which does
  what Orbit always did. You can set resolution, frame rate (Auto or Custom), quality or bitrate, encoding profile,
  multi-pass, network optimization, alpha, and color and gamma tags. If Resolve refuses an option, that clip still renders and
  the log says which value it ignored.
- **23.976 and other non-whole frame rates:** a 1 second gap is 24 frames at 23.976. Orbit snaps every
  nest position to whole frames, so clips do not land a frame off.
- **Still images** are graded and exported too, as ProRes 4444 so transparent areas stay transparent.
- **If one clip fails to export,** the others still render. The log ends with a `NOT EXPORTED` list, and Orbit
  stops only after three failures in a row.
- **If Resolve refuses a render setting** (an odd frame size), Orbit falls back and logs a `CHECK SIZE` line.
  If it refuses the frame rate, that clip is not rendered. Look at the clips the log names.
- **Choppy or wrong-length clips:** a graded file whose frame rate is not the timeline's (for example 29.97 on a
  23.976 timeline) plays unevenly. Orbit renders at the timeline rate and checks every file. A file with the wrong
  frame count or rate is deleted and the export stops, with the reason in the log. Leave Frame rate on Auto.
- **Left out:** titles, graphics, color mattes and adjustment layers. The log lists each one.
- **New grade versions:** import again from your original timeline; clips already nested are skipped.
- Keep the small `.orbit.json` file beside each graded clip. Premiere reads it.

## Known issues
- **Premiere can freeze partway through a long import** (seen after about 38 of 81 nests on a 4K timeline). Orbit now
  pauses between nests, saves the project every 10 nests, and writes every step to `orbit_log.txt`, so a freeze names
  its step. The cause is still being tracked down. If it happens, send the log.
- Orbit is Windows only for now.

## Troubleshooting
| Problem | Try |
|---|---|
| Orbit is missing from Premiere's Extensions menu | Run the installer again, then restart Premiere |
| Orbit is missing from Resolve's Scripts menu | Check you have Resolve Studio and 64-bit Python 3 |
| `ffmpeg not found` | Enter the full path to `ffmpeg.exe` in Premiere's settings and press **Test** |
| `No clips matched` | Export again from Premiere and import the new XML |
| `This clip list was made by an older Orbit` | Export the timeline again from Premiere, then Import XML, Relayer and export from Resolve |
| Errors that say `STOPPED` or `FAILED` | The message names the step, clip, file and settings. Copy all of it into a GitHub issue |
| A panel closes or Premiere stops responding | Send `%APPDATA%\orbit\orbit_log.txt`. Both panels add to this one file and never clear it. Each time a panel opens, and each action, gets a marker line (`[Premiere]` or `[Resolve]`) |
| `CHECK`, `FAILED` or `NOT EXPORTED` in the Resolve log | Check the clips it names. Anything that says `STOPPED`: copy the message into a GitHub issue |
| Premiere stops responding partway through **Import** | Known issue (see above). Force-close Premiere, delete the half-made `_COLOR` copy, and import again |
| **Export Selected Clips** says there is no In/Out range | Press **I** and **O** on the timeline around the clips, then try again |
| The Resolve panel still behaves like the old version after an update | Close and reopen Resolve. It keeps the old script loaded until it restarts |

## What's in this repo
| Path | Contents |
|---|---|
| `premiere/com.orbit.panel/` | Premiere panel (HTML, JavaScript and ExtendScript) |
| `resolve/Orbit.py` | Resolve panel (Python) |
| `tests/` | Automatic checks (`python3 tests/test_xmlclean.py`, `node tests/test_bake.js` and so on) |
| `assets/` | Logo files and the scripts that draw them |
| `install_windows.bat` | Installer (Windows) |
| `PROGRESS.md` | Development notes |

The logo is a ship flying a figure eight around two planets, one for each app. The planets are original artwork.
The "Orbit." title uses the [Outfit](https://fonts.google.com/specimen/Outfit) typeface (SIL Open Font License).
