# ALPHA PREVIEW - EXPECT LARGE ERRORS

<p align="center"><img src="assets/orbit-logo-title.png" alt="Orbit." width="360"></p>

# Orbit

**Edit in Adobe Premiere Pro, color grade in DaVinci Resolve, and get the color back into your edit without rebuilding it by hand.**

Orbit is two panels: one inside Premiere and one inside Resolve. They pass your cut back and forth.

> **Status: working beta.** The full trip, from Premiere to Resolve and back, has been run on a real project.
> Expect rough edges, and work on a copy of your project.

## Why it exists
Premiere is where many people edit. Resolve is where many people color. Moving a finished cut between them
usually means exporting a file, fixing what did not survive, rendering shots one by one and lining them up
again. Orbit automates those steps.

## How it works
1. **Premiere: Export timeline XML.** Orbit writes an XML file (a text description of your timeline) with the
   cuts and speed changes, and without effects, transforms, transitions or adjustment layers.
2. **Resolve: press Import XML** and pick the file. Orbit creates the timeline.
3. **Resolve: press Relayer.** On a copy of the timeline, Orbit adds "handles": about a second of extra footage
   before and after each clip. A clip stays on its track where it fits. Otherwise it moves to a neighboring
   track, and Orbit adds a new track only when none has room. Audio follows its picture.
4. **Grade** each shot, including disabled ones.
5. **Resolve: Export graded clips.** Every clip is rendered on its own, with its own audio at 32-bit float.
6. **Premiere: Import** the whole timeline or just selected clips. Each original is replaced by a *nest*
   (a timeline inside a clip) named `NEST_<clip>`, placed in a `NESTS` bin with the original's label color and
   effects. Inside, the original is switched off and the graded file plays on the track above it.

Where a file has too little footage for a full handle, Premiere can create the missing part by playing
the start or end of the shot in reverse. This is optional (see **Reverse out of bounds handles** below).

## What you need
- Windows 10 or 11
- Adobe Premiere Pro 26
- DaVinci Resolve **Studio** 21.2 or newer (the free version will not run the panel)
- [Python 3](https://www.python.org/downloads/) (64-bit), used by Resolve
- [ffmpeg](https://ffmpeg.org/), used to make reversed handles: `winget install ffmpeg`
- [Git](https://git-scm.com/download/win), if you want to update with one command

## Install
```
git clone https://github.com/impzu/ColorsRoundtrip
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
| Buffer | both | Handle length in seconds (default 1). **Must match in both apps.** |
| XML folder | Premiere, per project | Where the XML and clip list go |
| Video folder | Premiere, per project | Where graded clips go. Resolve renders to the same place |
| Reverse out of bounds handles | Premiere (Main tab) | Fill missing handle footage with reversed frames (on by default) |
| ffmpeg | Premiere | Full path, if it is not found automatically |
| Bin for nests | Premiere | Default `NESTS` |
| File name | Resolve | Default `COLOR_{name}_v{version}`; also `{timeline}` and `{date}` |
| Export preset | Resolve | See below |
| Theme color | both | Accent color of the panel. Violet is the default |

Leave the folder boxes empty to use the defaults. Orbit makes an `orbit` folder next to your Premiere project file:

```
H:\FilmName\Adobe\
  filmname.prproj
  orbit\
    orbit_project.json       this project's folder settings
    xml\                     XML and clip list
    graded\                  graded clips and reversed handles
```

`orbit_project.json` is made the first time you export or save settings. The XML and Video folder boxes in
Premiere's Settings tab belong to the open project and are saved in this file, so each project keeps its own.
Folders inside `orbit` are stored relative to it, so you can move the whole project. Edit the boxes in
Premiere rather than the file.

If the project has never been saved, Orbit uses `%APPDATA%\Orbit\projects\<project name>\` until it is.
Other settings (buffer, theme and so on) stay in `%APPDATA%\Orbit\` (`orbit_premiere.json`, `orbit_resolve.json`).

`%APPDATA%\Orbit\last_export.json` remembers where the last export went: `xml` (written when Premiere exports)
and `graded` (written when Resolve exports). Resolve's **Import XML** dialog opens in the `xml` folder, and
Premiere's import buttons use both folders first, falling back to the open project's own. The log shows
which folders were used.

Resolve reads the clip list from beside the XML you import, and renders into the video folder Premiere recorded in it. The Video folder box in Resolve's own Settings overrides this. Resolve then renders into a `GRADED` folder inside
it, so point Premiere's video folder at that `GRADED` folder.

## Export presets
- **Original** tries to match each source file's format. It stops if that would lose quality
  (for example 10-bit H.264). It is still a re-encode. MP4 sources are saved as `.mov` so audio can be 32-bit float.
- **QuickTime/H.264** makes smaller files.
- **ProRes 422 HQ** makes large files and is the safest choice for keeping the grade as you see it.

Raw footage (such as `.braw`) and nested clips always export as ProRes 422 HQ under *Original*.
Still images always export as ProRes 4444.

## First test
If you are trying Orbit for the first time, use a copy of a project with about five clips: one plain, one with scale/position and color effects,
one at 200% speed, one starting on the first frame of its file, and two cut from the same file.
Go through all the steps **without grading**. Put the original over the result with the Difference blend
mode: the picture should be black.

## Good to know
- **Reverse out of bounds handles** (Main tab, step 3) fills missing handle footage with reversed frames. Turn it
  off and those handles stay empty, so the nest still covers exactly the original clip.
- **Import whole timeline** works on a copy named `<timeline>_COLOR_v1`, then `_v2` and so on each time you run it.
  Running it from a `_COLOR` copy still counts from the original name, so names never stack.
- **Inside each nest,** the original clip is switched off (video and audio); only the graded `COLOR_` clip plays.
- **Disabled clips** are sent too. Grade them; their nests come back disabled.
- **Speed changes are not applied by the Import XML button.** Resolve's script import ignores them. The log
  names the affected clips. For those timelines, try **File > Import > Timeline** instead, or set the speeds
  by hand, before pressing Relayer.
- **Transitions** are not re-added to the nests. Add them again afterwards.
- **Effects** are re-applied using undocumented Premiere scripting. Check masks, curves and third-party effects.
- **Nests, multicam and merged clips** are included but are the least tested.
- **J and L cuts:** audio that does not start with its picture stays on the timeline unchanged.
- **Black video** is sent as a black file Orbit makes with ffmpeg. It is not graded, and Premiere keeps your original.
- **Stereo audio:** Premiere's XML makes Resolve show each stereo clip twice, on two mono tracks. **Import XML**
  rejoins them into one stereo clip and says how many.
- **Video and Audio tabs (Resolve)** fine-tune the export. The presets stay, and every option starts on **Auto**,
  which does what Orbit always did. You can set resolution, frame rate, quality or bitrate, encoding profile,
  multi-pass, network optimization, alpha, color and gamma tags, and the audio codec, bit depth and sample rate.
  If Resolve refuses an option, that clip still renders and the log says which value it ignored.
- **23.976 and other non-whole frame rates:** a 1 second buffer is 24 frames at 23.976. Premiere now snaps every
  nest position to whole frames, so clips no longer land a frame off.
- **Still images** are graded and exported too, as ProRes 4444 so transparent areas stay transparent.
- **If one clip fails to export,** the others still render. The log ends with a `NOT EXPORTED` list, and Orbit
  stops only after three failures in a row.
- **If Resolve refuses a render setting** (an odd frame size, or 32-bit audio), Orbit falls back and logs a
  `CHECK SIZE` or `CHECK AUDIO` line. Look at those clips.
- **Left out:** titles, graphics, color mattes and adjustment layers. The log lists each one.
- **New grade versions:** import again from your original timeline; clips already nested are skipped.
- Keep the small `.orbit.json` file beside each graded clip. Premiere reads it.

## Troubleshooting
| Problem | Try |
|---|---|
| Orbit is missing from Premiere's Extensions menu | Run the installer again, then restart Premiere |
| Orbit is missing from Resolve's Scripts menu | Check you have Resolve Studio and 64-bit Python 3 |
| `ffmpeg not found` | Enter the full path to `ffmpeg.exe` in Premiere's settings and press **Test** |
| `No clips matched` | Export again from Premiere and import the new XML |
| The Resolve panel closes by itself | Send `%APPDATA%\Orbit\orbit_log.txt`, which keeps everything the panel logged |
| `CHECK`, `FAILED` or `NOT EXPORTED` in the Resolve log | Check the clips it names. Send the log if it keeps happening |
| Anything that says `STOPPED` | Copy the message from the log into a GitHub issue |

## What's in this repo
| Path | Contents |
|---|---|
| `premiere/com.orbit.panel/` | Premiere panel (HTML, JavaScript and ExtendScript) |
| `resolve/Orbit.py` | Resolve panel (Python) |
| `assets/` | Logo files and the scripts that draw them |
| `install_windows.bat` | Installer (Windows) |
| `PROGRESS.md` | Development notes |

The logo is a ship flying a figure eight around two planets, one for each app. The planets are original artwork.
The "Orbit." title uses the [Outfit](https://fonts.google.com/specimen/Outfit) typeface (SIL Open Font License).
