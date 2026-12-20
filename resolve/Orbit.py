"""Orbit - DaVinci Resolve Studio panel (Relayer + per-clip export).
Run from Workspace > Scripts > Utility > Orbit.
"""
import collections, datetime, json, os, re, threading, time
from xml.etree import ElementTree

HOME = os.path.join(os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming"), "orbit")
PROJECTS = os.path.join(HOME, "projects")
CONFIG = os.path.join(HOME, "orbit_resolve.json")
MARK = "orbit:"  # prefix of the marker data that identifies a relayered clip
VERSION = "0.9"
# Every choice here starts on "Auto", which keeps what Orbit did before these options existed.
EXPORT_DEFAULTS = {"resolution": "Match source", "customSize": "", "frameRate": "Auto", "customRate": "",
                   "quality": "Auto", "bitrate": "", "profile": "Auto", "multipass": False, "network": False,
                   "alpha": "Auto", "colorSpace": "", "gamma": ""}
VIDEO_OPTIONS = [  # (key, label, choices or None for a text box, hint)
    ("resolution", "Resolution", ["Match source", "Match timeline", "Custom"], ""),
    ("customSize", "Custom size", None, "width x height, such as 3840x2160. Used when Resolution is Custom."),
    ("frameRate", "Frame rate", ["Auto", "Custom"], "Auto renders at the timeline rate, so every frame lines up with Premiere. Custom changes the frame count."),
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
DEFAULTS = {"version": 3, "gap": "1.0", "video": "", "imports": {}, "export": dict(EXPORT_DEFAULTS),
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
    keep = DEFAULTS if current else ("gap", "template", "preset", "theme")
    cfg = dict(DEFAULTS, **{k: saved[k] for k in keep if k in saved})
    cfg["export"] = dict(EXPORT_DEFAULTS, **{k: v for k, v in (saved.get("export") or {}).items() if k in EXPORT_DEFAULTS})
    if cfg["export"]["frameRate"] not in ("Auto", "Custom"):
        cfg["export"]["frameRate"] = "Auto"   # "Match source" rendered 29.97 clips at 29.97 and broke the frame counts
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


def nearest_folder(path):
    """`path` if it is a folder, else the closest folder above it that exists, else ''."""
    path = (path or "").strip()
    while path:
        if os.path.isdir(path):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            break
        path = parent
    return ""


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
    """The folder that holds the timestamped export folders."""
    if cfg["video"]:
        return cfg["video"]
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

    clips: [(key, length)] in play order, in frames. Returns {key: start frame}."""
    cursor, out = origin, {}
    for key, length in clips:
        out[key] = cursor
        cursor += length + gap
    return out


STATE = {}


STEP_LOG = {"log": None, "last": ""}


CANCEL = threading.Event()   # set by the STOP button


class Stopped(Exception):
    """The STOP button was pressed."""


class BadRender(RuntimeError):
    """A finished file does not match its clip. Rendering more would only make more bad files."""


def check_cancel():
    if CANCEL.is_set():
        raise Stopped("Stopped with the STOP button.")


def step(**now):
    """Remember what Orbit is doing, so a stop can say where it was. Each new step is also written to the log."""
    check_cancel()
    STATE.update(now)
    text = now.get("step")
    if text and STEP_LOG["log"] and text != STEP_LOG["last"]:
        spent = time.time() - STEP_LOG.get("at", time.time())
        # the time since the last step is what that step took, so slow ones show up in the log
        note = "   (the step before took %.1fs)" % spent if spent >= 1.0 and STEP_LOG["last"] else ""
        STEP_LOG["last"], STEP_LOG["at"] = text, time.time()
        STEP_LOG["log"]("... " + text + note)


def timed(name, action, log):
    """Run an action with Started and Finished (or Stopped) lines and the time it took."""
    began = time.time()
    write_log("-" * 20 + " " + name + " " + "-" * 20)   # a marker in orbit_log.txt for each action
    STEP_LOG["log"], STEP_LOG["last"], STEP_LOG["at"] = log, "", time.time()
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
        flush_log()


def describe(exc, resolve=None, cfg=None):
    """Everything needed to understand a stop without asking: the step, the clip, the settings and where in the
    code it happened."""
    import traceback
    lines = ["%s: %s" % (type(exc).__name__, exc)]
    for key in ("action", "step", "timeline", "clip", "file", "frames", "preset", "detail"):
        if STATE.get(key) not in (None, ""):
            lines.append("  %s: %s" % (key, STATE[key]))
    if cfg:
        lines.append("  settings: gap %ss, preset %s, video folder %s"
                     % (cfg.get("gap"), cfg.get("preset"), cfg.get("video") or "(default)"))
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
    probe = next((it for _, it in items(source, "video")), None)
    if probe is None or not callable(getattr(probe, "SetPosition", None)):
        raise RuntimeError("Relayer needs clips on the timeline and DaVinci Resolve Studio 21.1.2 or newer.")
    if any(clip_id(it) for _, it in items(source, "video")):
        raise RuntimeError("This timeline is already relayered.")

    manifest_path = find_manifest(cfg, source.GetName())
    manifest = read_manifest(manifest_path)
    log("Using %s" % manifest_path)
    if any("flatStart" not in c for c in manifest["clips"]):
        raise RuntimeError("This clip list was made by an older Orbit. Export from Premiere again, then Import XML.")
    fps = timeline_fps(source)
    gap = int(round(float(cfg.get("gap", "1.0")) * fps))
    step(step="copying the timeline")
    tl = source.DuplicateTimeline("%s_relayered_%s" % (source.GetName(), datetime.datetime.now().strftime("%H%M%S")))
    if not tl or not project.SetCurrentTimeline(tl):
        raise RuntimeError("Could not duplicate the timeline.")
    origin = tl.GetStartFrame()

    step(step="matching clips to the Premiere export")
    videos = list(items(tl, "video"))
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

    # Orbit only sends picture to Resolve. Anything else on the timeline is not part of the export.
    stray = unmatched + [a for _, a in items(tl, "audio")]
    if stray:
        step(step="removing clips that do not belong to a Premiere clip")
        if not tl.DeleteClips(stray):
            raise RuntimeError("Resolve could not remove %d clips that are not in the Premiere export (%s)."
                               % (len(stray), ", ".join(sorted({x.GetName() for x in stray})[:6])))
        log("Removed %d clips that are not part of the Premiere export." % len(stray))

    ordered = sorted(matched, key=lambda m: (m[1]["flatStart"], m[1]["label"]))
    layout = flat_layout([(c["id"], int(it.GetDuration())) for it, c in ordered], origin, gap)

    def move(item, start):
        if not item.SetPosition({"trackIndex": 1, "startFrame": float(start)}, False):
            raise RuntimeError("Resolve could not move '%s' to track 1, frame %d." % (item.GetName(), start))

    # Two passes, so a clip never lands on one that has not moved yet: first park every clip
    # end to end past the end of the timeline, then bring each one to its place.
    step(step="moving clips onto one track")
    park = max(int(it.GetEnd()) for it, _ in matched) + gap + 1
    for it, _ in ordered:
        move(it, park)
        park += int(it.GetDuration()) + 1
    for it, c in ordered:
        step(clip=c["label"], frames="%d on track 1" % layout[c["id"]])
        move(it, layout[c["id"]])
        data = {"id": c["id"], "manifest": manifest_path}
        it.AddMarker(float(it.GetLeftOffset()), "Blue", "orbit", c["label"], 1.0, MARK + json.dumps(data))
    step(step="tidying tracks", clip="")
    remove_empty_tracks(tl)
    off = [c for _, c in ordered if c.get("disabled")]
    if off:
        log("Switched on here so you can grade them, and switched back off in Premiere: %s"
            % ", ".join("%s (%s)" % (c["label"], c["disabled"]) for c in off))
    log("Relayered %d clips onto V1 in '%s', %.1fs apart. Grade this timeline."
        % (len(matched), tl.GetName(), gap / fps))


def version_table(folder):
    """The newest version of every clip anywhere in `folder` or the export folders inside it, read once."""
    table = {}
    places = [folder] + [os.path.join(folder, e) for e in os.listdir(folder) if os.path.isdir(os.path.join(folder, e))]
    for place in places:
        for f in os.listdir(place):
            if f.endswith(".orbit.json"):
                try:
                    with open(os.path.join(place, f), encoding="utf-8") as fh:
                        d = json.load(fh)
                except (OSError, ValueError):
                    continue
                if d.get("id") is not None:
                    table[d["id"]] = max(table.get(d["id"], 0), d.get("version", 0))
    return table


def version_table_fast(folder, clips, template, timeline):
    """The newest version of every clip, from file names alone. Reading each .orbit.json took 98 seconds on a big
    graded folder, and a directory listing takes a fraction of a second."""
    ver, day = "VERSIONMARK", "DATEMARK"
    patterns = {}
    for cid, clip in clips.items():
        text = file_name(template.replace("{version}", ver).replace("{date}", day), clip["label"], 0, timeline)
        patterns[cid] = re.compile(re.escape(text).replace(ver, r"(\d+)").replace(day, r"[^\\/]*"))
    table = {}
    places = [folder] + [os.path.join(folder, e) for e in os.listdir(folder) if os.path.isdir(os.path.join(folder, e))]
    for place in places:
        for f in os.listdir(place):
            if f.endswith(".orbit.json"):
                stem = f[:-len(".orbit.json")]
                for cid, pattern in patterns.items():
                    hit = pattern.fullmatch(stem)
                    if hit and hit.groups():
                        table[cid] = max(table.get(cid, 0), int(hit.group(1)))
    return table


def next_version(folder, clip_key, table=None):
    """One more than the newest version of this clip. Pass the table to avoid reading every file again for each clip
    (that took tens of seconds per clip on a big graded folder)."""
    return (table if table is not None else version_table(folder)).get(clip_key, 0) + 1


def export_folder(root, selected=False, now=None):
    """A new folder for this export, inside the graded folder: timeline_<date>_<time> for the whole
    timeline, selected_<date>_<time> for a few clips, so the two are easy to tell apart."""
    return os.path.join(root, "%s_%s" % ("selected" if selected else "timeline", (now or datetime.datetime.now()).strftime("%Y-%m-%d_%H%M%S")))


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
        # MP4 sources are written as QuickTime, so every render is a .mov Premiere can read.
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
        last = read_last().get("gradedRoot", "")
        if last and os.path.isdir(last):
            return last
        name = re.sub(r'[<>:"/\\|?*]', "_", project_name) or "<project name>"
        manifest = os.path.join(PROJECTS, name, "xml", "orbit_clips.json")
    return graded_folder(blank, manifest)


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
    step(step="checking the imported timeline")
    try:
        switched = 0
        for _, it in items(timeline, "video"):
            if not it.GetClipEnabled():
                switched += bool(it.SetClipEnabled(True))
        if switched:
            log("Switched on %d clips that arrived off." % switched)
        extra = sum(1 for _ in items(timeline, "audio"))
        if extra:
            log("CHECK: the timeline has %d audio clips. Orbit's XML has none, so this is not an Orbit export." % extra)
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


LOG_LOCATION = os.path.join(HOME, "log_location.json")


def log_folder():
    """Where orbit_log.txt lives. log_location.json is shared with the Premiere panel, so a change in either panel applies to both."""
    folder = (load_json(LOG_LOCATION) or {}).get("folder", "")
    return folder if folder and os.path.isdir(folder) else HOME


def log_file():
    return os.path.join(log_folder(), "orbit_log.txt")


def reset_log_folder():
    flush_log()
    try:
        os.remove(LOG_LOCATION)
    except OSError:
        pass   # already the default


def set_log_folder(folder):
    flush_log()
    os.makedirs(HOME, exist_ok=True)
    with open(LOG_LOCATION, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "folder": folder}, f, indent=2)


def clear_log(resolve, cfg, log):
    """Empty orbit_log.txt. It is shared with the Premiere panel."""
    flush_log()
    open(log_file(), "w", encoding="utf-8").close()
    log("Log file cleared. It is shared with the Premiere panel.")


class LogWriter:
    """Writes orbit_log.txt from its own thread. Opening and closing the file for every line cost about 3 seconds each
    on some machines, and the export waited for every one of them."""

    def __init__(self):
        self.lines = collections.deque()
        self.lock = threading.Lock()
        self.thread = None

    def add(self, line):
        self.lines.append(line)
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()

    def run(self):
        while True:
            time.sleep(0.5)
            self.flush()

    def flush(self):
        with self.lock:
            if not self.lines:
                return
            batch = []
            while self.lines:
                batch.append(self.lines.popleft())
            try:
                os.makedirs(log_folder(), exist_ok=True)
                with open(log_file(), "a", encoding="utf-8") as f:
                    f.write("".join(batch))
            except OSError:
                pass


LOG_WRITER = LogWriter()


def write_log(msg):
    LOG_WRITER.add("%s  [Resolve]  %s\n" % (datetime.datetime.now().isoformat(" ", "seconds"), msg))


def flush_log():
    """Everything logged so far is in the file when this returns."""
    LOG_WRITER.flush()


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


def export_options(opts, mpi, tl, size, picture):
    """Apply the Video tab choices on top of what the preset chose. Returns the new
    (size, picture, chosen), where chosen lists the keys the user picked."""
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
    return size, picture, chosen


def apply_settings(project, tl, needed, size, video, name, log, chosen=(), refused=None):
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

    if video and put(dict(video)):   # one call when Resolve accepts everything, which is nearly always
        return
    for key, value in video.items():   # otherwise one at a time, to learn which value it refused
        if key == "FrameRate" and key not in chosen and not put({key: value}):
            raise RuntimeError("Resolve refused the frame rate %s for %s. Exporting at another rate would shift every frame." % (value, name))
        if put({key: value}) or (key == "VideoQuality" and key not in chosen and value != "Best" and put({key: "Best"})):
            continue
        if refused is not None:
            refused.setdefault("%s=%s" % (key, value), []).append(name)
        else:
            log("Note: %s - Resolve refused %s=%s and used its own setting." % (name, key, value))


def marked_range(tl):
    """The timeline's In to Out points as absolute frames."""
    raw = tl.GetMarkInOut() or {}
    marks = next((raw[k] for k in ("video", "audio", "all") if isinstance(raw.get(k), dict)
                  and "in" in raw[k] and "out" in raw[k]), None)
    if marks is None:
        raise RuntimeError("Resolve reports no In/Out range on this timeline (it returned %r). Press I and O on the timeline, "
                           "then press Export Selected Clips again. Every clip touching the marked range is exported." % (raw,))
    first, last = int(marks["in"]), int(marks["out"])
    start = int(tl.GetStartFrame())
    if first < start:   # Resolve reports marks from the timeline start; render settings use absolute frames
        first, last = first + start, last + start
    return first, last


class CallStats:
    """Where an export's time went: Resolve calls, waiting for renders, writing the log, and everything else."""

    def __init__(self):
        self.began = time.time()
        self.calls = {}      # name -> [count, seconds]
        self.rendering = 0.0

    def add(self, name, took):
        slot = self.calls.setdefault(name, [0, 0.0])
        slot[0] += 1
        slot[1] += took

    def report(self):
        total = time.time() - self.began
        in_calls = sum(v[1] for k, v in self.calls.items() if k != "log lines")
        logs = self.calls.get("log lines", [0, 0.0])
        other = max(0.0, total - in_calls - self.rendering - logs[1])
        slowest = sorted(((v[1], k, v[0]) for k, v in self.calls.items() if k != "log lines"), reverse=True)[:8]
        lines = ["Time: %.0fs in all. %.0fs rendering, %.0fs in %d Resolve calls, %.0fs writing %d log lines, %.0fs elsewhere in Orbit." % (
            total, self.rendering, in_calls, sum(v[0] for k, v in self.calls.items() if k != "log lines"), logs[1], logs[0], other)]
        lines.append("Slowest Resolve calls: " + "; ".join("%s %d x, %.1fs" % (k, n, t) for t, k, n in slowest))
        return "\n".join(lines)


class Timed:
    """Wraps a Resolve object and adds up how long each of its methods takes."""

    def __init__(self, obj, stats, prefix):
        self.__dict__.update(_obj=obj, _stats=stats, _prefix=prefix)

    def __getattr__(self, name):
        attr = getattr(self._obj, name)
        if not callable(attr):
            return attr
        stats, label = self._stats, self._prefix + name

        def call(*args, **kwargs):
            began = time.time()
            try:
                return attr(*args, **kwargs)
            finally:
                stats.add(label, time.time() - began)
        return call


def export_clips(resolve, cfg, log, selected=False):
    stats = CallStats()
    show_line = log

    def log(msg):   # counts the time each log line takes
        began = time.time()
        show_line(msg)
        stats.add("log lines", time.time() - began)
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
    mark_range = marked_range(tl) if selected else None   # checked first, so a missing range leaves no empty folder behind
    root = graded_folder(cfg, manifest_path)
    folder = export_folder(root, selected)   # every export gets its own folder, made once the checks pass
    fps = timeline_fps(tl)

    videos = list(items(tl, "video"))
    jobs = [(t, it, clip_id(it)) for t, it in videos]
    jobs = [j for j in jobs if j[2] and j[2]["id"] in by_id]
    if not jobs:
        raise RuntimeError("No relayered clips found. Run Relayer first.")
    jobs.sort(key=lambda j: (int(j[1].GetStart()), j[0]))  # in the order they play
    if selected:
        first, last = mark_range
        jobs = [j for j in jobs if int(j[1].GetStart()) <= last and int(j[1].GetEnd()) > first]
        if not jobs:
            raise RuntimeError("No clips touch the marked range (frames %d-%d)." % (first, last))
        log("Selected clips: the %d clips touching the marked frames %d-%d." % (len(jobs), first, last))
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

    os.makedirs(folder, exist_ok=True)
    write_last(graded=folder, gradedRoot=root, xml=os.path.dirname(manifest_path))
    log("Graded folder: %s\nThis export: %s" % (root, folder))
    project, tl = Timed(project, stats, "project."), Timed(tl, stats, "timeline.")
    step(step="reading the track states")
    counts = {k: tl.GetTrackCount(k) for k in ("video", "audio")}   # restored afterwards
    enabled = {(k, i): tl.GetIsTrackEnabled(k, i) for k in counts for i in range(1, counts[k] + 1)}
    project.SetCurrentRenderMode(1)  # single clip
    step(step="listing earlier exports", detail=root)
    versions = version_table_fast(root, by_id, cfg["template"], manifest.get("timeline", ""))   # read once; updated per clip
    step(step="starting the first clip", detail="")
    track_now = {}
    last_format = None
    done = 0
    rendered, notes, switched, refused, suspect = [], {}, [], {}, []
    failed, failed_in_row = [], 0
    try:
        for n, ((track, it, info), (fmt, codec, ext), preset) in enumerate(zip(jobs, formats, presets), 1):
            target = None
            try:
                clip = by_id[info["id"]]
                it = Timed(it, stats, "clip.")
                start, end = int(it.GetStart()), int(it.GetEnd())
                if (start, end) != plan[info["id"]]:
                    raise RuntimeError("The timeline changed during the export: %s was frames %d-%d and is now %d-%d. Do not edit the timeline while Orbit exports." % (
                        clip["label"], plan[info["id"]][0], plan[info["id"]][1], start, end))
                step(action="Export", step="starting", clip=clip["label"], file=media_path(it) or "(nest or multicam)",
                     frames="timeline %d-%d, source %s-%s" % (start, end, it.GetSourceStartFrame(), it.GetSourceEndFrame()),
                     preset="%s (%s / %s)" % (preset, fmt, codec), detail="")
                # A disabled clip is switched on just for its own render.
                if not it.GetClipEnabled():
                    switched.append(it)
                    it.SetClipEnabled(True)
                for kind, count in (("video", counts["video"]), ("audio", counts["audio"])):
                    for i in range(1, count + 1):
                        want = (i == track) if kind == "video" else False
                        if track_now.get((kind, i)) != want:   # every Resolve call is slow; only change what differs
                            tl.SetTrackEnable(kind, i, want)
                            track_now[(kind, i)] = want
                step(step="choosing the file name")
                version = next_version(root, info["id"], versions)
                name = file_name(cfg["template"], clip["label"], version, manifest.get("timeline", ""))
                if os.path.exists(os.path.join(folder, name + "." + ext)):
                    raise RuntimeError("%s.%s already exists. Keep {name} and {version} in the naming template." % (name, ext))

                mpi = Timed(source_of(it), stats, "media.")
                step(step="setting the render format", detail="file name %s.%s in %s" % (name, ext, folder))
                if last_format != (fmt, codec):   # most clips share one format, so set it only when it changes
                    last_format = None
                    if not project.SetCurrentRenderFormatAndCodec(fmt, codec):
                        raise RuntimeError("Resolve rejected format %s / %s." % (fmt, codec))
                    last_format = (fmt, codec)
                target = os.path.join(folder, name + "." + ext)
                needed = {"SelectAllFrames": False, "MarkIn": start, "MarkOut": end - 1,
                          "TargetDir": folder, "CustomName": name, "ExportVideo": True, "ExportAudio": False}
                res = re.match(r"(\d+)\s*x\s*(\d+)", str(mpi.GetClipProperty("Resolution")))
                size = (int(res.group(1)), int(res.group(2))) if res else None
                picture = {}
                if preset == "Original":
                    kbps = re.sub(r"[^\d]", "", str(mpi.GetClipProperty("Bit Rate") or ""))
                    picture["VideoQuality"] = int(kbps) if kbps and ("264" in codec or "265" in codec) else "Best"
                    if "10" in str(mpi.GetClipProperty("Bit Depth")) and "265" in codec:
                        picture["EncodingProfile"] = "Main10"
                else:
                    picture["VideoQuality"] = "Best"
                if preset == "ProRes 4444":
                    picture.update({"ExportAlpha": True, "AlphaMode": 1})  # 1 = straight alpha
                size, picture, chosen = export_options(cfg.get("export"), mpi, tl, size, picture)
                alpha = bool(picture.get("ExportAlpha"))
                step(step="applying render settings", detail="range %d-%d, size %s, settings %s" % (
                    start, end - 1, size, json.dumps(dict(needed, **picture), default=str)))
                apply_settings(project, tl, needed, size, picture, name, log, chosen, refused)
                step(step="adding the render job")
                job = project.AddRenderJob()
                if not job or not project.StartRendering([job], False):
                    raise RuntimeError("Could not start the render for %s." % name)
                step(step="rendering")
                log("[%d/%d] Rendering %s ..." % (n, total, name))
                waited = time.time()
                while project.IsRenderingInProgress():
                    if CANCEL.is_set():
                        project.StopRendering()
                        check_cancel()
                    time.sleep(0.5)
                stats.rendering += time.time() - waited
                check_cancel()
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
                    raise BadRender("%s %s. Expected the %d frames %d-%d of the timeline at %s fps. The file was deleted and the export stopped, "
                                    "because every clip after it would come out the same way. Check Settings > Video > Frame rate is Auto." % (
                                        name, "; ".join(problems), end - start, start, end - 1, timeline_rate(tl)))
                elif problems:
                    log("Note: %s %s (you chose a different frame rate)." % (name, "; ".join(problems)))
                versions[info["id"]] = version
                sidecar = {"id": info["id"], "version": version, "file": name + "." + ext, "fps": fps,
                           "totalFrames": end - start, "source": clip["path"],
                           "sourceStartFrame": it.GetSourceStartFrame(), "sourceEndFrame": it.GetSourceEndFrame(),
                           "disabled": clip.get("disabled", ""), "verified": bool(added) and not problems}
                with open(os.path.join(folder, name + ".orbit.json"), "w", encoding="utf-8") as f:
                    json.dump(sidecar, f, indent=2)
                done += 1
                if clip.get("disabled"):
                    notes[base(name + "." + ext)] = "disabled(%s)" % clip["disabled"]
                while switched:
                    switched.pop().SetClipEnabled(False)
                rendered.append(os.path.join(folder, name + "." + ext))
                failed_in_row = 0
            except Stopped:
                while switched:
                    switched.pop().SetClipEnabled(False)
                if target and os.path.isfile(target):
                    os.remove(target)  # the render was cut off, so the file is not whole
                log("STOPPED by you at clip %d of %d (%s). %d clips were exported before that; nothing after it was." % (
                    n, total, by_id[info["id"]]["label"], done))
                raise
            except Exception as exc:
                while switched:
                    switched.pop().SetClipEnabled(False)
                if target and os.path.isfile(target):
                    os.remove(target)  # a half-made render would block the next try
                label = by_id[info["id"]]["label"]
                failed.append(label)
                failed_in_row += 3 if isinstance(exc, BadRender) else 1
                log("FAILED [%d/%d]: %s\n%s" % (n, total, label, describe(exc, resolve, cfg)))
                if failed_in_row >= 3:
                    log("Stopping: %s." % ("a render did not match its clip" if isinstance(exc, BadRender) else "three clips in a row failed"))
                    break
    finally:
        while switched:
            switched.pop().SetClipEnabled(False)
        for (kind, i), state in enabled.items():
            tl.SetTrackEnable(kind, i, state)
        try:
            os.rmdir(folder)   # only succeeds when nothing was exported into it
        except OSError:
            pass
        log(stats.report())   # also after a stop or a failure, so a slow run explains itself
    for what, names in refused.items():
        log("Note: Resolve used its own setting instead of %s for %d clips." % (what, len(names)))
    log("Done. %d clips exported to %s" % (done, folder))
    if rendered:
        log("Every file was checked against its clip: %d of %d have the exact frame count and rate." % (done - len(suspect), done))
    if suspect:
        log("CHECK THESE RENDERS (%d): %s" % (len(suspect), ", ".join(suspect)))
    if failed:
        log("NOT EXPORTED (%d): %s" % (len(failed), ", ".join(failed)))


THEMES = [("Violet", "#7b8cff"), ("Pink", "#ff6b8a"), ("Dark red", "#710000"), ("Blood red", "#e5383b"), ("Orange", "#ff8a5b"),
          ("Gold", "#f2c14e"), ("Green", "#9bd65b"), ("Teal", "#3fd0a4"), ("Blue", "#4cc2ff"), ("Purple", "#c18cff")]


ACTIONS = ("importXml", "relayer", "exportTimeline", "exportSelected", "save", "saveVideo", "resetLog")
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

    def button(ident, label, weight=0):
        return ui.Button({"ID": ident, "Text": label, "Weight": weight})

    def option_rows(options):
        rows = []
        for key, label, kind, hint in options:
            if kind is True:
                widget = ui.CheckBox({"ID": "x_" + key, "Text": hint, "Checked": bool(cfg["export"][key])})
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
                    text("<b>2. Relayer</b>  Puts every clip on V1 with a gap between them, on a copy of the timeline."),
                    button("relayer", "Relayer"),
                    text("<b>3. Grade</b>  Grade the relayered timeline shot by shot."),
                    text("<b>4. Export</b>  Renders each clip on its own into a new timestamped folder."),
                    text("<small>Export Selected Clips: press I and O on the timeline first. Every clip touching that range is exported.</small>"),
                    ui.HGroup({"Weight": 0, "Spacing": 6}, [button("exportTimeline", "Export Timeline", 1),
                                                            button("exportSelected", "Export Selected Clips", 1)]),
                    ui.HGroup({"Weight": 0, "Spacing": 6}, [button("openFolder", "Open Folder", 1), button("stop", "STOP", 1)]),
                    # The log lives on this page so it fills all the space under the buttons. It is not read-only so Ctrl+C always works.
                    ui.TextEdit({"ID": "log", "ReadOnly": False, "Weight": 1,
                                 "PlaceholderText": "Results and warnings show up here."})]),
                ui.VGroup({"Spacing": 6}, [
                    row("Gap between clips", field("gap")),
                    text("<small>Seconds of empty space between clips on the relayered timeline.</small>"),
                    row("Video folder", field("video"), button("browseVideo", "Browse")),
                    row("File name", field("template")),
                    text("You can use {name} {version} {timeline} {date}"),
                    ui.HGroup({"Weight": 0}, [ui.Label({"ID": "themeLabel", "Text": "Theme color", "MinimumSize": [150, 0], "Weight": 0}),
                                               ui.ComboBox({"ID": "swatch"}), field("theme")]),
                    row("Log file", ui.LineEdit({"ID": "logPath", "Text": log_file(), "ReadOnly": True})),
                    ui.HGroup({"Weight": 0}, [button("resetLog", "Reset Path"), button("clearLog", "Clear Log"), ui.HGap(0, 1)]),
                    button("save", "Save settings"), status("statusSettings"), ui.VGap(0, 1)]),
                ui.VGroup({"Spacing": 6}, [
                    row("Export preset", ui.ComboBox({"ID": "preset"})),
                    text("", ID="note")] + option_rows(VIDEO_OPTIONS) + [
                    button("saveVideo", "Save settings"), button("resetVideo", "Reset video options"),
                    status("statusVideo"), ui.VGap(0, 1)])]),
        ]))
    ui_items = win.GetItems()
    for t in ("Main", "Settings", "Video"):
        ui_items["tabs"].AddTab(t)
    for key, label, kind, hint in VIDEO_OPTIONS:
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

    main_thread = threading.get_ident()
    waiting = collections.deque()   # lines from the export thread, shown by the timer on the panel's own thread
    worker = {"thread": None}

    def running():
        return bool(worker["thread"] and worker["thread"].is_alive())

    def show(msg, latest=None):
        box = ui_items["log"]
        try:
            box.Append(str(msg).rstrip("\n"))   # adds at the end, keeps a selection, and follows the newest line
        except Exception:
            box.PlainText = box.PlainText + msg + "\n"
        for follow in ("MoveCursor", "ScrollToBottom", "EnsureCursorVisible"):   # whichever this Resolve has
            try:
                getattr(box, follow)("End") if follow == "MoveCursor" else getattr(box, follow)()
            except Exception:
                pass
        last = str(latest if latest is not None else msg).strip().split("\n")[0]  # the other tabs show the latest message in one line
        for ident in ("statusSettings", "statusVideo"):
            ui_items[ident].Text = last

    def drain(ev=None):
        batch = []
        while waiting:
            item = waiting.popleft()
            if callable(item):   # something for the panel's own thread to do, in order
                if batch:
                    show("\n".join(batch), batch[-1])
                    batch = []
                item()
            else:
                batch.append(item)
        if batch:
            show("\n".join(batch), batch[-1])   # one screen update for every line waiting, not one each

    def log(msg):
        write_log(msg)   # orbit_log.txt is always current, even if the panel's timer is not
        if threading.get_ident() == main_thread:
            drain()
            show(msg)
        else:
            waiting.append(msg)

    def gather():
        for k in ("gap", "video", "template", "theme"):
            cfg[k] = ui_items[k].Text.strip()
        cfg["preset"] = ui_items["preset"].CurrentText or cfg["preset"]
        for key, label, kind, hint in VIDEO_OPTIONS:
            widget = ui_items["x_" + key]
            if kind is True:
                cfg["export"][key] = bool(widget.Checked)
            elif isinstance(kind, list):
                cfg["export"][key] = widget.CurrentText or EXPORT_DEFAULTS[key]
            else:
                cfg["export"][key] = widget.Text.strip()
        try:
            if float(cfg["gap"]) < 0:
                raise ValueError
        except ValueError:
            raise RuntimeError("Gap between clips must be a number of seconds, such as 1.0. You typed '%s'." % cfg["gap"])
        save_config(cfg)
        apply_theme(cfg["theme"])
        ui_items["themeLabel"].Text = "Theme color (Default)" if cfg["theme"].lower() == DEFAULTS["theme"] else "Theme color"

    def apply_theme(accent):
        win.StyleSheet = style_for(accent)
        for ident in ACTIONS:
            ui_items[ident].StyleSheet = style_for(accent, BUTTON)
        ui_items["stop"].StyleSheet = style_for("#c62828", BUTTON)         # always red, whatever the theme
        ui_items["openFolder"].StyleSheet = style_for("#5a5e69", BUTTON)   # always grey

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
            if busy():
                return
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
            start = nearest_folder(ui_items[key].Text.strip() or ui_items[key].PlaceholderText or "") or PROJECTS
            chosen = fusion.RequestDir(start)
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
    def launch(name, call, after=None):
        """Run `call` on its own thread so the panel can still hear STOP. The first line is shown at once, before
        anything slow, so nobody presses a button twice."""
        msg = "Pressed: %s. Orbit is working. Wait for Finished or Stopped before pressing anything else." % name
        write_log(msg)
        show(msg)
        CANCEL.clear()

        def work():
            try:
                timed(name, call, log)
            except Stopped:
                pass   # export_clips already said where it stopped
            except Exception as exc:
                log("STOPPED: %s" % describe(exc, resolve, cfg))
            finally:
                CANCEL.clear()
                if after:
                    waiting.append(after)
        worker["thread"] = threading.Thread(target=work, daemon=True)
        worker["thread"].start()
        try:
            timer.Start()
        except Exception:
            pass

    def busy():
        drain()
        if running():
            log("Orbit is already working. Wait for it to finish, or press STOP.")
            return True
        return False

    def start_export(selected):
        def handler(ev):
            if busy():
                return
            ui_items["log"].PlainText = ""
            try:
                gather()
            except Exception as exc:
                log("STOPPED: %s" % describe(exc, resolve, cfg))
                return
            launch("Export selected clips" if selected else "Export graded clips",
                   lambda: export_clips(resolve, cfg, log, selected))
        return handler

    def start_relayer(ev):
        if busy():
            return
        ui_items["log"].PlainText = ""
        try:
            gather()
        except Exception as exc:
            log("STOPPED: %s" % describe(exc, resolve, cfg))
            return
        launch("Relayer", lambda: relayer(resolve, cfg, log))

    def stop(ev):
        drain()
        if not running():
            log("Nothing is running.")
            return
        CANCEL.set()   # every step checks this before it starts
        try:
            resolve.GetProjectManager().GetCurrentProject().StopRendering()   # and the render in progress ends now
        except Exception:
            pass
        log("STOP pressed. Cancelling the render in progress; nothing further will start.")

    win.On.relayer.Clicked = start_relayer
    win.On.exportTimeline.Clicked = start_export(False)
    win.On.exportSelected.Clicked = start_export(True)
    win.On.stop.Clicked = stop

    def open_folder(ev):
        """Show the latest graded export in File Explorer."""
        try:
            last = read_last()
            target = (nearest_folder(last.get("graded", "")) or nearest_folder(last.get("gradedRoot", ""))
                      or nearest_folder(ui_items["video"].Text.strip()) or nearest_folder(ui_items["video"].PlaceholderText))
            if not target:
                log("No graded folder yet. Export first.")
                return
            os.startfile(target) if hasattr(os, "startfile") else None
            log("Opened %s" % target)
        except Exception as exc:
            log("STOPPED: %s" % describe(exc, resolve, cfg))
    win.On.openFolder.Clicked = open_folder
    win.On.save.Clicked = run(None)
    win.On.clearLog.Clicked = run(clear_log, "Clear log")

    def reset_log(ev):
        """Put orbit_log.txt back in the default folder. The Premiere panel follows. The old file stays where it was."""
        try:
            before = log_file()
            reset_log_folder()
            ui_items["logPath"].Text = log_file()
            log("Log file path reset to %s%s" % (log_file(), "\nThe old log stays at %s." % before if before != log_file() else ""))
        except Exception as exc:
            log("STOPPED: %s" % describe(exc, resolve, cfg))
    win.On.resetLog.Clicked = reset_log
    win.On.saveVideo.Clicked = run(None)
    win.On.resetVideo.Clicked = reset(VIDEO_OPTIONS)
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
        if busy():
            return
        ui_items["log"].PlainText = ""
        try:
            gather()
            os.makedirs(PROJECTS, exist_ok=True)
            last = read_last()   # the last export's folder first, then the folder above it
            start = nearest_folder(last.get("xml", "")) or nearest_folder(last.get("xmlRoot", "")) or PROJECTS
            chosen = fusion.RequestFile(start, "", {"FReqS_Title": "Pick the XML from Premiere",
                                                       "FReqS_Filter": "XML files (*.xml)|*.xml"})
            if chosen:
                launch("Import XML", lambda: import_xml(resolve, cfg, log, str(chosen)), after=show_defaults)
        except Exception as exc:
            log("STOPPED: %s" % describe(exc, resolve, cfg))

    win.On.importXml.Clicked = pick_xml
    try:   # shows the export's log lines as they happen
        timer = ui.Timer({"ID": "pump", "Interval": 300})
        disp.On.Timeout = drain
    except Exception:
        class _Idle:
            def Start(self): pass
        timer = _Idle()
    apply_theme(cfg["theme"])
    show_defaults()
    write_log("=" * 20 + " Resolve panel opened (Orbit %s) " % VERSION + "=" * 20)
    win.Show()
    disp.RunLoop()
    write_log("=" * 20 + " Resolve panel closed " + "=" * 20)
    flush_log()
    win.Hide()


if "resolve" in globals():
    main(globals()["resolve"], globals().get("fusion") or globals()["resolve"].Fusion(), globals()["bmd"])
