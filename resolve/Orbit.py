"""Orbit - DaVinci Resolve Studio panel (Relayer + per-clip export).
Run from Workspace > Scripts > Utility > Orbit.
"""
import datetime, json, os, re, time
from xml.etree import ElementTree

HOME = os.path.join(os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming"), "orbit")
PROJECTS = os.path.join(HOME, "projects")
CONFIG = os.path.join(HOME, "orbit_resolve.json")
MARK = "orbit:"  # prefix of the marker data that identifies a relayered clip
VERSION = "0.4"
# Every choice here starts on "Auto", which keeps what Orbit did before these options existed.
EXPORT_DEFAULTS = {"resolution": "Match source", "customSize": "", "frameRate": "Auto", "customRate": "",
                   "quality": "Auto", "bitrate": "", "profile": "Auto", "multipass": False, "network": False,
                   "alpha": "Auto", "colorSpace": "", "gamma": "",
                   "exportAudio": True, "audioCodec": "Auto", "bitDepth": "Auto", "sampleRate": "Match source"}
VIDEO_OPTIONS = [  # (key, label, choices or None for a text box, hint)
    ("resolution", "Resolution", ["Match source", "Match timeline", "Custom"], ""),
    ("customSize", "Custom size", None, "width x height, such as 3840x2160. Used when Resolution is Custom."),
    ("frameRate", "Frame rate", ["Auto", "Match source", "Custom"], "Auto renders at the timeline rate, so every frame lines up with Premiere. Other choices change the frame count."),
    ("customRate", "Custom frame rate", None, "such as 23.976 or 24. Used when Frame rate is Custom."),
    ("quality", "Quality", ["Auto", "Least", "Low", "Medium", "High", "Best", "Bitrate"], "Auto follows the preset."),
    ("bitrate", "Bitrate (kbps)", None, "Used when Quality is Bitrate. H.264 and H.265 only."),
    ("profile", "Encoding profile", ["Auto", "Main", "Main10", "High"], "H.264 and H.265 only."),
    ("multipass", "Multi-pass encode", True, "H.264 only."),
    ("network", "Network optimization", True, "MP4 and QuickTime only."),
    ("alpha", "Alpha channel", ["Auto", "Always", "Never"], "Auto uses it for still images only."),
    ("colorSpace", "Color space tag", None, "Blank leaves it alone. Example: Same as Project"),
    ("gamma", "Gamma tag", None, "Blank leaves it alone. Example: Same as Project"),
]
AUDIO_OPTIONS = [
    ("exportAudio", "Export audio", True, "Turn off for picture-only files."),
    ("audioCodec", "Audio codec", ["Auto", "lpcm", "aac"], "Auto is uncompressed PCM."),
    ("bitDepth", "Bit depth", ["Auto", "16", "24", "32"], "Auto is 32-bit float, and 24-bit if Resolve refuses it."),
    ("sampleRate", "Sample rate (Hz)", ["Match source", "44100", "48000", "96000"], ""),
]
DEFAULTS = {"version": 2, "buffer": "1.0", "gap": "1.0", "video": "", "imports": {}, "export": dict(EXPORT_DEFAULTS),
            "template": "COLOR_{name}_v{version}", "preset": "Original", "theme": "#7b8cff"}
RAW = ("braw", "r3d", "ari", "arx", "crm", "nev")
STILLS = ("png", "jpg", "jpeg", "gif", "tif", "tiff", "psd", "bmp", "webp", "heic")
PRESETS = ["Original", "QuickTime/H.264", "ProRes 422 HQ"]


def load_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        return dict(DEFAULTS)
    # Folder choices from before settings were versioned are reset to the defaults.
    current = saved.get("version") == DEFAULTS["version"]
    keep = DEFAULTS if current else ("buffer", "gap", "template", "preset", "theme")
    cfg = dict(DEFAULTS, **{k: saved[k] for k in keep if k in saved})
    cfg["export"] = dict(EXPORT_DEFAULTS, **(saved.get("export") or {}))
    return cfg


def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def find_manifest(cfg, timeline_name):
    """The clip list Premiere wrote for this timeline."""
    wanted = re.sub(r"_relayered_\d{6}$", "", timeline_name)
    imported = cfg.get("imports", {}).get(wanted, "")
    if os.path.isfile(imported):
        return imported
    found = []
    if os.path.isdir(PROJECTS):
        for p in os.listdir(PROJECTS):
            xml = os.path.join(PROJECTS, p, "xml")
            found.append(os.path.join(xml, "orbit_clips.json"))   # older exports kept it here
            if os.path.isdir(xml):
                found += [os.path.join(xml, e, "orbit_clips.json") for e in os.listdir(xml)]
    found = [p for p in found if os.path.isfile(p)]
    if not found:
        raise RuntimeError("No clip list found. Use Import XML, and pick the XML that Premiere exported.")
    same = [p for p in found if load_json(p).get("timeline") == wanted]
    return max(same or found, key=os.path.getmtime)


LAST_EXPORT = os.path.join(HOME, "last_export.json")


def read_last():
    """last_export.json remembers where the last export went. Premiere writes xml, Resolve writes graded."""
    return load_json(LAST_EXPORT) or {}


def write_last(**patch):
    data = dict({"version": 1, "xml": "", "graded": ""}, **read_last())
    data.update(patch)
    data["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    os.makedirs(HOME, exist_ok=True)
    with open(LAST_EXPORT, "w") as f:
        json.dump(data, f, indent=2)


def read_manifest(path):
    data = load_json(path)
    if not data:
        raise RuntimeError("Cannot read %s. Export from Premiere again." % path)
    return data


def graded_folder(cfg, manifest_path):
    if cfg["video"]:
        return os.path.join(cfg["video"], "GRADED")
    recorded = (load_json(manifest_path) or {}).get("gradedFolder")  # written by Premiere from orbit_project.json
    if recorded:
        return recorded
    folder = os.path.dirname(manifest_path)
    if os.path.basename(folder).lower() == "xml":  # <project>\orbit\xml, with graded beside it
        return os.path.join(os.path.dirname(folder), "graded")
    return os.path.join(folder, "GRADED")  # Premiere was given its own XML folder


def timeline_rate(tl):
    """The timeline's frame rate as Resolve writes it (23.976, 24, 29.97 ...)."""
    return float(str(tl.GetSetting("timelineFrameRate")).split()[0])


def timeline_fps(tl):
    raw = float(str(tl.GetSetting("timelineFrameRate")).split()[0])
    for exact in (24000 / 1001, 30000 / 1001, 60000 / 1001, 120000 / 1001):
        if abs(raw - exact) < 0.01:
            return exact
    return raw


def items(tl, kind):
    for i in range(1, tl.GetTrackCount(kind) + 1):
        for it in tl.GetItemListInTrack(kind, i) or []:
            yield i, it


def media_path(item):
    mpi = item.GetMediaPoolItem()
    return mpi.GetClipProperty("File Path") if mpi else ""


def base(path):
    return re.split(r"[\\/]", path or "")[-1].lower()


def item_key(item):
    """File name, or the clip name for nests and multicam (which have no file)."""
    return base(media_path(item)) or item.GetName().lower()


def pair_audio(videos, audios):
    """Give each audio item to exactly one video item with the same source and start."""
    groups, partners = {}, {}
    for _, v in videos:
        groups.setdefault((item_key(v), v.GetStart()), []).append(v)
    for (key, start), vids in groups.items():
        same = [a for _, a in audios if item_key(a) == key and a.GetStart() == start]
        size = len(same) // len(vids)
        for n, v in enumerate(vids):
            end = len(same) if n == len(vids) - 1 else (n + 1) * size
            partners[v.GetUniqueId()] = same[n * size:end]
    return partners


def clip_id(item):
    for m in (item.GetMarkers() or {}).values():
        data = m.get("customData", "")
        if data.startswith(MARK):
            return json.loads(data[len(MARK):])
    return None


def match_clip(manifest, item, origin, used):
    """The manifest clip that this item is: same source, and at the place Premiere's XML put it."""
    name = item_key(item)
    pos = int(item.GetStart()) - origin
    best = None
    for c in manifest["clips"]:
        wanted = c["name"].lower() if c.get("compound") else base(c["path"])
        if c["id"] in used or wanted != name or abs(c["flatStart"] - pos) > 1:
            continue
        if best is None or abs(c["flatStart"] - pos) < abs(best["flatStart"] - pos):
            best = c
    return best


def flat_layout(clips, origin, gap):
    """Put every clip end to end on one track, with `gap` frames between them.

    clips: [(key, head, body, tail)] in play order, in frames. Head and tail are the handles the clip really
    gets. Returns {key: frame where the clip's own picture starts}, so its head begins right after the gap."""
    cursor, out = origin, {}
    for key, head, body, tail in clips:
        out[key] = cursor + head
        cursor += head + body + tail + gap
    return out


def extend(item, side, frames):
    """Extend one edge by up to `frames` using only real media. Returns frames gained."""
    get = item.GetLeftOffset if side == "left" else item.GetRightOffset
    setter = item.SetLeftOffset if side == "left" else item.SetRightOffset
    current = int(get())
    want = min(int(frames), max(current, 0))
    if want <= 0:
        return 0
    before = item.GetDuration()
    ok = setter(float(current - want), False, False)
    gained = int(round(item.GetDuration() - before))
    if not ok or gained != want:
        setter(float(current), False, False)
        raise RuntimeError("Resolve did not trim '%s' as expected (wanted +%d, got %+d). "
                           "Delete the _relayered timeline and report this." % (item.GetName(), want, gained))
    return gained


STATE = {}


STEP_LOG = {"log": None, "last": ""}


def step(**now):
    """Remember what Orbit is doing, so a stop can say where it was. Each new step is also written to the log."""
    STATE.update(now)
    text = now.get("step")
    if text and STEP_LOG["log"] and text != STEP_LOG["last"]:
        STEP_LOG["last"] = text
        STEP_LOG["log"]("... " + text)


def timed(name, action, log):
    """Run an action with Started and Finished (or Stopped) lines and the time it took."""
    began = time.time()
    write_log("-" * 20 + " " + name + " " + "-" * 20)   # a marker in orbit_log.txt for each action
    STEP_LOG["log"], STEP_LOG["last"] = log, ""
    log("Started: %s at %s" % (name, time.strftime("%H:%M:%S")))
    ok = False
    try:
        action()
        ok = True
    finally:
        took = time.time() - began
        text = "%.1fs" % took if took < 90 else "%dm %ds" % (took // 60, took % 60)
        log("%s: %s at %s (took %s)" % ("Finished" if ok else "Stopped", name, time.strftime("%H:%M:%S"), text))
        STEP_LOG["log"] = None


def describe(exc, resolve=None, cfg=None):
    """Everything needed to understand a stop without asking: the step, the clip, the settings and where in the
    code it happened."""
    import traceback
    lines = ["%s: %s" % (type(exc).__name__, exc)]
    for key in ("action", "step", "timeline", "clip", "file", "frames", "preset", "detail"):
        if STATE.get(key) not in (None, ""):
            lines.append("  %s: %s" % (key, STATE[key]))
    if cfg:
        lines.append("  settings: buffer %ss, gap %ss, preset %s, video folder %s"
                     % (cfg.get("buffer"), cfg.get("gap"), cfg.get("preset"), cfg.get("video") or "(default)"))
    try:
        lines.append("  Resolve %s, Orbit %s" % (resolve.GetVersionString(), VERSION))
    except Exception:
        lines.append("  Orbit %s" % VERSION)
    tail = traceback.extract_tb(exc.__traceback__)[-3:] if exc.__traceback__ else []
    for frame in tail:
        lines.append("  at %s line %d, %s" % (os.path.basename(frame.filename), frame.lineno, frame.name))
    return "\n".join(lines)


def remove_empty_tracks(tl):
    """Drop tracks with nothing on them, keeping at least one of each kind, so the timeline ends up flat."""
    removed = 0
    for kind in ("video", "audio"):
        for t in range(tl.GetTrackCount(kind), 0, -1):
            if tl.GetTrackCount(kind) > 1 and not (tl.GetItemListInTrack(kind, t) or []):
                removed += bool(tl.DeleteTrack(kind, t))
    return removed


def relayer(resolve, cfg, log):
    step(action="Relayer", step="checking the timeline", clip="", file="", frames="", preset="", detail="")
    project = resolve.GetProjectManager().GetCurrentProject()
    source = project.GetCurrentTimeline()
    if not source:
        raise RuntimeError("Open the imported timeline first.")
    step(timeline=source.GetName())
    for method in ("SetPosition", "SetLeftOffset", "SetRightOffset"):
        probe = next((it for _, it in items(source, "video")), None)
        if probe is None or not callable(getattr(probe, method, None)):
            raise RuntimeError("Relayer needs clips on the timeline and DaVinci Resolve Studio 21.1.2 or newer.")
    if any(clip_id(it) for _, it in items(source, "video")):
        raise RuntimeError("This timeline is already relayered.")

    manifest_path = find_manifest(cfg, source.GetName())
    manifest = read_manifest(manifest_path)
    log("Using %s" % manifest_path)
    if any("flatStart" not in c for c in manifest["clips"]):
        raise RuntimeError("This clip list was made by an older Orbit. Export from Premiere again, then Import XML.")
    fps = timeline_fps(source)
    h = int(round(float(cfg["buffer"]) * fps))
    gap = int(round(float(cfg.get("gap", "1.0")) * fps))
    step(step="copying the timeline")
    tl = source.DuplicateTimeline("%s_relayered_%s" % (source.GetName(), datetime.datetime.now().strftime("%H%M%S")))
    if not tl or not project.SetCurrentTimeline(tl):
        raise RuntimeError("Could not duplicate the timeline.")
    origin = tl.GetStartFrame()

    step(step="matching clips to the Premiere export")
    videos = list(items(tl, "video"))
    audios = list(items(tl, "audio"))
    matched, used, unmatched = [], set(), []
    for track, it in videos:
        c = match_clip(manifest, it, origin, used)
        if c:
            used.add(c["id"])
            matched.append((it, c))
        else:
            unmatched.append(it)
    if not matched:
        raise RuntimeError("No clips matched orbit_clips.json. Is this the XML from the latest Premiere export? "
                           "The timeline has %d video clips and the clip list has %d." % (len(videos), len(manifest["clips"])))
    for it, c in matched:
        it.SetClipEnabled(True)  # everything is switched on in Resolve; the old state travels in the clip list

    partners = pair_audio([(t, it) for t, it in videos if any(it is m for m, _ in matched)], audios)
    mine = {a.GetUniqueId() for lst in partners.values() for a in lst}
    stray = unmatched + [a for _, a in audios if a.GetUniqueId() not in mine]
    if stray:
        step(step="removing clips that do not belong to a Premiere clip")
        if not tl.DeleteClips(stray):
            raise RuntimeError("Resolve could not remove %d clips that are not in the Premiere export (%s)."
                               % (len(stray), ", ".join(sorted({x.GetName() for x in stray})[:6])))
        log("Removed %d clips that are not part of the Premiere export (%d video, %d audio)."
            % (len(stray), len(unmatched), len(stray) - len(unmatched)))

    # How far each clip will really grow, limited by the media it has.
    def room(item, head, tail):
        return (min(head, max(int(item.GetLeftOffset()), 0)), min(tail, max(int(item.GetRightOffset()), 0)))

    pads = {}
    for it, _ in matched:
        head, tail = pads[it.GetUniqueId()] = room(it, h, h)
        for a in partners[it.GetUniqueId()]:
            pads[a.GetUniqueId()] = room(a, head, tail)

    ordered = sorted(matched, key=lambda m: (m[1]["flatStart"], m[1]["label"]))
    layout = flat_layout([(c["id"], pads[it.GetUniqueId()][0], int(it.GetDuration()), pads[it.GetUniqueId()][1])
                          for it, c in ordered], origin, gap)

    # Audio goes on the first track of its own kind (mono or stereo), and on more of them only if a clip has
    # more than one audio piece (a stereo pair that would not join).
    track_kind = {t: tl.GetTrackSubType("audio", t) or "stereo" for t in range(1, tl.GetTrackCount("audio") + 1)}
    wanted = {}
    for it, c in matched:
        count = {}
        for a in partners[it.GetUniqueId()]:
            kind = track_kind[next(t for t, x in audios if x.GetUniqueId() == a.GetUniqueId())]
            count[kind] = count.get(kind, 0) + 1
        for kind, n in count.items():
            wanted[kind] = max(wanted.get(kind, 0), n)
    step(step="adding audio tracks")
    for kind, n in wanted.items():
        while sum(1 for k in track_kind.values() if k == kind) < n:
            if not tl.AddTrack("audio", kind):
                raise RuntimeError("Could not add a %s audio track." % kind)
            track_kind[tl.GetTrackCount("audio")] = kind
    lanes = {kind: sorted(t for t, k in track_kind.items() if k == kind) for kind in wanted}

    targets = []   # (item, track, start frame)
    audio_track = {a.GetUniqueId(): t for t, a in audios}
    for it, c in matched:
        targets.append((it, 1, layout[c["id"]]))
        taken = {}
        for a in sorted(partners[it.GetUniqueId()], key=lambda x: audio_track[x.GetUniqueId()]):
            kind = track_kind[audio_track[a.GetUniqueId()]]
            n = taken[kind] = taken.get(kind, -1) + 1
            targets.append((a, lanes[kind][n], layout[c["id"]]))

    def move(item, track, start):
        if not item.SetPosition({"trackIndex": track, "startFrame": float(start)}, False):
            raise RuntimeError("Resolve could not move '%s' to track %d, frame %d." % (item.GetName(), track, start))

    # Two passes, so a clip never lands on one that has not moved yet: first park every clip
    # end to end past the end of the timeline, then bring each one to its place.
    step(step="moving clips onto one track")
    park = max(int(it.GetEnd()) for it, _, _ in targets) + 2 * h + gap
    home = {it.GetUniqueId(): (audio_track.get(it.GetUniqueId()) or next(t for t, v in videos if v is it)) for it, _, _ in targets}
    for it, _, _ in targets:
        move(it, home[it.GetUniqueId()], park)
        park += int(it.GetDuration()) + 1
    for it, track, start in targets:
        step(clip=it.GetName(), frames="%d on track %d" % (start, track))
        move(it, track, start)

    short = []
    for it, c in ordered:
        step(step="extending into the handles", clip=c["label"])
        head, tail = extend(it, "left", h), extend(it, "right", h)
        audio = partners[it.GetUniqueId()]
        for a in audio:
            a.SetClipEnabled(True)
            extend(a, "left", head)
            extend(a, "right", tail)
        data = {"id": c["id"], "head": head, "tail": tail, "handle": h, "audio": [a.GetUniqueId() for a in audio], "manifest": manifest_path}
        it.AddMarker(float(it.GetLeftOffset() + head), "Blue", "orbit", c["label"], 1.0, MARK + json.dumps(data))
        if head < h or tail < h:
            short.append("%s: missing %d head / %d tail frames" % (c["label"], h - head, h - tail))
    step(step="tidying tracks", clip="")
    remove_empty_tracks(tl)
    off = [c for _, c in ordered if c.get("disabled")]
    if off:
        log("Switched on here so you can grade them, and switched back off in Premiere: %s"
            % ", ".join("%s (%s)" % (c["label"], c["disabled"]) for c in off))
    for line in short:
        log("Premiere will fill with reversed frames - " + line)
    log("Relayered %d clips onto V1 and A1 in '%s', %.1fs apart. Grade this timeline."
        % (len(matched), tl.GetName(), gap / fps))


def next_version(folder, clip_key):
    n = 0
    for f in os.listdir(folder):
        if f.endswith(".orbit.json"):
            try:
                with open(os.path.join(folder, f), encoding="utf-8") as fh:
                    d = json.load(fh)
            except (OSError, ValueError):
                continue
            if d.get("id") == clip_key:
                n = max(n, d.get("version", 0))
    return n + 1


def file_name(template, label, version, timeline):
    out = template.replace("{name}", label).replace("{version}", "%02d" % version)
    out = out.replace("{timeline}", timeline).replace("{date}", datetime.date.today().isoformat())
    return re.sub(r'[<>:"/\\|?*]', "_", out)


def find_codec(project, fmt_ext, *words):
    for desc, codec in (project.GetRenderCodecs(fmt_ext) or {}).items():
        text = (desc + " " + codec).lower().replace(".", "")
        if all(w in text for w in words):
            return codec
    return None


def pick_format(project, preset, mpi):
    """Returns (format, codec, extension) or raises with a plain reason."""
    source = mpi.GetClipProperty("File Path")
    ext = os.path.splitext(source)[1].lower().lstrip(".")
    codec_text = str(mpi.GetClipProperty("Video Codec")).lower()
    depth = str(mpi.GetClipProperty("Bit Depth"))
    if preset == "ProRes 4444":
        fmt, codec, out = "mov", find_codec(project, "mov", "prores", "4444"), "mov"
    elif preset == "ProRes 422 HQ":
        fmt, codec, out = "mov", find_codec(project, "mov", "prores", "422", "hq"), "mov"
    elif preset == "QuickTime/H.264":
        fmt, codec, out = "mov", find_codec(project, "mov", "264"), "mov"
    else:
        # MP4 cannot hold 32-bit float PCM audio, so MP4 sources go in a QuickTime wrapper.
        out = "mov" if ext in ("mp4", "mov") else ext
        fmt = out
        if "265" in codec_text or "hevc" in codec_text:
            codec = find_codec(project, fmt, "265")
        elif "264" in codec_text or "avc" in codec_text:
            codec = find_codec(project, fmt, "264")
            if "10" in depth:
                raise RuntimeError("Source is 10-bit H.264 (%s). Resolve's H.264 encoder is normally 8-bit, so "
                                   "'Original' would lose quality. Choose ProRes 422 HQ." % base(source))
        elif "prores" in codec_text:
            tail = codec_text.split("prores", 1)[1].split()
            codec = find_codec(project, fmt, "prores", *tail)
        else:
            codec = None
    if not codec:
        raise RuntimeError("Resolve on this computer cannot encode preset '%s' for %s (codec: %s). "
                           "Choose ProRes 422 HQ." % (preset, base(source), codec_text))
    return fmt, codec, out


def default_video_folder(cfg, timeline_name, project_name):
    """The folder that would be used right now if the box were left empty."""
    blank = dict(cfg, video="")
    try:
        manifest = find_manifest(blank, timeline_name)
    except (RuntimeError, OSError):
        name = re.sub(r'[<>:"/\\|?*]', "_", project_name) or "<project name>"
        manifest = os.path.join(PROJECTS, name, "xml", "orbit_clips.json")
    return graded_folder(blank, manifest)


def stereo_sources(text):
    """File names Premiere had on stereo tracks. Its XML writes each of those tracks twice."""
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return set()
    names = {f.get("id"): f.findtext("name") for f in root.iter("file") if f.findtext("name")}
    found = set()
    for track in root.iter("track"):
        if track.get("premiereTrackType") == "Stereo":
            for f in track.iter("file"):
                name = names.get(f.get("id"))
                if name:
                    found.add(name.lower())
    # Newer Premiere exports mark a stereo clip that was split over two mono tracks on the clip itself.
    for clip in root.iter("clipitem"):
        if clip.get("premiereChannelType") == "stereo":
            f = clip.find("file")
            name = names.get(f.get("id")) if f is not None else None
            if name:
                found.add(name.lower())
    return found


def merge_stereo(project, tl, text, log):
    """Turn each pair of mono copies of a stereo clip back into one stereo clip."""
    wanted = stereo_sources(text)
    if not wanted:
        return
    pool, fps = project.GetMediaPool(), timeline_fps(tl)

    def key(item):
        return (media_path(item), int(item.GetStart()), int(item.GetDuration()), int(item.GetLeftOffset()))

    def contents(t):
        return list(tl.GetItemListInTrack("audio", t) or [])

    videos = [it for _, it in items(tl, "video")]
    merged, kept, emptied = 0, [], []
    track, last = 1, tl.GetTrackCount("audio")
    while track < last:
        if any(tl.GetTrackSubType("audio", t) != "mono" for t in (track, track + 1)):
            track += 1
            continue
        below = {key(i): i for i in contents(track + 1)}
        pairs = [(a, below[key(a)]) for a in contents(track)
                 if key(a) in below and base(media_path(a)) in wanted
                 and str(a.GetMediaPoolItem().GetClipProperty("Audio Ch")) == "2"]
        if not pairs:
            track += 1
            continue
        if not tl.AddTrack("audio", "stereo"):
            raise RuntimeError("Could not add a stereo track.")
        target = tl.GetTrackCount("audio")
        for a, b in pairs:
            path, start, duration, left = key(a)
            mpi = a.GetMediaPoolItem()
            try:
                rate = float(mpi.GetClipProperty("FPS")) / fps
            except (TypeError, ValueError):
                rate = 1.0
            if abs(rate - 1) < 0.001:
                rate = 1.0
            new = None
            for extra in (0, 1):  # some Resolve builds count the end frame as part of the clip
                added = pool.AppendToTimeline([{
                    "mediaPoolItem": mpi, "mediaType": 2, "trackIndex": target, "recordFrame": start,
                    "startFrame": int(round(left * rate)), "endFrame": int(round((left + duration) * rate)) - extra}])
                if not added:
                    continue
                if key(added[0]) == (path, start, duration, left):
                    new = added[0]
                    break
                tl.DeleteClips([added[0]])
            if not new:
                kept.append(base(path))
                continue
            if not (a.GetClipEnabled() and b.GetClipEnabled()):
                new.SetClipEnabled(False)
            tl.DeleteClips([a, b])
            partner = next((v for v in videos if media_path(v) == path and int(v.GetStart()) == start), None)
            if partner:
                tl.SetClipsLinked([partner, new], True)
            merged += 1
        emptied += [t for t in (track, track + 1, target) if not contents(t)]
        track += 2
    for t in sorted(emptied, reverse=True):
        tl.DeleteTrack("audio", t)
    if merged:
        log("Rejoined %d stereo clips that arrived as two mono copies." % merged)
    if kept:
        log("CHECK AUDIO: could not rejoin, so these are still on two mono tracks: %s" % ", ".join(sorted(set(kept))))


def duplicate_audio(tl):
    """Names of sources whose identical audio sits on the timeline more than once."""
    seen, twins = {}, set()
    for t, a in items(tl, "audio"):
        key = (media_path(a), int(a.GetStart()), int(a.GetDuration()), int(a.GetLeftOffset()), tl.GetTrackSubType("audio", t))
        if key in seen:
            twins.add(base(key[0]) or a.GetName())
        seen[key] = True
    return sorted(twins)


def import_xml(resolve, cfg, log, path):
    """Create a timeline from Premiere's XML and remember which clip list belongs to it."""
    step(action="Import XML", step="reading the XML", file=path, clip="", frames="", preset="", detail="")
    if not path.lower().endswith(".xml"):
        raise RuntimeError("Pick the .xml file that Premiere exported.")
    project = resolve.GetProjectManager().GetCurrentProject()
    if not project:
        raise RuntimeError("Open a Resolve project first.")
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    found = re.search(r"<sequence\b.*?<name>(.*?)</name>", text, re.S)
    if not found:
        raise RuntimeError("That file is not a timeline XML.")
    # Resolve takes the name from inside the file, and returns the old timeline if it already exists.
    taken = {project.GetTimelineByIndex(i).GetName() for i in range(1, project.GetTimelineCount() + 1)}
    original = found.group(1).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    name, n = original, 2
    while name in taken:
        name, n = "%s %d" % (original, n), n + 1
    source, temporary = path, None
    if name != original:
        escaped = name.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        source = temporary = path[:-4] + "_import.xml"
        with open(temporary, "w", encoding="utf-8") as f:
            f.write(text[:found.start(1)] + escaped + text[found.end(1):])
    try:
        timeline = project.GetMediaPool().ImportTimelineFromFile(source, {"importSourceClips": True})
    finally:
        if temporary:
            os.remove(temporary)
    if not timeline:
        raise RuntimeError("Resolve could not import that XML. Check that the footage is where Premiere had it.")
    project.SetCurrentTimeline(timeline)
    log("Created timeline '%s'." % timeline.GetName())
    step(step="rejoining stereo audio")
    try:
        merge_stereo(project, timeline, text, log)
    except Exception as exc:  # the import itself worked, so say so and carry on
        log("CHECK AUDIO: could not rejoin the stereo clips.\n" + describe(exc, resolve, cfg))
    step(step="checking the imported timeline")
    try:
        switched = 0
        for kind in ("video", "audio"):
            for _, it in items(timeline, kind):
                if not it.GetClipEnabled():
                    switched += bool(it.SetClipEnabled(True))
        if switched:
            log("Switched on %d clips that arrived off." % switched)
        twins = duplicate_audio(timeline)
        if twins:
            log("CHECK AUDIO: the same audio is on the timeline twice for: %s" % ", ".join(twins))
    except Exception as exc:
        log("CHECK: could not check the imported timeline.\n" + describe(exc, resolve, cfg))

    manifest = os.path.join(os.path.dirname(path), "orbit_clips.json")
    if not os.path.isfile(manifest):
        log("There is no orbit_clips.json beside that XML, so Relayer may not work. Export from Premiere again.")
        return
    cfg.setdefault("imports", {})
    cfg["imports"] = dict(cfg["imports"], **{timeline.GetName(): manifest})
    save_config(cfg)
    log("Next: press Relayer.")


def clear_log(resolve, cfg, log):
    """Empty orbit_log.txt. It is shared with the Premiere panel."""
    os.makedirs(HOME, exist_ok=True)
    open(os.path.join(HOME, "orbit_log.txt"), "w", encoding="utf-8").close()
    log("Log file cleared. It is shared with the Premiere panel.")


def write_log(msg):
    try:
        os.makedirs(HOME, exist_ok=True)
        with open(os.path.join(HOME, "orbit_log.txt"), "a", encoding="utf-8") as f:
            f.write("%s  [Resolve]  %s\n" % (datetime.datetime.now().isoformat(" ", "seconds"), msg))
    except OSError:
        pass


def show_in_media_pool(project, paths, notes, log):
    """Import the renders into a GRADED bin so the results are visible in Resolve."""
    pool = project.GetMediaPool()
    root, previous = pool.GetRootFolder(), pool.GetCurrentFolder()
    target = next((f for f in root.GetSubFolderList() if f.GetName() == "GRADED"), None) or pool.AddSubFolder(root, "GRADED")
    added = pool.ImportMedia(paths) if target and pool.SetCurrentFolder(target) else None
    if not added:
        log("The files are exported, but could not be added to the media pool.")
    for item in added or []:
        note = notes.get(base(item.GetClipProperty("File Path")))
        if note:
            item.SetMetadata({"Comments": note})
    pool.SetCurrentFolder(previous)
    return added or []


def check_render(item, frames, rate):
    """Compare the finished file with what the clip should be. Returns a list of problems."""
    problems = []
    try:
        got = int(float(str(item.GetClipProperty("Frames")).strip()))
        if got != frames:
            problems.append("has %d frames, expected %d" % (got, frames))
    except (TypeError, ValueError):
        problems.append("Resolve could not read its frame count")
    try:
        got_rate = float(str(item.GetClipProperty("FPS")).split()[0])
        if abs(got_rate - rate) > 0.01:
            problems.append("is %s fps, the timeline is %s fps" % (got_rate, rate))
    except (TypeError, ValueError, IndexError):
        problems.append("Resolve could not read its frame rate")
    return problems


class NoSource:
    """Stands in for clips that have no media pool item (some nests, multicams and generators)."""

    def GetClipProperty(self, key):
        return ""


def source_of(item):
    return item.GetMediaPoolItem() or NoSource()


def is_still(path):
    return base(path).rsplit(".", 1)[-1] in STILLS


def effective_preset(preset, mpi):
    """Raw footage and nests cannot be re-encoded as their own format."""
    path = mpi.GetClipProperty("File Path")
    if path and is_still(path):
        return "ProRes 4444"  # the one preset here that keeps a still's transparency
    if preset == "Original" and (not path or path.lower().rsplit(".", 1)[-1] in RAW):
        return "ProRes 422 HQ"
    return preset


def export_options(opts, mpi, tl, size, sound, picture, has_audio):
    """Apply the Video and Audio tab choices on top of what the preset chose. Returns the new
    (size, sound, picture, export_audio, chosen), where chosen lists the keys the user picked."""
    o = dict(EXPORT_DEFAULTS, **(opts or {}))
    chosen = set()

    def number(text, what):
        try:
            return float(str(text).replace(",", ".").strip())
        except ValueError:
            raise RuntimeError("%s must be a number, not '%s'." % (what, text))

    if o["resolution"] == "Match timeline":
        size = (int(tl.GetSetting("timelineResolutionWidth")), int(tl.GetSetting("timelineResolutionHeight")))
    elif o["resolution"] == "Custom":
        found = re.match(r"^\s*(\d+)\s*[xX*]\s*(\d+)\s*$", str(o["customSize"]))
        if not found:
            raise RuntimeError("Custom size must look like 3840x2160.")
        size = (int(found.group(1)), int(found.group(2)))
    if o["frameRate"] == "Auto":
        # Never leave it to Resolve: it keeps whatever rate the Deliver page used last (often the
        # source's 29.97), which resamples a 23.976 timeline and breaks the frame counts.
        picture["FrameRate"] = timeline_rate(tl)
    elif o["frameRate"] == "Match source":
        rate = str(mpi.GetClipProperty("FPS") or "").strip()
        if rate:
            picture["FrameRate"] = number(rate, "The source frame rate")
    elif o["frameRate"] == "Custom":
        picture["FrameRate"] = number(o["customRate"], "Custom frame rate")
    if "FrameRate" in picture and o["frameRate"] != "Auto":
        chosen.add("FrameRate")
    if o["quality"] == "Bitrate":
        picture["VideoQuality"] = int(number(o["bitrate"], "Bitrate"))
        chosen.add("VideoQuality")
    elif o["quality"] != "Auto":
        picture["VideoQuality"], _ = o["quality"], chosen.add("VideoQuality")
    for key, name in (("profile", "EncodingProfile"), ("colorSpace", "ColorSpaceTag"), ("gamma", "GammaTag")):
        value = str(o[key]).strip()
        if value and value != "Auto":
            picture[name] = value
            chosen.add(name)
    for key, name in (("multipass", "MultiPassEncode"), ("network", "NetworkOptimization")):
        if o[key]:
            picture[name] = True
            chosen.add(name)
    if o["alpha"] == "Always":
        picture.update({"ExportAlpha": True, "AlphaMode": 1})
        chosen.add("ExportAlpha")
    elif o["alpha"] == "Never":
        picture.pop("AlphaMode", None)
        picture["ExportAlpha"] = False

    export_audio = bool(o["exportAudio"]) and has_audio
    if export_audio:
        if o["audioCodec"] != "Auto":
            sound["AudioCodec"] = o["audioCodec"]
        if o["bitDepth"] != "Auto":
            sound["AudioBitDepth"] = int(o["bitDepth"])
        if o["sampleRate"] != "Match source":
            sound["AudioSampleRate"] = int(o["sampleRate"])
    else:
        sound = {}
    return size, sound, picture, export_audio, chosen


def apply_settings(project, tl, needed, size, audio, video, name, log, chosen=(), refused=None):
    """Set the render settings in groups, so one refused value does not lose the whole clip.

    Resolve only answers True or False, so grouping is also how we learn which value it refused."""
    put = project.SetRenderSettings
    if not put(needed):
        raise RuntimeError("Resolve rejected the basic render settings: %s" % needed)

    if size:
        width, height = size
        even = (width + width % 2, height + height % 2)
        if not (put({"FormatWidth": width, "FormatHeight": height})
                or put({"FormatWidth": even[0], "FormatHeight": even[1]})):
            # Set the timeline size outright, or the previous clip's size would carry over.
            try:
                full = {"FormatWidth": int(tl.GetSetting("timelineResolutionWidth")),
                        "FormatHeight": int(tl.GetSetting("timelineResolutionHeight"))}
                put(full)
            except (TypeError, ValueError):
                pass
            log("CHECK SIZE: %s could not render at %dx%d, so it used the timeline size." % (name, width, height))

    if audio and not put(audio):
        refused = [key for key, value in audio.items() if not put({key: value})]
        if "AudioBitDepth" in refused and put({"AudioBitDepth": 24}):
            refused.remove("AudioBitDepth")
            log("CHECK AUDIO: %s exported at 24-bit, because Resolve refused 32-bit." % name)
        if refused:
            log("CHECK AUDIO: %s - Resolve refused %s." % (name, ", ".join(refused)))

    for key, value in video.items():
        if key == "FrameRate" and key not in chosen and not put({key: value}):
            raise RuntimeError("Resolve refused the frame rate %s for %s. Exporting at another rate would shift every frame." % (value, name))
        if put({key: value}) or (key == "VideoQuality" and key not in chosen and value != "Best" and put({key: "Best"})):
            continue
        if refused is not None:
            refused.setdefault("%s=%s" % (key, value), []).append(name)
        else:
            log("Note: %s - Resolve refused %s=%s and used its own setting." % (name, key, value))


def export_clips(resolve, cfg, log):
    step(action="Export", step="reading the relayered timeline", clip="", file="", frames="", preset="", detail="")
    project = resolve.GetProjectManager().GetCurrentProject()
    tl = project.GetCurrentTimeline()
    if not tl:
        raise RuntimeError("Open the relayered timeline first.")
    step(timeline=tl.GetName())
    # Each relayered clip remembers which clip list it came from.
    marks = [clip_id(it) for _, it in items(tl, "video")]
    manifest_path = next((m["manifest"] for m in marks if m and os.path.isfile(m.get("manifest", ""))), None)
    manifest_path = manifest_path or find_manifest(cfg, tl.GetName())
    manifest = read_manifest(manifest_path)
    by_id = {c["id"]: c for c in manifest["clips"]}
    folder = graded_folder(cfg, manifest_path)
    os.makedirs(folder, exist_ok=True)
    write_last(graded=folder, xml=os.path.dirname(manifest_path))
    fps = timeline_fps(tl)

    videos = list(items(tl, "video"))
    audios = list(items(tl, "audio"))
    jobs = [(t, it, clip_id(it)) for t, it in videos]
    jobs = [j for j in jobs if j[2] and j[2]["id"] in by_id]
    if not jobs:
        raise RuntimeError("No relayered clips found. Run Relayer first.")
    jobs.sort(key=lambda j: (int(j[1].GetStart()), j[0]))  # in the order they play
    total = len(jobs)
    # Each render covers exactly one clip's frames. Two clips on one track must never share a frame,
    # or a render would hold part of its neighbour.
    plan = {info["id"]: (int(it.GetStart()), int(it.GetEnd())) for _, it, info in jobs}
    for (ta, ia, a), (tb, ib, b) in zip(jobs, jobs[1:]):
        if ta == tb and plan[a["id"]][1] > plan[b["id"]][0]:
            raise RuntimeError("%s (frames %d-%d) overlaps %s (frames %d-%d) on track %d. Run Relayer again on a fresh copy, then export." % (
                by_id[a["id"]]["label"], plan[a["id"]][0], plan[a["id"]][1], by_id[b["id"]]["label"],
                plan[b["id"]][0], plan[b["id"]][1], ta))
    log("Export plan: %d clips, timeline %s fps, frames %d to %d." % (
        total, timeline_rate(tl), min(v[0] for v in plan.values()), max(v[1] for v in plan.values()) - 1))
    # Check every clip can be encoded before rendering any of them.
    presets = [effective_preset(cfg["preset"], source_of(it)) for _, it, _ in jobs]
    formats = [pick_format(project, p, source_of(it)) for p, (_, it, _) in zip(presets, jobs)]
    stills = [by_id[info["id"]]["label"] for _, _, info in jobs if is_still(by_id[info["id"]]["path"])]
    if stills:
        log("Stills export as ProRes 4444 to keep transparency: %s" % ", ".join(stills))
    swapped = sum(p != cfg["preset"] and p != "ProRes 4444" for p in presets)
    if swapped:
        log("%d raw or nested clips cannot use 'Original' and will export as ProRes 422 HQ." % swapped)

    unlinked = [by_id[info["id"]]["label"] for _, it, info in jobs if not it.GetMediaPoolItem()]
    if unlinked:
        log("No source file in Resolve, so check these renders: %s" % ", ".join(unlinked))

    counts = {k: tl.GetTrackCount(k) for k in ("video", "audio")}
    enabled = {(k, i): tl.GetIsTrackEnabled(k, i) for k in counts for i in range(1, counts[k] + 1)}
    project.SetCurrentRenderMode(1)  # single clip
    done = 0
    rendered, notes, switched, refused, suspect = [], {}, [], {}, []
    failed, failed_in_row = [], 0
    try:
        for n, ((track, it, info), (fmt, codec, ext), preset) in enumerate(zip(jobs, formats, presets), 1):
            target = None
            try:
                clip = by_id[info["id"]]
                start, end = int(it.GetStart()), int(it.GetEnd())
                if (start, end) != plan[info["id"]]:
                    raise RuntimeError("The timeline changed during the export: %s was frames %d-%d and is now %d-%d. Do not edit the timeline while Orbit exports." % (
                        clip["label"], plan[info["id"]][0], plan[info["id"]][1], start, end))
                step(action="Export", step="starting", clip=clip["label"], file=media_path(it) or "(nest or multicam)",
                     frames="timeline %d-%d, source %s-%s" % (start, end, it.GetSourceStartFrame(), it.GetSourceEndFrame()),
                     preset="%s (%s / %s)" % (preset, fmt, codec), detail="")
                mine = [(t, a) for t, a in audios if a.GetUniqueId() in info.get("audio", [])]
                audio_tracks = {t for t, a in mine}
                # Disabled clips are switched on just for their own render.
                for part in [it] + [a for _, a in mine]:
                    if not part.GetClipEnabled():
                        switched.append(part)
                        part.SetClipEnabled(True)
                for i in range(1, counts["video"] + 1):
                    tl.SetTrackEnable("video", i, i == track)
                for i in range(1, counts["audio"] + 1):
                    tl.SetTrackEnable("audio", i, i in audio_tracks)
                step(step="choosing the file name")
                version = next_version(folder, info["id"])
                name = file_name(cfg["template"], clip["label"], version, manifest.get("timeline", ""))
                if os.path.exists(os.path.join(folder, name + "." + ext)):
                    raise RuntimeError("%s.%s already exists. Keep {name} and {version} in the naming template." % (name, ext))

                mpi = source_of(it)
                step(step="setting the render format", detail="file name %s.%s in %s" % (name, ext, folder))
                if not project.SetCurrentRenderFormatAndCodec(fmt, codec):
                    raise RuntimeError("Resolve rejected format %s / %s." % (fmt, codec))
                target = os.path.join(folder, name + "." + ext)
                needed = {"SelectAllFrames": False, "MarkIn": start, "MarkOut": end - 1,
                          "TargetDir": folder, "CustomName": name, "ExportVideo": True, "ExportAudio": bool(audio_tracks)}
                res = re.match(r"(\d+)\s*x\s*(\d+)", str(mpi.GetClipProperty("Resolution")))
                size = (int(res.group(1)), int(res.group(2))) if res else None
                sound, picture = {}, {}
                if audio_tracks:
                    rate = re.sub(r"[^\d]", "", str(mpi.GetClipProperty("Sample Rate")))
                    sound = {"AudioCodec": "lpcm", "AudioBitDepth": 32,
                             "AudioSampleRate": int(rate) if rate else 48000}
                if preset == "Original":
                    kbps = re.sub(r"[^\d]", "", str(mpi.GetClipProperty("Bit Rate") or ""))
                    picture["VideoQuality"] = int(kbps) if kbps and ("264" in codec or "265" in codec) else "Best"
                    if "10" in str(mpi.GetClipProperty("Bit Depth")) and "265" in codec:
                        picture["EncodingProfile"] = "Main10"
                else:
                    picture["VideoQuality"] = "Best"
                if preset == "ProRes 4444":
                    picture.update({"ExportAlpha": True, "AlphaMode": 1})  # 1 = straight alpha
                size, sound, picture, with_audio, chosen = export_options(
                    cfg.get("export"), mpi, tl, size, sound, picture, bool(audio_tracks))
                needed["ExportAudio"] = with_audio
                alpha = bool(picture.get("ExportAlpha"))
                step(step="applying render settings", detail="range %d-%d, size %s, audio tracks %s, settings %s" % (
                    start, end - 1, size, sorted(audio_tracks), json.dumps(dict(needed, **picture), default=str)))
                apply_settings(project, tl, needed, size, sound, picture, name, log, chosen, refused)
                step(step="adding the render job")
                job = project.AddRenderJob()
                if not job or not project.StartRendering([job], False):
                    raise RuntimeError("Could not start the render for %s." % name)
                step(step="rendering")
                log("[%d/%d] Rendering %s ..." % (n, total, name))
                while project.IsRenderingInProgress():
                    time.sleep(0.5)
                status = project.GetRenderJobStatus(job) or {}
                if status.get("JobStatus") != "Complete":
                    raise RuntimeError("Render failed for %s: %s" % (name, status.get("Error", status.get("JobStatus"))))
                if not os.path.isfile(os.path.join(folder, name + "." + ext)):
                    raise RuntimeError("Resolve reported success but %s.%s is not in the GRADED folder." % (name, ext))
                if alpha:
                    project.SetRenderSettings({"ExportAlpha": False})  # or it carries to the next clip
                step(step="checking the finished file")
                note = "disabled(%s)" % clip["disabled"] if clip.get("disabled") else None
                added = show_in_media_pool(project, [target], {base(name + "." + ext): note} if note else {}, log)
                problems = check_render(added[0], end - start, timeline_rate(tl)) if added else []
                if problems and not (chosen & {"FrameRate"}):
                    suspect.append(clip["label"])
                    log("CHECK RENDER [%d/%d]: %s %s. Frames %d-%d of the timeline, file %s." % (
                        n, total, name, "; ".join(problems), start, end - 1, target))
                elif problems:
                    log("Note: %s %s (you chose a different frame rate)." % (name, "; ".join(problems)))
                sidecar = {"id": info["id"], "version": version, "file": name + "." + ext, "fps": fps,
                           "headFrames": info["head"], "tailFrames": info["tail"], "handleFrames": info["handle"],
                           "bodyFrames": end - start - info["head"] - info["tail"], "totalFrames": end - start,
                           "source": clip["path"], "sourceStartFrame": it.GetSourceStartFrame(),
                           "sourceEndFrame": it.GetSourceEndFrame(), "hasAudio": bool(audio_tracks), "disabled": clip.get("disabled", ""),
                           "verified": bool(added) and not problems}
                with open(os.path.join(folder, name + ".orbit.json"), "w", encoding="utf-8") as f:
                    json.dump(sidecar, f, indent=2)
                done += 1
                if clip.get("disabled"):
                    notes[base(name + "." + ext)] = "disabled(%s)" % clip["disabled"]
                while switched:
                    switched.pop().SetClipEnabled(False)
                rendered.append(os.path.join(folder, name + "." + ext))
                failed_in_row = 0
            except Exception as exc:
                while switched:
                    switched.pop().SetClipEnabled(False)
                if target and os.path.isfile(target):
                    os.remove(target)  # a half-made render would block the next try
                label = by_id[info["id"]]["label"]
                failed.append(label)
                failed_in_row += 1
                log("FAILED [%d/%d]: %s\n%s" % (n, total, label, describe(exc, resolve, cfg)))
                if failed_in_row >= 3:
                    log("Stopping: three clips in a row failed.")
                    break
    finally:
        while switched:
            switched.pop().SetClipEnabled(False)
        for (kind, i), state in enabled.items():
            tl.SetTrackEnable(kind, i, state)
    for what, names in refused.items():
        log("Note: Resolve used its own setting instead of %s for %d clips." % (what, len(names)))
    log("Done. %d clips exported to %s" % (done, folder))
    if rendered:
        log("Every file was checked against its clip: %d of %d have the exact frame count and rate." % (done - len(suspect), done))
    if suspect:
        log("CHECK THESE RENDERS (%d): %s" % (len(suspect), ", ".join(suspect)))
    if failed:
        log("NOT EXPORTED (%d): %s" % (len(failed), ", ".join(failed)))


THEMES = [("Violet", "#7b8cff"), ("Pink", "#ff6b8a"), ("Blood red", "#e5383b"), ("Orange", "#ff8a5b"),
          ("Gold", "#f2c14e"), ("Green", "#9bd65b"), ("Teal", "#3fd0a4"), ("Blue", "#4cc2ff"), ("Purple", "#c18cff")]


ACTIONS = ("importXml", "relayer", "export", "save", "saveVideo", "saveAudio", "clearLog")
BUTTON = "QPushButton { background: ACCENT; border: 1px solid ACCENT; border-radius: 4px; padding: 7px 14px; color: INK; font-weight: bold; }"


def style_for(accent, template=None):
    """Stylesheet with the chosen accent, keeping button text readable."""
    if not re.match(r"#[0-9a-fA-F]{6}$", accent):
        accent = DEFAULTS["theme"]
    r, g, b = (int(accent[i:i + 2], 16) for i in (1, 3, 5))
    ink = "#111111" if 0.299 * r + 0.587 * g + 0.114 * b > 100 else "#ffffff"
    return (template or STYLE).replace("ACCENT", accent).replace("INK", ink)


BANNER = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "orbit", "banner.png")


def banner_text():
    if os.path.isfile(BANNER):
        return "<img src='%s'>" % BANNER.replace("\\", "/")
    return "<h1>Orbit.</h1>"  # the installer has not copied the image


PRESET_NOTES = {
    "Original": "Matches each source's codec and size. Stops if Resolve can't do that without losing quality.",
    "QuickTime/H.264": "Smaller files. 8-bit on most computers.",
    "ProRes 422 HQ": "Large files, the safest choice for keeping the grade exactly as you see it.",
}
STYLE = """
QWidget { color: #dcdcdc; font-size: 13px; }
QPushButton { background: #2f2f33; border: 1px solid #46464c; border-radius: 4px; padding: 7px 14px; }
QPushButton:hover { border-color: #77777f; }
QLineEdit, QTextEdit, QComboBox { background: #161618; border: 1px solid #3a3a40; border-radius: 4px; padding: 5px; }
"""


def main(resolve, fusion, bmd):
    ui = fusion.UIManager
    disp = bmd.UIDispatcher(ui)
    cfg = load_config()

    def text(value, **extra):
        return ui.Label(dict({"Text": value, "Weight": 0, "WordWrap": True}, **extra))

    def row(label, *widgets):
        return ui.HGroup({"Weight": 0}, [ui.Label({"Text": label, "MinimumSize": [130, 0], "Weight": 0})] + list(widgets))

    def field(key):
        return ui.LineEdit({"ID": key, "Text": str(cfg[key])})

    def status(ident):
        return ui.Label({"ID": ident, "Text": "", "Weight": 0, "WordWrap": True})

    def button(ident, label):
        return ui.Button({"ID": ident, "Text": label, "Weight": 0})

    def option_rows(options):
        rows = []
        for key, label, kind, hint in options:
            if kind is True:
                widget = ui.CheckBox({"ID": "x_" + key, "Text": hint if key != "exportAudio" else "", "Checked": bool(cfg["export"][key])})
                rows.append(row(label, widget))
                continue
            widget = ui.ComboBox({"ID": "x_" + key}) if kind else ui.LineEdit({"ID": "x_" + key, "Text": str(cfg["export"][key])})
            rows.append(row(label, widget))
            if hint and kind is None:
                rows.append(text("<small>%s</small>" % hint))
        return rows

    win = disp.AddWindow({"ID": "orbit", "WindowTitle": "Orbit", "Geometry": [200, 200, 680, 780],
                          "StyleSheet": style_for(cfg["theme"])},
        ui.VGroup({"Spacing": 10}, [
            ui.TabBar({"ID": "tabs", "Weight": 0}),
            ui.Stack({"ID": "stack", "Weight": 1}, [
                ui.VGroup({"Spacing": 6}, [
                    text(banner_text(), Alignment={"AlignHCenter": True}),
                    text("<b>1. Import</b>  Pick the XML that Premiere exported. Creates the timeline."),
                    button("importXml", "Import XML"),
                    text("<b>2. Relayer</b>  Puts every clip on V1 and A1 with its handles and a gap, on a copy of the timeline."),
                    button("relayer", "Relayer"),
                    text("<b>3. Grade</b>  Grade the relayered timeline shot by shot."),
                    text("<b>4. Export</b>  Renders every clip on its own into the GRADED folder."),
                    button("export", "Export graded clips"),
                    # The log lives on this page so it fills all the space under the buttons.
                    ui.TextEdit({"ID": "log", "ReadOnly": True, "Weight": 1,
                                 "PlaceholderText": "Results and warnings show up here."})]),
                ui.VGroup({"Spacing": 6}, [
                    row("Buffer (seconds)", field("buffer")),
                    row("Gap between clips", field("gap")),
                    text("<small>Seconds of empty space between clips on the relayered timeline. Handles are not counted in it.</small>"),
                    row("Video folder", field("video"), button("browseVideo", "Browse")),
                    row("File name", field("template")),
                    text("You can use {name} {version} {timeline} {date}"),
                    ui.HGroup({"Weight": 0}, [ui.Label({"ID": "themeLabel", "Text": "Theme color", "MinimumSize": [150, 0], "Weight": 0}),
                                               ui.ComboBox({"ID": "swatch"}), field("theme")]),
                    button("save", "Save settings"), button("clearLog", "Clear log file"), status("statusSettings"), ui.VGap(0, 1)]),
                ui.VGroup({"Spacing": 6}, [
                    row("Export preset", ui.ComboBox({"ID": "preset"})),
                    text("", ID="note")] + option_rows(VIDEO_OPTIONS) + [
                    button("saveVideo", "Save settings"), button("resetVideo", "Reset video options"),
                    status("statusVideo"), ui.VGap(0, 1)]),
                ui.VGroup({"Spacing": 6}, option_rows(AUDIO_OPTIONS) + [
                    text("Audio is rendered from the same clips Premiere will use, so Orbit exports it with the picture."),
                    button("saveAudio", "Save settings"), button("resetAudio", "Reset audio options"),
                    status("statusAudio"), ui.VGap(0, 1)])]),
        ]))
    ui_items = win.GetItems()
    for t in ("Main", "Settings", "Video", "Audio"):
        ui_items["tabs"].AddTab(t)
    for key, label, kind, hint in VIDEO_OPTIONS + AUDIO_OPTIONS:
        if isinstance(kind, list):
            for choice in kind:
                ui_items["x_" + key].AddItem(choice)
            ui_items["x_" + key].CurrentText = str(cfg["export"][key])
    for p in PRESETS:
        ui_items["preset"].AddItem(p)
    ui_items["preset"].CurrentText = cfg["preset"]
    ui_items["note"].Text = PRESET_NOTES.get(cfg["preset"], "")
    for name, _ in THEMES:
        ui_items["swatch"].AddItem(name)
    ui_items["swatch"].AddItem("Custom (type a hex code)")
    codes = [code for _, code in THEMES]
    saved = cfg["theme"].lower()
    ui_items["swatch"].CurrentIndex = codes.index(saved) if saved in codes else len(codes)
    if saved == DEFAULTS["theme"]:
        ui_items["themeLabel"].Text = "Theme color (Default)"

    def log(msg):
        write_log(msg)
        ui_items["log"].PlainText = ui_items["log"].PlainText + msg + "\n"
        last = str(msg).strip().split("\n")[0]  # the other tabs show the latest message in one line
        for ident in ("statusSettings", "statusVideo", "statusAudio"):
            ui_items[ident].Text = last

    def gather():
        for k in ("buffer", "gap", "video", "template", "theme"):
            cfg[k] = ui_items[k].Text.strip()
        cfg["preset"] = ui_items["preset"].CurrentText or cfg["preset"]
        for key, label, kind, hint in VIDEO_OPTIONS + AUDIO_OPTIONS:
            widget = ui_items["x_" + key]
            if kind is True:
                cfg["export"][key] = bool(widget.Checked)
            elif isinstance(kind, list):
                cfg["export"][key] = widget.CurrentText or EXPORT_DEFAULTS[key]
            else:
                cfg["export"][key] = widget.Text.strip()
        for key, label in (("buffer", "Buffer"), ("gap", "Gap between clips")):
            try:
                if float(cfg[key]) < 0:
                    raise ValueError
            except ValueError:
                raise RuntimeError("%s must be a number of seconds, such as 1.0. You typed '%s'." % (label, cfg[key]))
        save_config(cfg)
        apply_theme(cfg["theme"])
        ui_items["themeLabel"].Text = "Theme color (Default)" if cfg["theme"].lower() == DEFAULTS["theme"] else "Theme color"

    def apply_theme(accent):
        win.StyleSheet = style_for(accent)
        for ident in ACTIONS:
            ui_items[ident].StyleSheet = style_for(accent, BUTTON)

    def label_theme(code):
        default = code.lower() == DEFAULTS["theme"]
        ui_items["themeLabel"].Text = "Theme color (Default)" if default else "Theme color"

    def theme_changed(ev):
        i = ui_items["swatch"].CurrentIndex
        if i < len(THEMES):
            ui_items["theme"].Text = THEMES[i][1]
            apply_theme(THEMES[i][1])
        label_theme(ui_items["theme"].Text)

    def run(fn, name="Save settings"):
        def handler(ev):
            ui_items["log"].PlainText = ""
            try:
                gather()
                timed(name, (lambda: fn(resolve, cfg, log)) if fn else (lambda: log("Settings saved.")), log)
            except Exception as exc:
                log("STOPPED: %s" % describe(exc, resolve, cfg))
        return handler

    def browse(key):
        def handler(ev):
            os.makedirs(PROJECTS, exist_ok=True)
            chosen = fusion.RequestDir(PROJECTS)
            if chosen:
                ui_items[key].Text = str(chosen)
        return handler

    def switch(ev):
        ui_items["stack"].CurrentIndex = ev["Index"]
        show_defaults()

    def preset_changed(ev):
        ui_items["note"].Text = PRESET_NOTES.get(ui_items["preset"].CurrentText, "")

    def reset(options):
        def handler(ev):
            for key, label, kind, hint in options:
                cfg["export"][key] = EXPORT_DEFAULTS[key]
                widget = ui_items["x_" + key]
                if kind is True:
                    widget.Checked = EXPORT_DEFAULTS[key]
                elif isinstance(kind, list):
                    widget.CurrentText = EXPORT_DEFAULTS[key]
                else:
                    widget.Text = EXPORT_DEFAULTS[key]
            save_config(cfg)
            log("Options reset.")
        return handler

    def close(ev):
        disp.ExitLoop()

    win.On.tabs.CurrentChanged = switch
    win.On.preset.CurrentIndexChanged = preset_changed
    win.On.swatch.CurrentIndexChanged = theme_changed
    win.On.relayer.Clicked = run(relayer, "Relayer")
    win.On.export.Clicked = run(export_clips, "Export graded clips")
    win.On.save.Clicked = run(None)
    win.On.clearLog.Clicked = run(clear_log, "Clear log")
    win.On.saveVideo.Clicked = run(None)
    win.On.saveAudio.Clicked = run(None)
    win.On.resetVideo.Clicked = reset(VIDEO_OPTIONS)
    win.On.resetAudio.Clicked = reset(AUDIO_OPTIONS)
    win.On.browseVideo.Clicked = browse("video")
    win.On.orbit.Close = close

    def show_defaults():
        """The full default path, in grey, inside the empty folder box."""
        project = resolve.GetProjectManager().GetCurrentProject()
        timeline = project.GetCurrentTimeline() if project else None
        folder = default_video_folder(cfg, timeline.GetName() if timeline else "",
                                      project.GetName() if project else "")
        ui_items["video"].PlaceholderText = folder
        ui_items["video"].ToolTip = ui_items["video"].Text or folder

    def pick_xml(ev):
        ui_items["log"].PlainText = ""
        try:
            gather()
            os.makedirs(PROJECTS, exist_ok=True)
            start = read_last().get("xml", "")
            start = start if start and os.path.isdir(start) else PROJECTS  # the last export's folder first
            chosen = fusion.RequestFile(start, "", {"FReqS_Title": "Pick the XML from Premiere",
                                                       "FReqS_Filter": "XML files (*.xml)|*.xml"})
            if chosen:
                timed("Import XML", lambda: import_xml(resolve, cfg, log, str(chosen)), log)
                show_defaults()
        except Exception as exc:
            log("STOPPED: %s" % describe(exc, resolve, cfg))

    win.On.importXml.Clicked = pick_xml
    apply_theme(cfg["theme"])
    show_defaults()
    write_log("=" * 20 + " Resolve panel opened (Orbit %s) " % VERSION + "=" * 20)
    win.Show()
    disp.RunLoop()
    write_log("=" * 20 + " Resolve panel closed " + "=" * 20)
    win.Hide()


if "resolve" in globals():
    main(globals()["resolve"], globals().get("fusion") or globals()["resolve"].Fusion(), globals()["bmd"])
