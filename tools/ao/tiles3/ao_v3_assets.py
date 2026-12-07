"""v3 assets: every sprite is rebuilt on ONE art grid (1 art px = 2 screen px) at Tibia-proportion sizes (tile 64 px).
python3 ao_v3_assets.py GEN OUT"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ao_clean3 import *
GEN = sys.argv[1]; OUT = sys.argv[2]
os.makedirs(os.path.join(OUT, 'props'), exist_ok=True); os.makedirs(os.path.join(OUT, 'decals'), exist_ok=True)
def ordered(fg, min_area=2500, band=220):
    cs = components(fg, min_area); cs.sort(key=lambda c: (round((c[1] + c[3] / 2) / band), c[0])); return cs
def sheet(name, ma, band):
    rgb = load(os.path.join(GEN, name)); fg = key_bg(rgb); return rgb, fg, ordered(fg, ma, band)
sizes = {}
def whole(f, name, **kw):
    rgb = load(os.path.join(GEN, f)); fg = key_bg(rgb)
    m = np.zeros(fg.shape, bool)
    for c in components(fg, 20000): m |= c[4]
    im = process(rgb, m & fg, **kw); im.save(os.path.join(OUT, 'props', name + '.png')); sizes[name] = im.size
whole('tavern.jpg', 'tavern', scale=0.8)
whole('forge.jpg', 'forge', scale=0.8)
whole('well.jpg', 'well', tw=128)
rgb, fg, cs = sheet('stall_wagon.jpg', 2500, 220)
for (n, kw), c in zip([('wagon', dict(tw=164)), ('stall', dict(tw=150))], cs):
    im = process(rgb, c[4] & fg, **kw); im.save(os.path.join(OUT, 'props', n + '.png')); sizes[n] = im.size
rgb, fg, cs = sheet('props.jpg', 1500, 220)
for (n, w), c in zip([('barrel0', 42), ('barrel1', 42), ('barrel_side', 48), ('crate_rune', 44), ('bucket', 26), ('hay0', 70), ('hay1', 56), ('anvil', 46)], cs):
    im = process(rgb, c[4] & fg, tw=w); im.save(os.path.join(OUT, 'props', n + '.png')); sizes[n] = im.size
rgb, fg, cs = sheet('lantern_posts.jpg', 3000, 300)
c = cs[1]; m0 = c[4] & fg; ys_, xs_ = np.nonzero(m0); sl = (slice(ys_.min(), ys_.max() + 1), slice(xs_.min(), xs_.max() + 1))
rg, mm = rgb[sl], m0[sl]; nw = int(rg.shape[1] * 1.8)
rg = cv2.resize(rg, (nw, rg.shape[0]), interpolation=cv2.INTER_CUBIC); mm = cv2.resize(mm.astype(np.uint8), (nw, mm.shape[0]), interpolation=cv2.INTER_NEAREST).astype(bool)
im = process(rg, mm, th=140); im.save(os.path.join(OUT, 'props', 'lantern.png')); sizes['lantern'] = im.size
rgb, fg, cs = sheet('torches.jpg', 3000, 250)
for n, i in (('torch_green', 1), ('torch_blue', 4)):
    im = process(rgb, cs[i][4] & fg, th=96); im.save(os.path.join(OUT, 'props', n + '.png')); sizes[n] = im.size
rgb, fg, cs = sheet('lights.jpg', 3000, 220)
im = process(rgb, cs[3][4] & fg, th=112); im.save(os.path.join(OUT, 'props', 'banner.png')); sizes['banner'] = im.size
rgb, fg, cs = sheet('clutter.jpg', 1500, 200)
for (n, kw), c in zip([('haystack', dict(tw=66)), ('sacks', dict(tw=46)), ('bench', dict(tw=84)), ('signpost', dict(th=84)), ('firewood', dict(tw=56)),
                       ('rope', dict(tw=42)), ('crates2', dict(tw=54)), ('wheel', dict(th=62)), ('rack', dict(tw=66)), ('trough', dict(tw=72)), ('rubble', dict(tw=46))], cs):
    im = process(rgb, c[4] & fg, **kw); im.save(os.path.join(OUT, 'props', n + '.png')); sizes[n] = im.size
rgb, fg, cs = sheet('decals.jpg', 3000, 200)
D = [(2, 'moss', 72), (3, 'lichen', 64), (4, 'dirt', 70), (5, 'straw', 56), (6, 'hole', 50), (7, 'leaves', 56), (10, 'bones', 42), (11, 'soot', 64)]
for i, n, w in D:
    c = cs[i]; m = c[4] & fg
    im = process(rgb, m, tw=w, bright=1.05, do_outline=False, sharpen=True); im.save(os.path.join(OUT, 'decals', n + '.png'))
json.dump(sizes, open(os.path.join(OUT, 'sizes.json'), 'w'))
print(sizes)
