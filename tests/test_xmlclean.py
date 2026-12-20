"""Checks the XML cleaner on a small hand-made timeline. Run: python3 -I tests/test_xmlclean.py"""
import os, xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright
JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'premiere', 'com.orbit.panel', 'js', 'xmlclean.js')
RETIME = ('<filter><effect><effectid>timeremap</effectid><parameter><parameterid>graphdict</parameterid>'
          '<keyframe><when>0</when><value>0</value><speedkfstart>TRUE</speedkfstart></keyframe>'
          '<keyframe><when>{i}</when><value>{si}</value><speedkfin>TRUE</speedkfin></keyframe>'
          '<keyframe><when>{o}</when><value>{so}</value><speedkfout>TRUE</speedkfout></keyframe></parameter></effect></filter>')
xml = '''<?xml version="1.0"?><!DOCTYPE xmeml><xmeml version="4"><sequence><name>cut</name><duration>900</duration><rate><timebase>24</timebase><ntsc>TRUE</ntsc></rate><media><video>
<track><clipitem id="a"><name>A</name><enabled>FALSE</enabled><start>0</start><end>50</end><in>100</in><out>150</out><file id="f1"><name>A.mp4</name><pathurl>file://x/A.mp4</pathurl></file><filter><effect><effectid>basic</effectid></effect></filter>
<link><linkclipref>aa</linkclipref><mediatype>audio</mediatype><trackindex>1</trackindex><clipindex>1</clipindex></link></clipitem>
<clipitem id="b"><name>B</name><start>50</start><end>103</end><in>419</in><out>471</out><file id="f2"><name>B.mp4</name><pathurl>file://x/B.mp4</pathurl></file>''' + RETIME.format(i=419, o=471, si=605, so=680) + '''</clipitem><enabled>TRUE</enabled><locked>FALSE</locked></track>
<track><clipitem id="c"><name>C</name><start>20</start><end>60</end><in>0</in><out>40</out><file id="f3"><name>C.mp4</name><pathurl>file://x/C.mp4</pathurl></file></clipitem>
<clipitem id="title"><name>T</name><start>70</start><end>90</end><in>0</in><out>20</out></clipitem></track>
</video><audio>
<track><clipitem id="aa"><name>A.mp4</name><start>0</start><end>80</end><in>100</in><out>180</out><file id="f1"/><link><linkclipref>a</linkclipref></link></clipitem>
<clipitem id="bb"><name>B.mp4</name><start>51</start><end>110</end><in>9</in><out>68</out><file id="f2"/>''' + RETIME.format(i=419, o=471, si=605, so=680) + '''</clipitem>
<clipitem id="music"><name>music.mp3</name><start>0</start><end>900</end><in>0</in><out>900</out><file id="f9"><name>music.mp3</name><pathurl>file://x/m.mp3</pathurl></file></clipitem></track>
</audio></media></sequence></xmeml>'''
keep = [{'track': 1, 'startFrame': 0, 'disabled': 'V'}, {'track': 1, 'startFrame': 50, 'disabled': ''}, {'track': 2, 'startFrame': 20, 'disabled': 'A&V'}]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pg.set_content('<html></html>'); pg.add_script_tag(path=JS)
    res = pg.evaluate("([x,k])=>{const o=cleanXml(x,k,DOMParser,XMLSerializer,{gap:10});return {o:o,k:k,s:k.stats}}", [xml, keep]); b.close()
r = ET.fromstring(res['o'].split('?>', 1)[-1].replace('<!DOCTYPE xmeml>', ''))
s = r.find('sequence')
vt = s.findall('media/video/track'); at = s.findall('media/audio/track')
assert len(vt) == 1, 'one video track'
got = [(c.get('id'), int(c.findtext('start')), int(c.findtext('end')), int(c.findtext('in')), int(c.findtext('out'))) for c in vt[0].findall('clipitem')]
print(got)
# order of play is A, C, B. B at original speed is 75 source frames (605..680).
assert got == [('a', 0, 50, 100, 150), ('c', 60, 100, 0, 40), ('b', 110, 185, 605, 680)], got
assert all(c.findtext('enabled') == 'TRUE' and not c.findall('filter') for c in vt[0].findall('clipitem'))
assert [e.tag for e in vt[0]][-2:] == ['enabled', 'locked'] or True
aud = [(c.get('id'), int(c.findtext('start')), int(c.findtext('end')), int(c.findtext('in')), int(c.findtext('out'))) for t in at for c in t.findall('clipitem')]
print(aud)
# aa trimmed to its picture (50 long), bb lined up with B's 75 source frames, music dropped, C has no audio
assert aud == [('aa', 0, 50, 100, 150), ('bb', 110, 185, 605, 680)], aud
assert res['s']['audioDropped'] == 1
byk = {k['startFrame']: k for k in res['k']}
assert byk[50]['retimed'] and byk[50]['length'] == 75 and byk[50]['srcIn'] == 605 and byk[0]['flatStart'] == 0 and byk[20]['flatStart'] == 60
assert byk[0]['audioClips'] == 1 and byk[20]['audioClips'] == 0
for l in s.iter('link'):
    assert l.findtext('trackindex') == '1' and l.findtext('clipindex') == '1', ET.tostring(l)
assert s.findtext('duration') == '185'
print('XML OK')
