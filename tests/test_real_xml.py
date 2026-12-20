"""Runs the cleaner on a real Premiere XML. Set ORBIT_REAL_XML to its path."""
# Runs the new cleaner on the user's real (already partly cleaned) timeline XML and checks the result.
import json, sys, os
import xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright
src = open(os.environ.get('ORBIT_REAL_XML', '/tmp/r/autopsy/timeline_for_resolve.xml'), encoding='utf-8').read()
r = ET.fromstring(src.split('?>',1)[-1].replace('<!DOCTYPE xmeml>',''))
seq = r.find('sequence')
keep = []
for ti, tr in enumerate(seq.findall('media/video/track'), 1):
    for c in tr.findall('clipitem'):
        keep.append({'track': ti, 'startFrame': int(c.findtext('start')), 'disabled': 'V' if c.findtext('enabled') == 'FALSE' else ''})
print('keep', len(keep))
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pg.set_content('<html></html>')
    pg.add_script_tag(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'premiere', 'com.orbit.panel', 'js', 'xmlclean.js'))
    res = pg.evaluate("([x,k])=>{const out=cleanXml(x,k,DOMParser,XMLSerializer,{gap:24});return {out:out,keep:k,stats:k.stats}}", [src, keep])
    b.close()
out = res['out']; keep2 = res['keep']; print('stats', res['stats'])
r2 = ET.fromstring(out.split('?>',1)[-1].replace('<!DOCTYPE xmeml>',''))
s2 = r2.find('sequence')
vt = s2.findall('media/video/track'); at = s2.findall('media/audio/track')
print('video tracks', len(vt), 'clips', [len(t.findall('clipitem')) for t in vt])
print('audio tracks', len(at), 'clips', sum(len(t.findall('clipitem')) for t in at))
clips = vt[0].findall('clipitem')
prev = -1; ok = True
for c in clips:
    st, en = int(c.findtext('start')), int(c.findtext('end'))
    if st < prev or en <= st: ok = False; print('BAD ORDER', c.findtext('name'), st, en, prev)
    prev = en
    assert c.findtext('enabled') == 'TRUE'
    assert not c.findall('filter'), c.findtext('name')
print('video flat, ordered, enabled:', ok, 'duration', s2.findtext('duration'), 'last end', prev)
# retimed clips: in/out/length
for k in keep2:
    if k.get('retimed'):
        print('RETIMED', k['startFrame'], 'length', k['length'], 'src', k.get('srcIn'), k.get('srcOut'), 'unknown' if k.get('retimeUnknown') else '')
# every audio clip sits inside its clip's slot
slots = {int(c.findtext('start')): int(c.findtext('end')) for c in clips}
bad = 0
for t in at:
    for a in t.findall('clipitem'):
        st, en = int(a.findtext('start')), int(a.findtext('end'))
        inside = any(s == st and en == e for s, e in slots.items())
        if not inside: bad += 1; print('audio outside any slot', a.findtext('name'), st, en)
        assert a.findtext('enabled') == 'TRUE' and not a.findall('filter')
print('audio outside slots:', bad)
# links consistent
ids = {}
for kind, tracks in (('video', vt), ('audio', at)):
    for ti, t in enumerate(tracks, 1):
        for ci, c in enumerate(t.findall('clipitem'), 1): ids[c.get('id')] = (ti, ci)
badl = 0
for c in s2.iter('clipitem'):
    if c.get('id') not in ids: continue
    for l in c.findall('link'):
        ref = l.findtext('linkclipref')
        if ref not in ids or (int(l.findtext('trackindex')), int(l.findtext('clipindex'))) != ids[ref]: badl += 1
print('bad links', badl)
print('keys filled', sum(1 for k in keep2 if 'flatStart' in k), 'with audio', sum(1 for k in keep2 if k['audioClips']), 'without', sum(1 for k in keep2 if not k['audioClips']))

# Resolve must still be able to tell which of the kept clips were stereo, so it can rejoin the two mono halves.
import importlib.util
spec = importlib.util.spec_from_file_location("crt", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resolve", "Orbit.py"))
orbit = importlib.util.module_from_spec(spec); spec.loader.exec_module(orbit)
stereo = orbit.stereo_sources(out)
kept_audio = {c.findtext('name').lower() for t in at for c in t.findall('clipitem')}
print('stereo sources after cleaning', len(stereo))
assert stereo and stereo <= {n.lower() for n in orbit.stereo_sources(src)}, 'cleaner lost the stereo markers'
assert any(n in stereo for n in kept_audio), 'no kept audio is recognised as stereo'
