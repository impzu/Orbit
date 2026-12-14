import math
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
CX, CY, RX, RY, TILT = 512, 512, 405, 138, math.radians(-20)
BG = "#110d24"

def pt(t, off=0.0):
    a = math.radians(t)
    x, y = RX*math.cos(a), RY*math.sin(a)
    nx, ny = RY*math.cos(a), RX*math.sin(a); n = math.hypot(nx, ny)
    x += off*nx/n; y += off*ny/n
    return (CX + x*math.cos(TILT) - y*math.sin(TILT), CY + x*math.sin(TILT) + y*math.cos(TILT))

SHIP, LEN = 48.0, 312.0   # ship angle; the trail runs behind it (increasing angle)
def width(t):             # trail thickness: full at the engine, thinning to nothing
    u = (t - SHIP) / LEN
    return 40 * max(0.0, 1 - u) ** 0.75 + 1.5
def band(a, b, grow=0.0, n=90):
    ts = [a + (b-a)*i/n for i in range(n+1)]
    pts = [pt(t, width(t)/2+grow) for t in ts] + [pt(t, -width(t)/2-grow) for t in reversed(ts)]
    return "M" + "L".join("%.1f %.1f" % p for p in pts) + "Z"

def arc(lo, hi):          # part of the trail that falls between two ellipse angles
    out = []
    for k in (0, 360):
        a, b = max(SHIP+9, lo+k), min(SHIP+LEN, hi+k)
        if a < b: out.append((a, b))
    return out
back, front = arc(178.5, 361.5), arc(0, 180)

def puffs():
    out = []
    for i, (d, r, off) in enumerate([(9, 8, 3), (18, 5.5, -4), (26, 3.5, 2)]):
        x, y = pt(SHIP+LEN+d-4, off); out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#ffc83d" opacity="%.2f"/>' % (x, y, r, .8-.2*i))
    return "".join(out)

def ship():
    x, y = pt(SHIP); x2, y2 = pt(SHIP-1)        # heading: toward decreasing angle
    h = math.degrees(math.atan2(y2-y, x2-x))
    return f'''<g transform="translate({x:.1f} {y:.1f}) rotate({h:.1f}) scale(1.18)">
  <path d="M-30 -18 L-54 -40 L-6 -22 Z M-30 18 L-54 40 L-6 22 Z" fill="#b9a8ff"/>
  <path d="M62 0 C40 -26 8 -30 -34 -22 L-34 22 C8 30 40 26 62 0 Z" fill="#ffffff" stroke="{BG}" stroke-width="7" stroke-linejoin="round"/>
  <circle cx="16" cy="0" r="11" fill="#5b36c9"/>
  <rect x="-44" y="-13" width="12" height="26" rx="4" fill="#ffc83d"/>
</g>'''

def paths(parts, fill, grow=0.0):
    return "".join(f'<path d="{band(a,b,grow)}" fill="{fill}"/>' for a, b in parts)

DEFS = '''<defs>
<linearGradient id="planet" x1="0.2" y1="0" x2="0.75" y2="1"><stop offset="0" stop-color="#b79bff"/><stop offset=".5" stop-color="#7c4dff"/><stop offset="1" stop-color="#3d1f91"/></linearGradient>
<linearGradient id="ring" gradientUnits="userSpaceOnUse" x1="140" y1="640" x2="880" y2="380"><stop offset="0" stop-color="#ffb52e"/><stop offset=".6" stop-color="#ffd84d"/><stop offset="1" stop-color="#ffe98a"/></linearGradient>
<radialGradient id="shade" gradientUnits="userSpaceOnUse" cx="430" cy="410" r="370"><stop offset=".45" stop-color="#1c0f4a" stop-opacity="0"/><stop offset="1" stop-color="#1c0f4a" stop-opacity=".55"/></radialGradient>
<clipPath id="disc"><circle cx="512" cy="512" r="236"/></clipPath></defs>'''
PLANET = '''<circle cx="512" cy="512" r="236" fill="url(#planet)"/>
<g clip-path="url(#disc)" fill="none" stroke-linecap="round">
<path d="M250 420 C390 450 600 400 790 330" stroke="#c9b4ff" stroke-width="34" opacity=".28"/>
<path d="M255 505 C420 545 640 480 800 410" stroke="#3d1f91" stroke-width="20" opacity=".35"/>
<rect x="276" y="276" width="472" height="472" fill="url(#shade)" stroke="none"/></g>'''

def mark():
    return (paths(back, "url(#ring)") + PLANET
            + f'<g clip-path="url(#disc)">{paths(front, BG, 11)}</g>'   # clean gap where the trail crosses
            + paths(front, "url(#ring)") + puffs() + ship())

# Needs outfit-latin-800-normal.woff (npm package @fontsource/outfit) beside this script.
def title(x, y, size, color, dot):
    f = TTFont("outfit-latin-800-normal.woff")
    gs, cmap, scale = f.getGlyphSet(), f.getBestCmap(), size / f["head"].unitsPerEm
    out, pen_x = [], 0
    for ch in "Orbit.":
        name = cmap[ord(ch)]; p = SVGPathPen(gs); gs[name].draw(p)
        out.append(f'<path transform="translate({x+pen_x*scale:.1f} {y}) scale({scale:.5f} {-scale:.5f})" d="{p.getCommands()}" fill="{dot if ch=="." else color}"/>')
        pen_x += gs[name].width - 14
    return "".join(out), pen_x*scale

def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{DEFS}{body}</svg>\n'

bg = lambda w, h: f'<rect width="{w}" height="{h}" fill="{BG}"/>'
open("orbit-logo.svg", "w").write(svg(1024, 1024, bg(1024, 1024) + mark()))
_, tw = title(0, 0, 250, "#fff", "#ffc83d")
word, _ = title((1024-tw)/2, 1112, 250, "#ffffff", "#ffc83d")
open("orbit-logo-title.svg", "w").write(svg(1024, 1220, bg(1024, 1220) + f'<g transform="translate(0 -40)">{mark()}</g>' + word))
open("orbit-mark.svg", "w").write(svg(1024, 1024, mark()))  # transparent background

# Horizontal lockup: mark on the left, wordmark on the right, one margin all round.
from fontTools.pens.boundsPen import BoundsPen
MX0, MY0, MX1, MY1 = 115, 236, 906, 708          # visible bounds of the mark
MARGIN, GAP, SIZE = 110, 100, 400
f = TTFont("outfit-latin-800-normal.woff")
gs = f.getGlyphSet(); o = BoundsPen(gs); gs[f.getBestCmap()[ord("O")]].draw(o)
scale = SIZE / f["head"].unitsPerEm
o_mid = (o.bounds[1] + o.bounds[3]) / 2 * scale    # centre the capital O on the planet
_, tw = title(0, 0, SIZE, "#fff", "#ffc83d")
left = MARGIN + (MX1 - MX0) + GAP - o.bounds[0] * scale
W = round(left + tw - 10 + MARGIN); H = (MY1 - MY0) + 2 * MARGIN
word, _ = title(left, MARGIN + (512 - MY0) + o_mid, SIZE, "#ffffff", "#ffc83d")
open("orbit-banner.svg", "w").write(svg(W, H, bg(W, H) + f'<g transform="translate({MARGIN-MX0} {MARGIN-MY0})">{mark()}</g>' + word))
