# Orbit.
![Orbit logo](assets/orbit-logo.png)

Color roundtrip between Premiere Pro and DaVinci Resolve (early build, Resolve side not yet tested)

## Get updates
`git clone https://github.com/impzu/ColorsRoundtrip` once, then `git pull` after each fix.
Run the installer again after every pull.

## Install
Needs: Windows, Premiere 26, DaVinci Resolve **Studio 21.2 or newer**, Python 3 (64-bit), ffmpeg.
- Windows: right-click `install_windows.bat` > Run as administrator. ffmpeg: `winget install ffmpeg`.
- Premiere: Window > Extensions > Orbit.
- Resolve: Workspace > Scripts > Utility > Orbit.

## Settings
Saved in `%APPDATA%\Orbit` as `orbit_premiere.json` and `orbit_resolve.json`.
With the folder boxes blank, files go to `%APPDATA%\Orbit\projects\<Premiere project>\xml` and `\graded`.
Both panels need the same **buffer**. In Premiere, if ffmpeg is not found, enter its full path.

## Use
1. Premiere: Export timeline XML.
2. Resolve: File > Import > Timeline, pick `*_for_resolve.xml`.
3. Resolve: **Relayer**. It works on a duplicate timeline. Grade that one.
4. Resolve: **Export graded clips**.
5. Premiere: Import whole timeline (makes a `_COLOR` copy) or selected clips (edits the open timeline; the project is saved first).

## First test (do this before a real project)
Use a copy of a project with about 5 clips: one plain, one with scale/position and Lumetri,
one at 200% speed, one starting at the very first frame of its file, and two cut from the same file.
Run it with **no grade**. Then put the original over the result with the Difference blend mode: it should be black.
Send me any `STOPPED:` message or warning from either panel's log.

## Know before you rely on it
- **Speed changes:** check retimed clips right after importing into Resolve. Resolve's XML import can put them
  on the wrong source frames. Relayer lists them.
- **Export presets:** `Original` stops on 10-bit H.264 (FX30 XAVC S). Use `ProRes 422 HQ` there.
  ProRes is the safest choice for an identical look with any camera. `Original` still re-encodes.
- **32-bit float audio:** MP4 cannot hold it, so MP4 sources export as .mov. Check one file's audio format.
- **Transitions** on the original clips are not re-added to the nests. Add them back afterwards; the handles are there.
- **Effects:** re-adding filters uses Premiere's undocumented scripting (QE). Check Lumetri curves, masks and
  third-party effects by eye; scripts often cannot copy those.
- **Track layout:** inside a nest the graded clip sits one track above the original.
- **Mixed frame rates:** graded clips are rendered at the timeline's frame rate.
- **Reversed handles:** made by Premiere's panel with ffmpeg (ProRes, silent). The "missing handle" note is a
  `.crt.json` file beside each graded clip. Keep those files.
- **J and L cuts:** audio that doesn't start with its picture is left on the timeline as it is, not replaced.
- **New grade versions:** import again from your original timeline. Clips already nested are skipped.
- **Skipped:** titles, graphics, color mattes and adjustment layers. The log names each one and why.
- **Disabled clips** go to Resolve disabled. Grade them anyway; their nests come back disabled.
- **Nests, multicam and merged clips** are included, matched by name, and are the least tested part.
- **Raw footage** (such as .braw) exports as ProRes 422 HQ, even with `Original` selected.
