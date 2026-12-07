"""Rendered preview of the plaza (same layering the client uses). python3 ao_preview.py TILESDIR OUT.png [hx hy] [frame]"""
import sys, os, json
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'palette'))
from ao_palette import POOL_ALPHA
T = 32
def render(d, hx, hy, dirn='S', fr=0, vw=640, vh=360, flick=0):
    m = json.load(open(os.path.join(d, 'plaza_map.json')))
    W, H = m['w'] * T, m['h'] * T
    world = Image.open(os.path.join(d, 'plaza_base.png')).convert('RGBA')
    pools = {k: Image.open(os.path.join(d, 'lights', 'pool_%s.png' % k)) for k in m['pool_r']}
    strong = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    for L in m['lights']:
        p = pools[L['kind']]; strong.alpha_composite(p, (int(L['x'] * T - p.width // 2), int(L['y'] * T - p.height // 2))) if False else None
    # alpha-over compositing of pools onto the world (strong layer under props)
    def lay(img, scale=1.0):
        for L in m['lights']:
            p = pools[L['kind']]
            if scale != 1.0:
                p = p.copy(); a = p.split()[3].point(lambda v: int(v * scale)); p.putalpha(a)
            img.alpha_composite(p, (int(L['x'] * T - p.width // 2), int(L['y'] * T - p.height // 2)))
    lit = world.copy()
    # strong pools tint floor only
    lay(lit, 1.0)
    # props y-sorted with hero
    items = []
    for p in m['props']:
        n = p['n']; path = os.path.join(d, 'props', n + '.png')
        im = Image.open(path).convert('RGBA')
        if n in ('lantern', 'torch_green', 'torch_blue'):
            w = im.width // 3; k = (fr // 2 + int(p['x'] * 3)) % 3; im = im.crop((k * w, 0, k * w + w, im.height))
        items.append((p['y'], im, p['x'] * T - im.width / 2, p['y'] * T - im.height))
    hero = Image.open(os.path.join(d, 'strider_walk.png')).convert('RGBA')
    row = {'N': 0, 'E': 1, 'S': 2, 'W': 3}[dirn]
    hf = hero.crop((fr * 64, row * 64, fr * 64 + 64, row * 64 + 64))
    from PIL import ImageDraw
    sh = Image.new('RGBA', (64, 64), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse([20, 55, 43, 62], fill=(8, 6, 14, 140)); lit.alpha_composite(sh, (int(hx * T - 32), int(hy * T - 59)))
    items.append((hy, hf, hx * T - 32, hy * T - 59))
    for y, im, x, yy in sorted(items, key=lambda t: t[0]):
        lit.alpha_composite(im, (int(x), int(yy))) if x >= 0 and yy >= 0 else lit.paste(im, (int(x), int(yy)), im)
    lit.alpha_composite(Image.open(os.path.join(d, 'night.png')).convert('RGBA'))
    top = Image.new('RGBA', (W, H), (0, 0, 0, 0)); lay(top, 0.25); lit.alpha_composite(top)
    cx, cy = int(hx * T), int(hy * T - 20)
    x0 = max(0, min(W - vw, cx - vw // 2)); y0 = max(0, min(H - vh, cy - vh // 2))
    return lit.crop((x0, y0, x0 + vw, y0 + vh)).resize((vw * 2, vh * 2), Image.NEAREST)
if __name__ == '__main__':
    d, out = sys.argv[1], sys.argv[2]
    hx = float(sys.argv[3]) if len(sys.argv) > 3 else 24.0; hy = float(sys.argv[4]) if len(sys.argv) > 4 else 20.2
    render(d, hx, hy).convert('RGB').save(out)
