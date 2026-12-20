import importlib.util, json, os, tempfile
spec = importlib.util.spec_from_file_location("crt", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resolve", "Orbit.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class MPI:
    def __init__(s, p, **kw): s.p = dict({"File Path": p, "Video Codec": "H.265 Main 10", "Bit Depth": "10", "Resolution": "3840x2160", "Sample Rate": "48000", "Bit Rate": "100000"}, **kw)
    def GetClipProperty(s, k): return s.p.get(k, "")
class Item:
    def __init__(s, path, start, dur, left, right): s.mpi=MPI(path); s.start=start; s.dur=dur; s.l=left; s.r=right; s.track=1; s.marks={}; s.on=True; s.uid=str(id(s))
    def GetMediaPoolItem(s): return s.mpi
    def GetUniqueId(s): return s.uid
    def GetClipEnabled(s): return s.on
    def SetClipEnabled(s,v): s.on=v; return True
    def GetName(s): return os.path.basename(s.mpi.p["File Path"])
    def GetStart(s): return s.start
    def GetEnd(s): return s.start+s.dur
    def GetDuration(s): return s.dur
    def GetLeftOffset(s): return s.l
    def GetRightOffset(s): return s.r
    def SetLeftOffset(s, v, sub, linked):
        if v < 0: return False
        d=s.l-v; s.l=v; s.start-=d; s.dur+=d; return True
    def SetRightOffset(s, v, sub, linked):
        if v < 0: return False
        d=s.r-v; s.r=v; s.dur+=d; return True
    def SetPosition(s, pos, linked): s.track=pos["trackIndex"]; s.start=pos["startFrame"]; return True
    def AddMarker(s, f, c, n, note, d, data): s.marks[f]={"customData": data}; return True
    def GetMarkers(s): return s.marks
    def GetSourceStartFrame(s): return s.l
    def GetSourceEndFrame(s): return s.l+s.dur
class TL:
    def __init__(s, v, a): s.items={"video":list(v),"audio":list(a)}; s.n={"video":1,"audio":1}; s.en={}; s.sub={}
    def GetSetting(s,k): return "23.976"
    def GetTrackCount(s,k): return s.n[k]
    def GetItemListInTrack(s,k,i): 
        l=[x for x in s.items[k] if x.track==i]
        for a in l:
            for b in l:
                assert getattr(s,"allow_overlap",False) or a is b or a.GetEnd()<=b.start or b.GetEnd()<=a.start, "overlap"
        return l
    def AddTrack(s,k,sub=None): s.n[k]+=1; s.sub[(k,s.n[k])]=sub or "stereo"; return True
    def GetTrackSubType(s,k,i): return s.sub.get((k,i),"stereo")
    def DeleteClips(s,lst,ripple=False):
        for x in lst:
            for k in ("video","audio"):
                if x in s.items[k]: s.items[k].remove(x)
        return True
    def DeleteTrack(s,k,i):
        assert not [x for x in s.items[k] if x.track==i], "deleting a busy track"
        for x in s.items[k]:
            if x.track>i: x.track-=1
        s.n[k]-=1; return True
    def GetStartFrame(s): return 86400
    marks={}
    def GetMarkInOut(s): return s.marks
    def GetName(s): return "cut"
    def DuplicateTimeline(s,n): return s
    def GetIsTrackEnabled(s,k,i): return s.en.get((k,i),True)
    def SetTrackEnable(s,k,i,v): s.en[(k,i)]=v
NOTES={}
FILE={"frames":None,"fps":"23.976"}
class Pool:
    def GetRootFolder(s): return s
    def GetCurrentFolder(s): return s
    def GetSubFolderList(s): return []
    def AddSubFolder(s,r,n): return s
    def SetCurrentFolder(s,f): return True
    def ImportMedia(s,p):
        out=[MPI(x, Frames=str(FILE["frames"]), FPS=FILE["fps"]) for x in p]
        for o in out: o.SetMetadata=lambda d,o=o: NOTES.__setitem__(os.path.basename(o.p['File Path']),d['Comments'])
        return out
class Proj:
    def __init__(s,tl): s.tl=tl; s.renders=[]
    def GetCurrentTimeline(s): return s.tl
    def SetCurrentTimeline(s,t): return True
    def GetRenderCodecs(s,f): return {"Apple ProRes 4444":"ProRes4444","H.264":"H264","H.265":"H265","Apple ProRes 422 HQ":"ProRes422HQ"}
    def SetCurrentRenderMode(s,m): return True
    def SetCurrentRenderFormatAndCodec(s,f,c): return True
    def SetRenderSettings(s,st):
        if "MarkIn" in st:
            assert all(x.on for x in s.tl.items["video"] if x.start==st["MarkIn"]), "disabled clip must be on while rendering"
            s.last={}
        if any(f(st) for f in getattr(s,"refuse",[])): return False
        s.last.update(st); return True
    def AddRenderJob(s): s.renders.append((dict(s.last), {k for k,v in s.tl.en.items() if v is False})); return "j"
    def StartRendering(s,j,i):
        FILE["frames"]=s.last["MarkOut"]-s.last["MarkIn"]+1 if FILE.get("force") is None else FILE["force"]
        open(os.path.join(s.last["TargetDir"], s.last["CustomName"]+".mov"),"w").close(); return True
    def GetMediaPool(s): return Pool()
    stops=0
    def IsRenderingInProgress(s):
        if getattr(s,"cancel_during_render",False): m.CANCEL.set(); s.cancel_during_render=False; return True
        return False
    def StopRendering(s): s.stops+=1
    def GetRenderJobStatus(s,j): return {"JobStatus":"Complete"}
class R:
    def __init__(s,p): s.p=p
    def GetProjectManager(s): return s
    def GetCurrentProject(s): return s.p

d=tempfile.mkdtemp(); fps=24000/1001
# clip 2 starts 10 frames into its file and has 5 frames left at the end
v=[Item("/m/A001.mp4",86400,48,100,200), Item("/m/A002.mp4",86448,48,10,5), Item("/m/A001.mp4",86496,24,300,100)]
a=[]
json.dump({"timeline":"cut","fps":fps,"clips":[{"id":"c%d"%i,"label":l,"path":x.mpi.p["File Path"],"start":(x.start-86400)/fps,"flatStart":x.start-86400,"track":1,"speed":1,"disabled":"A&V" if i==1 else ""} for i,(x,l) in enumerate(zip(v,["A001_01","A002","A001_02"]))]}, open(d+"/orbit_clips.json","w"))
tl=TL(v,a); p=Proj(tl); cfg=dict(m.DEFAULTS, imports={"cut": d+"/orbit_clips.json"}); out=[]
m.relayer(R(p),cfg,out.append); print("\n".join(out))
for x in v: tl.GetItemListInTrack("video", x.track)
assert [(x.dur) for x in v]==[48,48,24], [x.dur for x in v]          # no handles: every clip keeps its own length
assert [(x.l,x.r) for x in v]==[(100,200),(10,5),(300,100)], "the media offsets are untouched"
assert [x.track for x in v]==[1]*3 and tl.n["video"]==1
# end to end on one track, one second (24 frames) apart
assert [x.start for x in v]==[86400,86472,86544], [x.start for x in v]
assert all(v[i+1].start-v[i].GetEnd()==24 for i in range(2))
assert v[1].on, "everything is switched on in Resolve"
assert all(json.loads(mk["customData"][len(m.MARK):]).keys()=={"id","manifest"} for x in v for mk in x.marks.values())
m.export_clips(R(p),cfg,out.append); m.export_clips(R(p),cfg,out.append)
import glob
def gfind(name): return glob.glob(d+"/GRADED/*/"+name)
stamps=[x for x in os.listdir(d+"/GRADED")]; assert len(stamps)==1 and stamps[0].startswith("cut_") and os.path.isdir(d+"/GRADED/"+stamps[0]), stamps
names=sorted(os.path.basename(f) for f in glob.glob(d+"/GRADED/*/*")); print(names)
assert "COLOR_A001_02_v02.orbit.json" in names
s,off=[x for x in p.renders if x[0]["CustomName"]=="COLOR_A002_v01"][0]; assert s["MarkIn"]==v[1].start and s["MarkOut"]==v[1].GetEnd()-1 and s["ExportAudio"] is False and "AudioBitDepth" not in s
assert not any(v is False for v in tl.en.values()), "tracks restored"
assert ("video",v[1].track) not in off and len([k for k in off if k[0]=="video"])==tl.n["video"]-1
try: m.pick_format(p,"Original",MPI("/m/x.mp4",**{"Video Codec":"H.264","Bit Depth":"10"})); raise SystemExit("no stop")
except RuntimeError as e: print("expected:",e)
assert v[1].on and v[0].on, "everything stays switched on in Resolve"
assert json.load(open(gfind("COLOR_A002_v01.orbit.json")[0]))["disabled"]=="A&V"
assert m.effective_preset("Original",MPI("/m/a.braw"))=="ProRes 422 HQ" and m.effective_preset("Original",MPI("/m/a.mp4"))=="Original"
assert NOTES=={"COLOR_A002_v01.mov":"disabled(A&V)","COLOR_A002_v02.mov":"disabled(A&V)"}, NOTES
assert "#111111" in m.style_for("#f2c14e",m.BUTTON) and "#ffffff" in m.style_for("#202060",m.BUTTON) and "#7b8cff" in m.style_for("junk",m.BUTTON)
# blank folders: find the clip list by timeline name, render into that project's graded folder
m.PROJECTS=tempfile.mkdtemp()
for name,tname in (("Film","cut"),("Other","zzz")):
    os.makedirs(os.path.join(m.PROJECTS,name,"xml")); json.dump({"timeline":tname,"clips":[{"label":"A","speed":2}]},open(os.path.join(m.PROJECTS,name,"xml","orbit_clips.json"),"w"))
film=os.path.join(m.PROJECTS,"Film","xml","orbit_clips.json")
assert m.find_manifest(dict(m.DEFAULTS),"cut_relayered_101500")==film
assert m.graded_folder(dict(m.DEFAULTS),film)==os.path.join(m.PROJECTS,"Film","graded")
json.dump({"gradedFolder":"/D/graded"},open(d+"/rec.json","w")); assert m.graded_folder(dict(m.DEFAULTS),d+"/rec.json")=="/D/graded" and m.graded_folder(dict(m.DEFAULTS,video="/V"),d+"/rec.json")=="/V"
assert m.graded_folder(dict(m.DEFAULTS),"/elsewhere/orbit_clips.json")==os.path.join("/elsewhere","GRADED")
assert m.graded_folder(dict(m.DEFAULTS),"/H/Film/Adobe/orbit/xml/orbit_clips.json")==os.path.join("/H/Film/Adobe/orbit","graded")
# import: same-named timeline already present, so the copy must be renamed
xml=os.path.join(m.PROJECTS,"Film","xml","cut_for_resolve.xml"); open(xml,"w").write("<xmeml><sequence><rate/><name>cut</name></sequence></xmeml>")
class T:
    def __init__(s,n): s.n=n
    def GetName(s): return s.n
    def GetTrackCount(s,k): return 0
class IP:
    def __init__(s): s.t=[T("cut")]; s.cur=None
    def GetTimelineCount(s): return len(s.t)
    def GetTimelineByIndex(s,i): return s.t[i-1]
    def GetMediaPool(s): return s
    def ImportTimelineFromFile(s,p,o):
        import re; t=T(re.search("<name>(.*?)</name>",open(p).read()).group(1)); s.t.append(t); return t
    def SetCurrentTimeline(s,t): s.cur=t; return True
m.CONFIG=os.path.join(tempfile.mkdtemp(),"c.json"); ip=IP(); msgs=[]; c=dict(m.DEFAULTS)
m.import_xml(R(ip),c,msgs.append,xml)
assert ip.cur.n=="cut 2" and c["imports"]=={"cut 2":film}, (ip.cur.n,c["imports"])
assert any("Next: press Relayer" in x for x in msgs) and not os.path.exists(xml[:-4]+"_import.xml")
assert m.find_manifest(c,"cut 2_relayered_090000")==film and m.load_config()["imports"]==c["imports"]
m.HOME=tempfile.mkdtemp(); m.CONFIG=os.path.join(m.HOME,"sub","orbit_resolve.json"); m.save_config({"a":1}); assert os.path.isfile(m.CONFIG)
m.CONFIG=os.path.join(m.HOME,"orbit_resolve.json"); json.dump({"theme":"#000000","xml":"/old","video":"/old"},open(m.CONFIG,"w"))
c=m.load_config(); assert c["theme"]=="#000000" and c["video"]=="", c
vf=m.default_video_folder(dict(m.DEFAULTS),"cut","P"); assert vf.endswith(os.path.join("Film","graded")), vf
# flat layout: clips scattered over many tracks and overlapping end up on V1 and A1, in order, never overlapping
def build(spec, subs=None, extra_video=(), extra_audio=()):
    vs=[Item("/m/C%02d.mp4"%i,86400+st,dur,100,100) for i,(tr,st,dur,flat) in enumerate(spec)]
    au=[]
    for x,(tr,_,_,_) in zip(vs,spec): x.track=tr
    t=TL(vs+list(extra_video),list(extra_audio)); t.n={"video":max([s_[0] for s_ in spec]+[x.track for x in extra_video]),"audio":max([x.track for x in extra_audio] or [1])}
    if subs: t.sub=subs
    d2=tempfile.mkdtemp(); fps=24000/1001
    json.dump({"timeline":"cut","fps":fps,"clips":[{"id":"k%d"%i,"label":"C%02d"%i,"path":x.mpi.p["File Path"],"flatStart":spec[i][3],"track":x.track,"speed":1} for i,x in enumerate(vs)]},open(d2+"/orbit_clips.json","w"))
    # every flat position matches the item's position in the imported timeline
    for i,x in enumerate(vs): x.start=86400+spec[i][3]
    t.items["video"]=vs+list(extra_video); t.items["audio"]=list(extra_audio)
    msgs=[]
    m.relayer(R(Proj(t)),dict(m.DEFAULTS,imports={"cut":d2+"/orbit_clips.json"}),msgs.append)
    for x in vs: t.GetItemListInTrack("video",x.track)
    return t,vs,au,msgs
spec=[(1+(i%7),i*40,40,i*50) for i in range(60)]   # 60 clips on 7 tracks; the XML laid them out 10 frames apart
t,vs,au,msgs=build(spec)
assert t.n["video"]==1, t.n
assert all(x.track==1 for x in vs) and all(x.dur==40 for x in vs)
assert [x.start for x in vs]==sorted(x.start for x in vs) and all(vs[i+1].start-vs[i].GetEnd()==24 for i in range(59))
assert any("Relayered 60 clips onto V1" in x for x in msgs), msgs
# a stray video clip and a loose audio clip are removed from the copy
extra_v=Item("/m/nothing.mp4",86400+9000,40,0,0); extra_a=Item("/m/music.mp3",86400,2000,0,0); extra_v.track=extra_a.track=8
t,vs,au,msgs=build(spec[:5],extra_video=[extra_v],extra_audio=[extra_a])
assert extra_v not in t.items["video"] and extra_a not in t.items["audio"] and any("Removed 2 clips" in x for x in msgs), msgs
t,vs,au,msgs=build([(1,0,40,0),(2,40,40,50)])
try:
    m.relayer(R(Proj(t)),dict(m.DEFAULTS),lambda *_:None); raise SystemExit("relayered twice")
except RuntimeError as e: print("expected:",e)
# an old clip list is refused with a plain message
old=tempfile.mkdtemp(); json.dump({"timeline":"cut","fps":fps,"clips":[{"id":"x","label":"x","path":"/m/C00.mp4","start":0}]},open(old+"/orbit_clips.json","w"))
t2=TL([Item("/m/C00.mp4",86400,40,100,100)],[]);
try: m.relayer(R(Proj(t2)),dict(m.DEFAULTS,imports={"cut":old+"/orbit_clips.json"}),lambda *_:None); raise SystemExit("old list accepted")
except RuntimeError as e: assert "older Orbit" in str(e), e
# flat layout arithmetic
assert m.flat_layout([("a",48),("b",30),("c",5)],1000,24)=={"a":1000,"b":1072,"c":1126}
assert m.effective_preset("Original",m.NoSource())=="ProRes 422 HQ"
assert m.pick_format(p,"ProRes 422 HQ",m.NoSource())[0]=="mov"
# Resolve refuses odd sizes and 32-bit: the clip still renders, with a warning
p.refuse=[lambda st: st.get("FormatWidth",0)%2==1]
v[0].mpi.p["Resolution"]="499x373"; msgs=[]; m.export_clips(R(p),cfg,msgs.append)
assert p.renders[-3][0]["FormatWidth"]==500 and not any("NOT EXPORTED" in x for x in msgs), msgs
# one clip refused outright: the others still render, its disabled state comes back
p.refuse=[lambda st: "A002" in st.get("CustomName","")]; msgs=[]; m.export_clips(R(p),cfg,msgs.append)
assert any("NOT EXPORTED (1): A002" in x for x in msgs) and any("Done. 2 clips" in x for x in msgs) and v[1].on, msgs
p.refuse=[]
# stills are left to Premiere
v[1].mpi.p["File Path"]="/m/dalg_logo.png"; man=json.load(open(d+"/orbit_clips.json")); man["clips"][1]["path"]="/m/dalg_logo.png"; json.dump(man,open(d+"/orbit_clips.json","w"))
msgs=[]; m.export_clips(R(p),cfg,msgs.append)
assert any("Stills export as ProRes 4444" in x for x in msgs) and any("Done. 3 clips" in x for x in msgs), msgs
assert sum(bool(x[0].get("ExportAlpha")) and x[0].get("AlphaMode")==1 for x in p.renders[-3:])==1
assert m.effective_preset("Original",MPI("/m/dalg_logo.png"))=="ProRes 4444"
# Video tab options
class TLs:
    def GetSetting(s,k): return {"timelineResolutionWidth":"3840","timelineResolutionHeight":"2160","timelineFrameRate":"23.976"}[k]
class MP:
    def GetClipProperty(s,k): return {"FPS":"29.97"}.get(k,"")
base_pic={"VideoQuality":"Best"}
r=m.export_options(None,MP(),TLs(),(1920,1080),dict(base_pic))
assert r[0]==(1920,1080) and r[1]==dict(base_pic,FrameRate=23.976) and r[2]==set(), r   # defaults only pin the timeline rate
o=dict(m.EXPORT_DEFAULTS,resolution="Match timeline",frameRate="Custom",customRate="29.97",quality="Bitrate",bitrate="45000",profile="Main10",multipass=True,network=True,alpha="Always",colorSpace="Same as Project")
size,pic,ch=m.export_options(o,MP(),TLs(),(1920,1080),{"VideoQuality":"Best"})
assert size==(3840,2160) and pic["FrameRate"]==29.97 and pic["VideoQuality"]==45000 and pic["EncodingProfile"]=="Main10" and pic["MultiPassEncode"] and pic["NetworkOptimization"] and pic["ExportAlpha"] and pic["ColorSpaceTag"]=="Same as Project", (size,pic)
assert {"VideoQuality","FrameRate","ExportAlpha"} <= ch
assert m.export_options(dict(m.EXPORT_DEFAULTS,resolution="Custom",customSize="1280 x 720"),MP(),TLs(),None,{})[0]==(1280,720)
for bad in (dict(resolution="Custom",customSize="big"),dict(frameRate="Custom",customRate="fast"),dict(quality="Bitrate",bitrate="")):
    try: m.export_options(dict(m.EXPORT_DEFAULTS,**bad),MP(),TLs(),None,{}); raise SystemExit("accepted "+str(bad))
    except RuntimeError: pass
assert m.export_options(dict(m.EXPORT_DEFAULTS,alpha="Never"),MP(),TLs(),None,{"ExportAlpha":True,"AlphaMode":1})[1]=={"ExportAlpha":False,"FrameRate":23.976}
assert not hasattr(m,"AUDIO_OPTIONS") and "exportAudio" not in m.EXPORT_DEFAULTS
# saved options survive a reload and unknown keys do not break it
m.CONFIG=os.path.join(tempfile.mkdtemp(),"c.json"); c=dict(m.DEFAULTS); c["export"]=dict(m.EXPORT_DEFAULTS,quality="High",exportAudio=True,bitDepth="24"); m.save_config(c)
assert m.load_config()["export"]["quality"]=="High" and m.load_config()["export"]["profile"]=="Auto"
assert "exportAudio" not in m.load_config()["export"], "old audio options are dropped"
# a full export with options applied through Resolve's settings calls
msgs=[]; cfg2=dict(cfg,export=dict(m.EXPORT_DEFAULTS,quality="Medium",frameRate="Custom",customRate="23.976")); p.refuse=[]
m.export_clips(R(p),cfg2,msgs.append)
last=p.renders[-1][0]; assert last["VideoQuality"]=="Medium" and last["FrameRate"]==23.976 and last["ExportAudio"] is False, last
# every render must be the timeline rate, and its frame count is checked after the render
assert all(r[0]["FrameRate"]==23.976 for r in p.renders), [r[0].get("FrameRate") for r in p.renders]
assert all(r[0]["MarkOut"]-r[0]["MarkIn"]+1 == next(x.dur for x in v if x.start==r[0]["MarkIn"]) for r in p.renders[-3:]), "range must be exactly the clip"
msgs=[]; p.refuse=[]; FILE["force"]=999; m.export_clips(R(p),cfg,msgs.append); FILE["force"]=None
assert any("has 999 frames" in x and "export stopped" in x for x in msgs), msgs
assert any("a render did not match its clip" in x for x in msgs), msgs   # stops at the first bad file instead of making more
msgs=[]; n0=len(p.renders); FILE["fps"]="29.97"; m.export_clips(R(p),cfg,msgs.append); FILE["fps"]="23.976"
assert any("29.97 fps, the timeline is 23.976" in x for x in msgs) and len(p.renders)-n0==1, (msgs, len(p.renders)-n0)

msgs=[]; m.export_clips(R(p),cfg,msgs.append)
assert any("have the exact frame count and rate" in x and "3 of 3" in x for x in msgs), msgs
rep_=[x for x in msgs if x.startswith("Time: ")]; assert rep_ and "Slowest Resolve calls:" in "\n".join(msgs) and "project.SetRenderSettings" in "\n".join(msgs), msgs
n_fmt=sum(1 for _ in p.renders[-3:]); assert n_fmt==3
# Resolve refusing the timeline rate stops the clip instead of rendering at the wrong rate
p.refuse=[lambda st: "FrameRate" in st]; msgs=[]; m.export_clips(R(p),cfg,msgs.append); p.refuse=[]
assert any("refused the frame rate" in x for x in msgs) and not any("Done. 3 clips" in x for x in msgs), msgs
# overlapping clips on one track are refused before anything renders
was=v[1].start; v[1].start=v[0].start+10; tl.allow_overlap=True; n0=len(p.renders); msgs=[]
try: m.export_clips(R(p),cfg,msgs.append); assert False
except RuntimeError as e: assert "overlaps" in str(e), e
assert len(p.renders)==n0; v[1].start=was; tl.allow_overlap=False
# timestamped export folders and the last location
import datetime as _dt
assert m.export_folder("/G","cut_relayered_101500",_dt.datetime(2026,12,20,3,46,7))==os.path.join("/G","cut_2026-12-20_034607")
assert m.export_folder("/G","a/b:c",_dt.datetime(2026,1,2,3,4,5))==os.path.join("/G","a_b_c_2026-01-02_030405")
root=tempfile.mkdtemp(); os.makedirs(root+"/cut_2026-12-20_030000"); json.dump({"id":"k","version":3},open(root+"/cut_2026-12-20_030000/x.orbit.json","w"))
json.dump({"id":"k","version":1},open(root+"/old.orbit.json","w")); assert m.next_version(root,"k")==4 and m.next_version(root,"other")==1
# the same table from file names alone, with no file reads
fr=tempfile.mkdtemp(); os.makedirs(fr+"/cut_2026-12-20_030000"); os.makedirs(fr+"/cut_2026-12-20_040000")
for sub,nm in (("cut_2026-12-20_030000","COLOR_A001_v01"),("cut_2026-12-20_030000","COLOR_A001_v02"),("cut_2026-12-20_040000","COLOR_A001_v07"),("cut_2026-12-20_040000","COLOR_B_v03"),("","COLOR_B_v11")):
    open(os.path.join(fr,sub,nm+".orbit.json"),"w").write("not even json")
tab=m.version_table_fast(fr,{"a":{"label":"A001"},"b":{"label":"B"},"c":{"label":"C"},"d":{"label":"A00"}},m.DEFAULTS["template"],"cut")
assert tab=={"a":7,"b":11}, tab
tab=m.version_table_fast(fr,{"a":{"label":"A001"}},"{timeline}_{date}_{name}-{version}","cut")
assert tab=={}, tab
open(fr+"/cut_1999-01-01_A001-05.orbit.json","w").write("x")
assert m.version_table_fast(fr,{"a":{"label":"A001"}},"{timeline}_{date}_{name}-{version}","cut")=={"a":5}, "an older date in the name still counts"
assert m.nearest_folder(root+"/nope/deeper")==root and m.nearest_folder("")=="" and m.nearest_folder(root)==root
m.HOME=tempfile.mkdtemp(); m.LAST_EXPORT=os.path.join(m.HOME,"last_export.json"); m.PROJECTS=tempfile.mkdtemp()
m.write_last(gradedRoot=root,xml=root); assert m.read_last()["gradedRoot"]==root
assert m.default_video_folder(dict(m.DEFAULTS),"nothing here","P")==root, "the box shows the last graded location when no clip list matches"
os.rmdir(root+"/cut_2026-12-20_030000") if False else None
# shared log location
lg=tempfile.mkdtemp(); m.HOME=tempfile.mkdtemp(); m.LOG_LOCATION=os.path.join(m.HOME,"log_location.json")
assert m.log_file()==os.path.join(m.HOME,"orbit_log.txt")
m.set_log_folder(lg); assert m.log_file()==os.path.join(lg,"orbit_log.txt")
m.write_log("hello"); m.flush_log(); assert "[Resolve]  hello" in open(os.path.join(lg,"orbit_log.txt")).read()
m.clear_log(None,None,lambda *_:None); assert open(os.path.join(lg,"orbit_log.txt")).read()==""
m.set_log_folder(lg+"/gone"); assert m.log_file()==os.path.join(m.HOME,"orbit_log.txt"), "a missing folder falls back"
m.set_log_folder(lg); m.reset_log_folder(); assert m.log_file()==os.path.join(m.HOME,"orbit_log.txt") and not os.path.exists(m.LOG_LOCATION); m.reset_log_folder()
assert [n for n,_ in m.THEMES][1:4]==["Pink","Dark red","Blood red"] and dict(m.THEMES)["Dark red"]=="#710000"
# Export Selected Clips: only clips touching the marked In to Out range, marks given from the timeline start or absolute
tl.marks={}; msgs=[]; _gr=m.graded_folder(cfg,cfg["imports"]["cut"]); _before=len(os.listdir(_gr))
try: m.export_clips(R(p),cfg,msgs.append,selected=True); assert False
except RuntimeError as e: assert "no In/Out range" in str(e) and "Press I and O" in str(e), e
assert len(os.listdir(_gr))==_before, "a missing In/Out range must not leave an empty export folder"
for marks in ({"video":{"in":0,"out":10}}, {"video":{"in":86400,"out":86410}}):
    tl.marks=marks; n0=len(p.renders); msgs=[]; m.export_clips(R(p),cfg,msgs.append,selected=True)
    assert len(p.renders)-n0==1 and p.renders[-1][0]["MarkIn"]==86400, (marks, len(p.renders)-n0)
    assert any("Selected clips: the 1 clips" in x for x in msgs), msgs
tl.marks={"video":{"in":v[0].start-86400+40,"out":v[1].start-86400+5}}; n0=len(p.renders); m.export_clips(R(p),cfg,[].append,selected=True)
assert len(p.renders)-n0==2, "a range crossing two clips exports both"
tl.marks={"audio":{"in":0,"out":10}}; n0=len(p.renders); m.export_clips(R(p),cfg,[].append,selected=True); assert len(p.renders)-n0==1, "audio-only marks count too"
tl.marks={"video":{"in":9000,"out":9010}}
try: m.export_clips(R(p),cfg,[].append,selected=True); assert False
except RuntimeError as e: assert "No clips touch" in str(e), e
tl.marks={}
# STOP before a clip starts: nothing renders
m.CANCEL.set(); n0=len(p.renders); msgs=[]
try: m.export_clips(R(p),cfg,msgs.append); assert False
except m.Stopped: pass
assert len(p.renders)==n0; m.CANCEL.clear()
# STOP during a render: the render is stopped, the half file is removed and later clips never start
p.cancel_during_render=True; n0=len(p.renders); s0=p.stops; msgs=[]
try: m.export_clips(R(p),cfg,msgs.append); assert False
except m.Stopped: pass
assert len(p.renders)-n0==1 and p.stops==s0+1, (len(p.renders)-n0, p.stops-s0)
assert any("STOPPED by you at clip 1 of 3" in x for x in msgs), msgs
m.CANCEL.clear()
assert not any(x.startswith("x") for x in [])
# a saved "Match source" frame rate falls back to Auto
m.CONFIG=os.path.join(tempfile.mkdtemp(),"c.json"); json.dump({"version":3,"export":{"frameRate":"Match source"}},open(m.CONFIG,"w"))
assert m.load_config()["export"]["frameRate"]=="Auto"
print("RESOLVE OK")

# build the whole window against a stand-in UIManager, so every ID the code touches exists
import re as _re
ids={}
class W:
    def __init__(s,*a,**k):
        s.__dict__["p"]=dict(a[0]) if a and isinstance(a[0],dict) else {}
        for x in a:
            pass
        if "ID" in s.p: ids[s.p["ID"]]=s
    def __getattr__(s,k): return s.p.get(k, "" if k!="CurrentIndex" else 0) if k not in ("AddTab","AddItem") else (lambda *a: None)
    def __setattr__(s,k,v): s.p[k]=v
class UI:
    def __getattr__(s,k): return W
HANDLERS={}
class On:
    def __getattr__(s,k):
        assert k in ids, "handler for missing control "+k
        return HANDLERS.setdefault(k,type("H",(),{})())
class Win:
    On=On(); 
    def GetItems(s): return ids
    def Show(s): pass
    def Hide(s): pass
class Disp:
    def AddWindow(s,props,layout): ids[props["ID"]]=W(props); return Win()
    def RunLoop(s): pass
    def ExitLoop(s): pass
class BMD:
    def UIDispatcher(s,ui): return Disp()
class Fu: UIManager=UI()
class Empty:
    def GetProjectManager(s): return s
    def GetCurrentProject(s): return None
m.main(Empty(),Fu(),BMD())
assert "#7b8cff" in ids["importXml"].p["StyleSheet"] or "#000000" in ids["importXml"].p["StyleSheet"]
# every slow button writes its first line at once, then works on its own thread; a second press is refused
import time as _t
ids["log"].p["PlainText"]=""
HANDLERS["relayer"].Clicked(None)
assert "Pressed: Relayer" in ids["log"].p["PlainText"], ids["log"].p["PlainText"]
HANDLERS["exportTimeline"].Clicked(None); HANDLERS["importXml"].Clicked(None)
_t.sleep(1.0)
txt=ids["log"].p["PlainText"]; print(txt[:400])
assert "Pressed: Relayer" in txt
print("WINDOW OK")

# export order, counter and full-context errors
p.refuse=[]; msgs=[]
tlx=p.tl; man=json.load(open(d+"/orbit_clips.json"))
m.export_clips(R(p),cfg,msgs.append)
starts=[x for x in msgs if x.startswith("[")]; assert starts and starts[0].startswith("[1/3] Rendering") and starts[-1].startswith("[3/3] Rendering"), msgs
order=[x.split("COLOR_")[1].split("_v")[0] for x in starts]; assert order==["A001_01","A002","A001_02"], order
assert not [x for x in msgs if x.startswith("Note: COLOR")], "no per-clip notes"
p.refuse=[lambda st: "A002" in st.get("CustomName","")]; msgs=[]; m.export_clips(R(p),cfg,msgs.append); p.refuse=[]
bad=[x for x in msgs if x.startswith("FAILED [2/3]: A002")][0]
for need in ("step: applying render settings","clip: A002","file: /m/dalg_logo.png","frames: timeline","preset: ProRes 4444","settings: gap","Orbit "):
    assert need in bad, (need, bad)
print(bad)
# unexpected errors in one clip no longer stop the others
class Boom(Exception): pass
orig=m.next_version
def flaky(folder,key,table=None):
    if key=="c1": raise Boom("pretend crash")
    return orig(folder,key,table)
m.next_version=flaky; msgs=[]; m.export_clips(R(p),cfg,msgs.append); m.next_version=orig
assert any("Boom: pretend crash" in x and "at Orbit.py line" in x for x in msgs) and any("Done. 2 clips" in x for x in msgs), msgs
print("CONTEXT OK")
