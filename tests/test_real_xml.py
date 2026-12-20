"""Runs the cleaner on a real Premiere XML. Set ORBIT_REAL_XML to its path."""
# Runs the new cleaner on the user's real (already partly cleaned) timeline XML and checks the result.
import json, sys, os
import xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright
src = open(os.environ.get('ORBIT_REAL_XML', '/mnt/user-data/uploads/01 ADOBE/orbit/v2/xml/_premiere_raw.xml'), encoding='utf-8').read()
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
# picture only
assert not at or not [c for t in at for c in t.findall('clipitem')], 'audio left in the XML'
have = {c.get('id') for c in s2.iter('clipitem')}
for l in s2.iter('link'):
    assert l.findtext('mediatype') == 'video' and l.findtext('linkclipref') in have, 'link to removed audio: ' + ET.tostring(l, encoding='unicode')
assert not [f for f in s2.iter('file') if f.find('media/audio') is not None], 'file audio left'
# every video clip's file is defined once and referenced consistently
defined, bad = set(), 0
for f in s2.iter('file'):
    if len(f): 
        assert f.get('id') not in defined, 'file defined twice ' + f.get('id'); defined.add(f.get('id'))
for f in s2.iter('file'):
    if not len(f) and f.get('id') not in defined: bad += 1
print('undefined file references', bad); assert bad == 0
ids = [c.get('id') for c in s2.iter('clipitem')]
assert len(ids) == len(set(ids)), 'duplicate clipitem ids'
print('keys filled', sum(1 for k in keep2 if 'flatStart' in k), 'of', len(keep2))
kept = [k for k in keep2 if 'flatStart' in k]
assert kept and all('length' in k and k['length'] > 0 for k in kept), [k for k in kept if 'length' not in k][:3]
assert len(kept) == len(vt[0].findall('clipitem')), (len(kept), len(vt[0].findall('clipitem')))
print('REAL XML OK')
print('REAL XML OK')
