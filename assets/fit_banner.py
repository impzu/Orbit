# Crop the banner to what is actually drawn, with the same margin on all four sides.
import io, re
from PIL import Image
from playwright.sync_api import sync_playwright
M = 56
src = open('orbit-banner.svg').read()
W, H = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', src).groups())
bare = src.replace(f'<rect width="{W}" height="{H}" fill="#110d24"/>', '')
def shot(b, svg, w, h, clear=False):
    pg = b.new_page(viewport={'width': w, 'height': h})
    pg.set_content('<style>body{margin:0;background:#110d24}svg{width:%dpx;height:%dpx;display:block}</style>' % (w, h) + svg)
    data = pg.screenshot(omit_background=clear); pg.close()
    return Image.open(io.BytesIO(data))
def bbox(im): return im.getchannel('A').point(lambda a: 255 if a > 20 else 0).getbbox()
with sync_playwright() as p:
    b = p.chromium.launch()
    x0, y0, x1, y1 = bbox(shot(b, bare, W, H, True))
    vx, vy, vw, vh = x0 - M, y0 - M, x1 - x0 + 2*M, y1 - y0 + 2*M
    out = re.sub(r'viewBox="0 0 \d+ \d+" width="\d+" height="\d+"', f'viewBox="{vx} {vy} {vw} {vh}" width="{vw}" height="{vh}"', src)
    out = out.replace(f'<rect width="{W}" height="{H}" fill="#110d24"/>', f'<rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" fill="#110d24"/>')
    open('orbit-banner.svg', 'w').write(out)
    dw = 480; dh = round(dw * vh / vw)
    shot(b, out, dw, dh).save('orbit-banner.png')
    check = shot(b, out.replace('fill="#110d24"/>', 'fill="none"/>', 1), vw, vh, True)
    l, t, r, btm = bbox(check)
    print('margins left/top/right/bottom:', l, t, vw - r, vh - btm)
    b.close()
