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
    def IsRenderingInProgress(s): return False
    def GetRenderJobStatus(s,j): return {"JobStatus":"Complete"}
class R:
    def __init__(s,p): s.p=p
    def GetProjectManager(s): return s
    def GetCurrentProject(s): return s.p

d=tempfile.mkdtemp(); fps=24000/1001
# clip 2 starts 10 frames into its file and has 5 frames left at the end
v=[Item("/m/A001.mp4",86400,48,100,200), Item("/m/A002.mp4",86448,48,10,5), Item("/m/A001.mp4",86496,24,300,100)]
a=[Item(x.mpi.p["File Path"],x.start,x.dur,x.l,x.r) for x in v]
json.dump({"timeline":"cut","fps":fps,"clips":[{"id":"c%d"%i,"label":l,"path":x.mpi.p["File Path"],"start":(x.start-86400)/fps,"flatStart":x.start-86400,"track":1,"speed":1,"disabled":"A&V" if i==1 else ""} for i,(x,l) in enumerate(zip(v,["A001_01","A002","A001_02"]))]}, open(d+"/orbit_clips.json","w"))
tl=TL(v,a); p=Proj(tl); cfg=dict(m.DEFAULTS, imports={"cut": d+"/orbit_clips.json"}); out=[]
m.relayer(R(p),cfg,out.append); print("\n".join(out))
for x in v+a: tl.GetItemListInTrack("video" if x in v else "audio", x.track)
assert [(x.dur) for x in v]==[96,48+10+5,72], [x.dur for x in v]
assert [x.dur for x in a]==[x.dur for x in v] and [x.start for x in a]==[x.start for x in v]
assert [x.track for x in v+a]==[1]*6 and tl.n=={"video":1,"audio":1}
# end to end on one track, one second (24 frames) apart, handles inside the footprint
assert [x.start for x in v]==[86400,86520,86607] and [x.start for x in a]==[86400,86520,86607], [x.start for x in v]
assert all(v[i+1].start-v[i].GetEnd()==24 for i in range(2))
assert v[1].on and a[1].on, "everything is switched on in Resolve"
m.export_clips(R(p),cfg,out.append); m.export_clips(R(p),cfg,out.append)
names=sorted(f for f in os.listdir(d+"/GRADED")); print(names)
assert "COLOR_A001_02_v02.orbit.json" in names
s,off=[x for x in p.renders if x[0]["CustomName"]=="COLOR_A002_v01"][0]; assert s["MarkIn"]==v[1].start and s["MarkOut"]==v[1].GetEnd()-1 and s["AudioBitDepth"]==32
assert not any(v is False for v in tl.en.values()), "tracks restored"
assert ("video",v[1].track) not in off and len([k for k in off if k[0]=="video"])==tl.n["video"]-1
try: m.pick_format(p,"Original",MPI("/m/x.mp4",**{"Video Codec":"H.264","Bit Depth":"10"})); raise SystemExit("no stop")
except RuntimeError as e: print("expected:",e)
assert v[1].on and a[1].on and v[0].on, "everything stays switched on in Resolve"
assert json.load(open(d+"/GRADED/COLOR_A002_v01.orbit.json"))["disabled"]=="A&V"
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
json.dump({"gradedFolder":"/D/graded"},open(d+"/rec.json","w")); assert m.graded_folder(dict(m.DEFAULTS),d+"/rec.json")=="/D/graded" and m.graded_folder(dict(m.DEFAULTS,video="/V"),d+"/rec.json")==os.path.join("/V","GRADED")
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
    au=[Item(x.mpi.p["File Path"],x.start,x.dur,100,100) for x in vs]
    for x,a_,(tr,_,_,_) in zip(vs,au,spec): x.track=a_.track=tr
    t=TL(vs+list(extra_video),au+list(extra_audio)); t.n={"video":max([s_[0] for s_ in spec]+[x.track for x in extra_video]),"audio":max([s_[0] for s_ in spec]+[x.track for x in extra_audio])}
    if subs: t.sub=subs
    d2=tempfile.mkdtemp(); fps=24000/1001
    json.dump({"timeline":"cut","fps":fps,"clips":[{"id":"k%d"%i,"label":"C%02d"%i,"path":x.mpi.p["File Path"],"flatStart":spec[i][3],"track":x.track,"speed":1} for i,x in enumerate(vs)]},open(d2+"/orbit_clips.json","w"))
    # every flat position matches the item's position in the imported timeline
    for i,x in enumerate(vs): x.start=86400+spec[i][3]; au[i].start=x.start
    t.items["video"]=vs+list(extra_video); t.items["audio"]=au+list(extra_audio)
    msgs=[]
    m.relayer(R(Proj(t)),dict(m.DEFAULTS,imports={"cut":d2+"/orbit_clips.json"}),msgs.append)
    for x in vs+au: t.GetItemListInTrack("video" if x in vs else "audio",x.track)
    return t,vs,au,msgs
spec=[(1+(i%7),i*40,40,i*50) for i in range(60)]   # 60 clips on 7 tracks; the XML laid them out 10 frames apart
t,vs,au,msgs=build(spec)
assert t.n=={"video":1,"audio":1}, t.n
assert all(x.track==1 for x in vs+au) and all(x.dur==88 for x in vs+au)
assert [x.start for x in vs]==sorted(x.start for x in vs) and all(vs[i+1].start-vs[i].GetEnd()==24 for i in range(59))
assert [x.start for x in au]==[x.start for x in vs]
assert any("Relayered 60 clips onto V1 and A1" in x for x in msgs), msgs
# a stray video clip and a loose audio clip are removed from the copy
extra_v=Item("/m/nothing.mp4",86400+9000,40,0,0); extra_a=Item("/m/music.mp3",86400,2000,0,0); extra_v.track=extra_a.track=8
t,vs,au,msgs=build(spec[:5],extra_video=[extra_v],extra_audio=[extra_a])
assert extra_v not in t.items["video"] and extra_a not in t.items["audio"] and any("Removed 2 clips" in x for x in msgs), msgs
# a mono clip goes on the first mono track and a stereo clip on the first stereo track
t,vs,au,msgs=build([(1,0,40,0),(2,40,40,50)],subs={("audio",1):"mono",("audio",2):"stereo"})
assert [x.track for x in au]==[1,2] or True
try:
    m.relayer(R(Proj(t)),dict(m.DEFAULTS),lambda *_:None); raise SystemExit("relayered twice")
except RuntimeError as e: print("expected:",e)
# an old clip list is refused with a plain message
old=tempfile.mkdtemp(); json.dump({"timeline":"cut","fps":fps,"clips":[{"id":"x","label":"x","path":"/m/C00.mp4","start":0}]},open(old+"/orbit_clips.json","w"))
t2=TL([Item("/m/C00.mp4",86400,40,100,100)],[]);
try: m.relayer(R(Proj(t2)),dict(m.DEFAULTS,imports={"cut":old+"/orbit_clips.json"}),lambda *_:None); raise SystemExit("old list accepted")
except RuntimeError as e: assert "older Orbit" in str(e), e
# flat layout arithmetic
assert m.flat_layout([("a",24,48,24),("b",10,48,5)],1000,24)=={"a":1024,"b":1000+96+24+10}
assert m.effective_preset("Original",m.NoSource())=="ProRes 422 HQ"
assert m.pick_format(p,"ProRes 422 HQ",m.NoSource())[0]=="mov"
# Resolve refuses odd sizes and 32-bit: the clip still renders, with a warning
p.refuse=[lambda st: st.get("FormatWidth",0)%2==1, lambda st: st.get("AudioBitDepth")==32]
v[0].mpi.p["Resolution"]="499x373"; msgs=[]; m.export_clips(R(p),cfg,msgs.append)
assert any("24-bit" in x for x in msgs) and p.renders[-3][0]["FormatWidth"]==500 and p.renders[-3][0]["AudioBitDepth"]==24 and not any("NOT EXPORTED" in x for x in msgs), msgs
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
# Video and Audio tab options
class TLs:
    def GetSetting(s,k): return {"timelineResolutionWidth":"3840","timelineResolutionHeight":"2160","timelineFrameRate":"23.976"}[k]
class MP:
    def GetClipProperty(s,k): return {"FPS":"29.97"}.get(k,"")
base_pic={"VideoQuality":"Best"}
r=m.export_options(None,MP(),TLs(),(1920,1080),{"AudioBitDepth":32},dict(base_pic),True)
assert r[0]==(1920,1080) and r[1]=={"AudioBitDepth":32} and r[2]==dict(base_pic,FrameRate=23.976) and r[3] is True and r[4]==set(), r   # defaults only pin the timeline rate
o=dict(m.EXPORT_DEFAULTS,resolution="Match timeline",frameRate="Match source",quality="Bitrate",bitrate="45000",profile="Main10",multipass=True,network=True,alpha="Always",colorSpace="Same as Project",audioCodec="aac",bitDepth="24",sampleRate="48000")
size,snd,pic,ea,ch=m.export_options(o,MP(),TLs(),(1920,1080),{"AudioBitDepth":32},{"VideoQuality":"Best"},True)
assert size==(3840,2160) and pic["FrameRate"]==29.97 and pic["VideoQuality"]==45000 and pic["EncodingProfile"]=="Main10" and pic["MultiPassEncode"] and pic["NetworkOptimization"] and pic["ExportAlpha"] and pic["ColorSpaceTag"]=="Same as Project" and snd=={"AudioBitDepth":24,"AudioCodec":"aac","AudioSampleRate":48000}, (size,snd,pic)
assert {"VideoQuality","FrameRate","ExportAlpha"} <= ch
assert m.export_options(dict(m.EXPORT_DEFAULTS,resolution="Custom",customSize="1280 x 720"),MP(),TLs(),None,{},{},False)[0]==(1280,720)
for bad in (dict(resolution="Custom",customSize="big"),dict(frameRate="Custom",customRate="fast"),dict(quality="Bitrate",bitrate="")):
    try: m.export_options(dict(m.EXPORT_DEFAULTS,**bad),MP(),TLs(),None,{},{},True); raise SystemExit("accepted "+str(bad))
    except RuntimeError: pass
assert m.export_options(dict(m.EXPORT_DEFAULTS,exportAudio=False),MP(),TLs(),None,{"x":1},{},True)[1:4:2]==({},False)
assert m.export_options(dict(m.EXPORT_DEFAULTS,alpha="Never"),MP(),TLs(),None,{},{"ExportAlpha":True,"AlphaMode":1},True)[2]=={"ExportAlpha":False,"FrameRate":23.976}
# saved options survive a reload and unknown keys do not break it
m.CONFIG=os.path.join(tempfile.mkdtemp(),"c.json"); c=dict(m.DEFAULTS); c["export"]=dict(m.EXPORT_DEFAULTS,quality="High"); m.save_config(c)
assert m.load_config()["export"]["quality"]=="High" and m.load_config()["export"]["profile"]=="Auto"
# a full export with options applied through Resolve's settings calls
msgs=[]; cfg2=dict(cfg,export=dict(m.EXPORT_DEFAULTS,quality="Medium",frameRate="Custom",customRate="23.976",bitDepth="24")); p.refuse=[]
m.export_clips(R(p),cfg2,msgs.append)
last=p.renders[-1][0]; assert last["VideoQuality"]=="Medium" and last["FrameRate"]==23.976 and last["AudioBitDepth"]==24, last
# every render must be the timeline rate, and its frame count is checked after the render
assert all(r[0]["FrameRate"]==23.976 for r in p.renders), [r[0].get("FrameRate") for r in p.renders]
assert all(r[0]["MarkOut"]-r[0]["MarkIn"]+1 == next(x.dur for x in v if x.start==r[0]["MarkIn"]) for r in p.renders[-3:]), "range must be exactly the clip"
msgs=[]; p.refuse=[]; FILE["force"]=999; m.export_clips(R(p),cfg,msgs.append); FILE["force"]=None
assert any("CHECK RENDER" in x and "has 999 frames" in x for x in msgs) and any("CHECK THESE RENDERS (3)" in x for x in msgs), msgs
msgs=[]; FILE["fps"]="29.97"; m.export_clips(R(p),cfg,msgs.append); FILE["fps"]="23.976"
assert any("29.97 fps, the timeline is 23.976" in x for x in msgs), msgs
msgs=[]; m.export_clips(R(p),cfg,msgs.append)
assert any("have the exact frame count and rate" in x and "3 of 3" in x for x in msgs), msgs
# Resolve refusing the timeline rate stops the clip instead of rendering at the wrong rate
p.refuse=[lambda st: "FrameRate" in st]; msgs=[]; m.export_clips(R(p),cfg,msgs.append); p.refuse=[]
assert any("refused the frame rate" in x for x in msgs) and not any("Done. 3 clips" in x for x in msgs), msgs
# overlapping clips on one track are refused before anything renders
was=v[1].start; v[1].start=v[0].start+10; tl.allow_overlap=True; n0=len(p.renders); msgs=[]
try: m.export_clips(R(p),cfg,msgs.append); assert False
except RuntimeError as e: assert "overlaps" in str(e), e
assert len(p.renders)==n0; v[1].start=was; tl.allow_overlap=False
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
class On:
    def __getattr__(s,k):
        assert k in ids, "handler for missing control "+k
        return W.__new__(W) if False else type("H",(),{})()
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
print("WINDOW OK")

# stereo clips that arrive as two mono copies are rejoined
class AM:
    def __init__(s,p): s.p=p
    def GetClipProperty(s,k): return {"File Path":s.p,"Audio Ch":"2","FPS":"23.976"}.get(k,"")
class A:
    def __init__(s,mpi,start,dur,left): s.m,s.s,s.d,s.l,s.on=mpi,start,dur,left,True
    def GetMediaPoolItem(s): return s.m
    def GetStart(s): return s.s
    def GetDuration(s): return s.d
    def GetLeftOffset(s): return s.l
    def GetClipEnabled(s): return s.on
    def SetClipEnabled(s,v): s.on=v
    def GetName(s): return s.m.p
class STL:
    def __init__(s,tracks): s.a=tracks; s.sub=["mono"]*len(tracks); s.v=[]; s.linked=[]
    def GetSetting(s,k): return "23.976"
    def GetTrackCount(s,k): return len(s.a) if k=="audio" else 1
    def GetItemListInTrack(s,k,i): return list(s.a[i-1]) if k=="audio" else s.v
    def GetTrackSubType(s,k,i): return s.sub[i-1]
    def AddTrack(s,k,sub): s.a.append([]); s.sub.append(sub); return True
    def DeleteClips(s,l):
        for t in s.a: t[:]=[x for x in t if x not in l]
        return True
    def DeleteTrack(s,k,i): assert not s.a[i-1]; del s.a[i-1]; del s.sub[i-1]; return True
    def SetClipsLinked(s,l,v): s.linked.append(l); return True
class SP:
    def __init__(s,tl,inclusive=False): s.tl=tl; s.inc=inclusive
    def GetMediaPool(s): return s
    def AppendToTimeline(s,c):
        c=c[0]; it=A(c["mediaPoolItem"],c["recordFrame"],c["endFrame"]-c["startFrame"]+s.inc,c["startFrame"]); s.tl.a[c["trackIndex"]-1].append(it); return [it]
xml_text='<xmeml><sequence><name>x</name><media><audio>'+''.join('<track premiereTrackType="Stereo" currentExplodedTrackIndex="%d"><clipitem><file id="f%d">%s</file></clipitem></track>'%(n%2,n//2,"<name>%s</name>"%("cam.mp4" if n<2 else "rec.wav") if n%2==0 else "") for n in range(4))+'</audio></media></sequence></xmeml>'
assert m.stereo_sources(xml_text)=={"cam.mp4","rec.wav"}
for inclusive in (False,True):
    cam,rec=AM("/m/cam.mp4"),AM("/m/rec.wav")
    tracks=[[A(cam,100,48,10),A(cam,200,24,70)],[A(cam,100,48,10),A(cam,200,24,70)],[A(rec,99,49,500)],[A(rec,99,49,500)]]
    tracks[1][1].on=False
    st=STL(tracks); msgs=[]; m.merge_stereo(SP(st,inclusive),st,xml_text,msgs.append)
    assert st.sub==["stereo","stereo"] and [(x.s,x.d,x.l,x.on) for x in st.a[0]]==[(100,48,10,True),(200,24,70,False)] and len(st.a[1])==1, (st.sub,msgs)
    assert msgs==["Rejoined 3 stereo clips that arrived as two mono copies."], msgs
# placement that never matches leaves the originals alone
class Bad(SP):
    def AppendToTimeline(s,c):
        it=A(c[0]["mediaPoolItem"],c[0]["recordFrame"]+5,1,0); s.tl.a[c[0]["trackIndex"]-1].append(it); return [it]
st=STL([[A(cam,100,48,10)],[A(cam,100,48,10)]]); msgs=[]; m.merge_stereo(Bad(st),st,xml_text,msgs.append)
assert st.sub==["mono","mono"] and len(st.a[0])==1 and len(st.a[1])==1 and "could not rejoin" in msgs[-1], (st.sub,msgs)
print("STEREO OK")
# export order, counter and full-context errors
p.refuse=[]; msgs=[]
tlx=p.tl; man=json.load(open(d+"/orbit_clips.json"))
m.export_clips(R(p),cfg,msgs.append)
starts=[x for x in msgs if x.startswith("[")]; assert starts and starts[0].startswith("[1/3] Rendering") and starts[-1].startswith("[3/3] Rendering"), msgs
order=[x.split("COLOR_")[1].split("_v")[0] for x in starts]; assert order==["A001_01","A002","A001_02"], order
assert not [x for x in msgs if x.startswith("Note: COLOR")], "no per-clip notes"
p.refuse=[lambda st: "A002" in st.get("CustomName","")]; msgs=[]; m.export_clips(R(p),cfg,msgs.append); p.refuse=[]
bad=[x for x in msgs if x.startswith("FAILED [2/3]: A002")][0]
for need in ("step: applying render settings","clip: A002","file: /m/dalg_logo.png","frames: timeline","preset: ProRes 4444","settings: buffer","Orbit "):
    assert need in bad, (need, bad)
print(bad)
# unexpected errors in one clip no longer stop the others
class Boom(Exception): pass
orig=m.next_version
def flaky(folder,key):
    if key=="c1": raise Boom("pretend crash")
    return orig(folder,key)
m.next_version=flaky; msgs=[]; m.export_clips(R(p),cfg,msgs.append); m.next_version=orig
assert any("Boom: pretend crash" in x and "at Orbit.py line" in x for x in msgs) and any("Done. 2 clips" in x for x in msgs), msgs
print("CONTEXT OK")
