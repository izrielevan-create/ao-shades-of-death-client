"""Build all cleaned v2 plaza assets from the generated sheets in GEN into OUT/props/*.png"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ao_clean import *
GEN = sys.argv[1]; OUT = sys.argv[2]
os.makedirs(os.path.join(OUT, 'props'), exist_ok=True)
def ordered(fg, min_area=2500):
    cs = components(fg, min_area)
    cs.sort(key=lambda c: (round((c[1] + c[3] / 2) / 220), c[0]))
    return cs
def one(sheet, idx, name, **kw):
    rgb = load(os.path.join(GEN, sheet)); fg = key_bg(rgb); cs = ordered(fg)
    x, y, w, h, m = cs[idx]
    im = process(rgb, m & fg, **kw); im.save(os.path.join(OUT, 'props', name + '.png')); return im
def whole(sheet, name, **kw):
    rgb = load(os.path.join(GEN, sheet)); fg = key_bg(rgb)
    cs = components(fg, 20000); m = np.zeros(fg.shape, bool)
    for c in cs: m |= c[4]
    im = process(rgb, m & fg, **kw); im.save(os.path.join(OUT, 'props', name + '.png')); return im
sizes = {}
sizes['tavern'] = whole('tavern.jpg', 'tavern', scale=0.7).size
sizes['forge'] = whole('forge.jpg', 'forge', scale=0.7).size
sizes['well'] = whole('well.jpg', 'well', scale=0.31, snap=2).size
for i, n in enumerate(['wagon', 'stall']):
    sizes[n] = one('stall_wagon.jpg', i, n, scale=(0.42 if n == 'wagon' else 0.5), snap=2).size
rgb = load(os.path.join(GEN, 'props.jpg')); fg = key_bg(rgb); cs = ordered(fg, 1500)
print('props comps', [(int(c[0]), int(c[1]), int(c[2]), int(c[3])) for c in cs])
names = [('barrel0', 40), ('barrel1', 40), ('barrel_side', 46), ('crate_rune', 44), ('bucket', 26), ('hay0', 70), ('hay1', 56), ('anvil', 46)]
for (n, w), c in zip(names, cs):
    im = process(rgb, c[4] & fg, target_w=w, snap=2); im.save(os.path.join(OUT, 'props', n + '.png')); sizes[n] = im.size
rgb = load(os.path.join(GEN, 'lights.jpg')); fg = key_bg(rgb); cs = ordered(fg, 3000)
print('light comps', [(int(c[0]), int(c[1]), int(c[2]), int(c[3])) for c in cs])
for (n, h), c in zip([('lantern', 150), ('torch_green', 118), ('torch_blue', 118), ('banner', 150)], cs):
    im = process(rgb, c[4] & fg, target_h=h, snap=2); im.save(os.path.join(OUT, 'props', n + '.png')); sizes[n] = im.size
json.dump(sizes, open(os.path.join(OUT, 'sizes.json'), 'w'))
print(sizes)
