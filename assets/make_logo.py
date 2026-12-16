"""Orbit logo: a small ship flies a figure eight around two planets, one for each app.

The planets are original artwork, not the apps' own logos. Needs outfit-latin-800-normal.woff
(npm package @fontsource/outfit) beside this script."""
import math
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen

BG = "#110d24"
CX, CY, A, B, TILT = 512, 512, 372, 560, math.radians(-10)
R = 146                                  # planet radius
CENTERS = [(CX - 0.5 * A, CY), (CX + 0.5 * A, CY)]


def curve(t):
    """Figure eight (Gerono lemniscate), tilted a little."""
    x, y = A * math.sin(t), B * math.sin(t) * math.cos(t) * 0.72
    return (CX + x * math.cos(TILT) - y * math.sin(TILT), CY + x * math.sin(TILT) + y * math.cos(TILT))


def point(t, off=0.0):
    x, y = curve(t)
    x2, y2 = curve(t + 1e-3)
    dx, dy = x2 - x, y2 - y
    n = math.hypot(dx, dy)
    return (x - dy / n * off, y + dx / n * off)


SHIP, LEN = 4.55, 4.75                   # ship position along the curve; the trail runs behind it (larger t)


def width(t):
    u = (t - SHIP) / LEN
    return 40 * max(0.0, 1 - u) ** 0.8 + 1.5


def band(a, b, grow=0.0, n=140):
    ts = [a + (b - a) * i / n for i in range(n + 1)]
    pts = [point(t, width(t) / 2 + grow) for t in ts] + [point(t, -width(t) / 2 - grow) for t in reversed(ts)]
    return "M" + "L".join("%.1f %.1f" % p for p in pts) + "Z"


def split(lo, hi, step=0.01):
    """Trail stretches that pass behind a planet (upper half) and in front of it (lower half)."""
    back, front, cur, cur_front = [], [], None, None
    t = lo
    while t <= hi:
        is_front = curve(t)[1] >= CY - 10 * 0 + 0 and True
        # In front where the path is below the planet centres' line, behind above it.
        line_y = CY + (curve(t)[0] - CX) * math.tan(TILT)
        is_front = curve(t)[1] >= line_y
        if cur is None or is_front != cur_front:
            if cur is not None:
                (front if cur_front else back).append(tuple(cur))
            cur, cur_front = [t, t], is_front
        else:
            cur[1] = t
        t += step
    if cur is not None:
        (front if cur_front else back).append(tuple(cur))
    grow = lambda parts: [(a - 0.03, b + 0.03) for a, b in parts]
    return grow(back), grow(front)


BACK, FRONT = split(SHIP + 0.12, SHIP + LEN)


def paths(parts, fill, grow=0.0):
    return "".join('<path d="%s" fill="%s"/>' % (band(a, b, grow), fill) for a, b in parts if b - a > 0.02)


def puffs():
    out = []
    for i, (d, r, off) in enumerate([(0.10, 8, 3), (0.20, 5.5, -4), (0.29, 3.5, 2)]):
        x, y = point(SHIP + LEN + d - 0.1, off)
        out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#ffc83d" opacity="%.2f"/>' % (x, y, r, .8 - .2 * i))
    return "".join(out)


def ship():
    x, y = point(SHIP)
    x2, y2 = point(SHIP - 0.01)
    h = math.degrees(math.atan2(y2 - y, x2 - x))
    return f'''<g transform="translate({x:.1f} {y:.1f}) rotate({h:.1f}) scale(1.18)">
  <path d="M-30 -18 L-54 -40 L-6 -22 Z M-30 18 L-54 40 L-6 22 Z" fill="#b9a8ff"/>
  <path d="M62 0 C40 -26 8 -30 -34 -22 L-34 22 C8 30 40 26 62 0 Z" fill="#ffffff" stroke="{BG}" stroke-width="7" stroke-linejoin="round"/>
  <circle cx="16" cy="0" r="11" fill="#5b36c9"/>
  <rect x="-44" y="-13" width="12" height="26" rx="4" fill="#ffc83d"/>
</g>'''


DEFS = '''<defs>
<linearGradient id="violet" x1="0.2" y1="0" x2="0.75" y2="1"><stop offset="0" stop-color="#b79bff"/><stop offset=".5" stop-color="#7c4dff"/><stop offset="1" stop-color="#3d1f91"/></linearGradient>
<linearGradient id="amber" x1="0.2" y1="0" x2="0.75" y2="1"><stop offset="0" stop-color="#ffd7a8"/><stop offset=".5" stop-color="#ff8a4c"/><stop offset="1" stop-color="#a8351c"/></linearGradient>
<linearGradient id="ring" gradientUnits="userSpaceOnUse" x1="120" y1="700" x2="900" y2="330"><stop offset="0" stop-color="#ffb52e"/><stop offset=".6" stop-color="#ffd84d"/><stop offset="1" stop-color="#ffe98a"/></linearGradient>
<radialGradient id="shadeV" gradientUnits="userSpaceOnUse" cx="%(lx)d" cy="%(ly)d" r="%(sr)d"><stop offset=".45" stop-color="#1c0f4a" stop-opacity="0"/><stop offset="1" stop-color="#1c0f4a" stop-opacity=".55"/></radialGradient>
<radialGradient id="shadeA" gradientUnits="userSpaceOnUse" cx="%(rx)d" cy="%(ry)d" r="%(sr)d"><stop offset=".45" stop-color="#4a1208" stop-opacity="0"/><stop offset="1" stop-color="#4a1208" stop-opacity=".5"/></radialGradient>
<clipPath id="discL"><circle cx="%(lcx).1f" cy="%(lcy).1f" r="%(r)d"/></clipPath>
<clipPath id="discR"><circle cx="%(rcx).1f" cy="%(rcy).1f" r="%(r)d"/></clipPath></defs>''' % dict(
    lx=CENTERS[0][0] - 30, ly=CENTERS[0][1] - 40, rx=CENTERS[1][0] - 30, ry=CENTERS[1][1] - 40, sr=R * 1.6, r=R,
    lcx=CENTERS[0][0], lcy=CENTERS[0][1], rcx=CENTERS[1][0], rcy=CENTERS[1][1])


def planet(c, grad, shade, clip, band1, band2):
    x, y = c
    return f'''<circle cx="{x:.1f}" cy="{y:.1f}" r="{R}" fill="url(#{grad})"/>
<g clip-path="url(#{clip})" fill="none" stroke-linecap="round">
<path d="M{x-R:.0f} {y-40:.0f} C{x-50:.0f} {y-18:.0f} {x+60:.0f} {y-52:.0f} {x+R:.0f} {y-90:.0f}" stroke="{band1}" stroke-width="22" opacity=".30"/>
<path d="M{x-R:.0f} {y+28:.0f} C{x-40:.0f} {y+50:.0f} {x+70:.0f} {y+12:.0f} {x+R:.0f} {y-30:.0f}" stroke="{band2}" stroke-width="14" opacity=".38"/>
<rect x="{x-R:.0f}" y="{y-R:.0f}" width="{2*R}" height="{2*R}" fill="url(#{shade})" stroke="none"/></g>'''


def planets():
    return (planet(CENTERS[0], "violet", "shadeV", "discL", "#d3c2ff", "#3d1f91")
            + planet(CENTERS[1], "amber", "shadeA", "discR", "#ffe9cf", "#8c2a12"))


def mark():
    gaps = "".join(f'<g clip-path="url(#{c})">{paths(FRONT, BG, 10)}</g>' for c in ("discL", "discR"))
    return paths(BACK, "url(#ring)") + planets() + gaps + paths(FRONT, "url(#ring)") + puffs() + ship()


def title(x, y, size, color, dot):
    f = TTFont("outfit-latin-800-normal.woff")
    gs, cmap, scale = f.getGlyphSet(), f.getBestCmap(), size / f["head"].unitsPerEm
    out, pen_x = [], 0
    for ch in "Orbit.":
        name = cmap[ord(ch)]
        p = SVGPathPen(gs)
        gs[name].draw(p)
        out.append(f'<path transform="translate({x+pen_x*scale:.1f} {y}) scale({scale:.5f} {-scale:.5f})" d="{p.getCommands()}" fill="{dot if ch=="." else color}"/>')
        pen_x += gs[name].width - 14
    return "".join(out), pen_x * scale


def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{DEFS}{body}</svg>\n'


bg = lambda w, h: f'<rect width="{w}" height="{h}" fill="{BG}"/>'
open("orbit-logo.svg", "w").write(svg(1024, 1024, bg(1024, 1024) + f'<g transform="translate(17 30)">{mark()}</g>'))
_, tw = title(0, 0, 250, "#fff", "#ffc83d")
word, _ = title((1024 - tw) / 2, 950, 250, "#ffffff", "#ffc83d")
open("orbit-logo-title.svg", "w").write(svg(1024, 1100, bg(1024, 1100) + f'<g transform="translate(17 -110)">{mark()}</g>' + word))
open("orbit-mark.svg", "w").write(svg(1024, 1024, f'<g transform="translate(17 30)">{mark()}</g>'))

# Horizontal lockup: mark on the left, wordmark on the right; fit_banner.py then crops to even margins.
MX0, MY0, MX1, MY1 = 95, 295, 895, 745
MARGIN, GAP, SIZE = 110, 90, 380
f = TTFont("outfit-latin-800-normal.woff")
gs = f.getGlyphSet()
o = BoundsPen(gs)
gs[f.getBestCmap()[ord("O")]].draw(o)
scale = SIZE / f["head"].unitsPerEm
o_mid = (o.bounds[1] + o.bounds[3]) / 2 * scale
_, tw = title(0, 0, SIZE, "#fff", "#ffc83d")
left = MARGIN + (MX1 - MX0) + GAP - o.bounds[0] * scale
W = round(left + tw - 10 + MARGIN)
H = (MY1 - MY0) + 2 * MARGIN
word, _ = title(left, MARGIN + (512 - MY0) + o_mid, SIZE, "#ffffff", "#ffc83d")
open("orbit-banner.svg", "w").write(svg(W, H, bg(W, H) + f'<g transform="translate({MARGIN-MX0} {MARGIN-MY0})">{mark()}</g>' + word))
