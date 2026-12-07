"""Ao v4 street: paints the town (ground, facades, roofs, interiors), cuts props from the generated sheets at the measured
benchmark sizes, and writes real client data: Ao.dat (8.60 layout) + Ao.cwm (64 px PNG sprites) + items.otb/items.xml +
street.otbm. Also writes a flat Python preview and world.json (doors, NPC, lights) for the Lua side.
usage: ao_v4_world.py OUTDIR"""
import sys, os, json, math
import numpy as np, cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tiles3')); sys.path.insert(0, HERE)
from ao_clean3 import process, quantize, key_bg, components, load, PAL, outline_img
from ao_palette import RAMPS, OUTLINE
import ao4_formats as F
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
GEN4 = '/workspace/mmo-notes/tiles/v4/gen'; GEN3 = '/workspace/mmo-notes/tiles/v3/gen'; V3 = '/workspace/mmo-notes/tiles/v3/out'
STRIDER = '/workspace/mmo-notes/sprites/strider/v4/out'
T = 64; A = 32                      # screen px / art px per tile
W, H = 46, 24                       # map size in tiles
X0, Y0 = 1000, 1000                 # absolute position of local (0, 0)
rng = np.random.default_rng(1999)
R = {k: [np.array(c, np.float32) for c in v] for k, v in RAMPS.items()}
R['moss'] = [np.array(c, np.float32) for c in [(26, 36, 22), (46, 62, 32), (74, 96, 46)]]

# ======================================================================== helpers
def vnoise(h, w, cell, seed=None, oct=1):
    g = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(oct):
        c = max(1, int(cell / (2 ** o)))
        s = g.random((h // c + 3, w // c + 3)).astype(np.float32)
        big = cv2.resize(s, ((w // c + 3) * c, (h // c + 3) * c), interpolation=cv2.INTER_CUBIC)[:h, :w]
        out += big * amp; tot += amp; amp *= 0.5
    return out / tot
def tile_tex(tex, h, w, ox=0, oy=0):
    th, tw = tex.shape[:2]
    reps = (h // th + 2, w // tw + 2, 1)
    big = np.tile(tex, reps)
    return big[oy % th: oy % th + h, ox % tw: ox % tw + w]
def lerp(a, b, t): return a + (b - a) * t
def to_art(path):                   # screen-px (2px grid) RGBA/RGB file -> art-res array
    im = Image.open(path); return np.array(im.resize((im.width // 2, im.height // 2), Image.NEAREST)).astype(np.float32)
def paste_rgba(dst, src, x, y, mul=1.0):
    """alpha paste (art res) src float RGBA into dst float RGB at x, y (top-left), clipped"""
    h, w = src.shape[:2]; H_, W_ = dst.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W_, x + w), min(H_, y + h)
    if x0 >= x1 or y0 >= y1: return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]; a = (s[..., 3:4] / 255.0)
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - a) + s[..., :3] * mul * a
def shade_rect(img, x0, y0, x1, y1, f):
    img[max(0, y0):y1, max(0, x0):x1] *= f
def quant_art(rgb_art):             # art-res float RGB -> palette -> x2 nearest uint8 RGB
    q = quantize(np.clip(rgb_art, 0, 255).astype(np.uint8))
    return np.repeat(np.repeat(q, 2, 0), 2, 1)
def quant_rgba_art(rgba_art):
    q = quantize(np.clip(rgba_art[..., :3], 0, 255).astype(np.uint8)); a = (rgba_art[..., 3] > 127).astype(np.uint8) * 255
    o = np.dstack([q, a]); o[a == 0] = 0
    return np.repeat(np.repeat(o, 2, 0), 2, 1)

# ======================================================================== props from the generated sheets (benchmark sizes)
_sheets = {}
def sheet(name, gen=GEN4, by='band', band=220, ma=1500):
    k = (gen, name)
    if k not in _sheets:
        rgb = load(os.path.join(gen, name + '.jpg')); fg = key_bg(rgb); cs = components(fg, ma)
        cs.sort(key=(lambda c: c[0]) if by == 'x' else (lambda c: (round((c[1] + c[3] / 2) / band), c[0])))
        _sheets[k] = (rgb, fg, cs)
    return _sheets[k]
def prop(sheetname, i, gen=GEN4, by='band', **kw):
    rgb, fg, cs = sheet(sheetname, gen, by)
    return process(rgb, cs[i][4] & fg, **kw)
P = {}
# lamps: slim pole + real lantern head; 114 px tall box (benchmark ~114) on a 2x2 (128) canvas
P['lamp_cyan'] = prop('lamps', 0, by='x', th=114); P['lamp_green'] = prop('lamps', 1, by='x', th=114)
P['lamp_amber'] = prop('lamps', 2, by='x', th=114); P['lamp_short'] = prop('lamps', 3, by='x', th=96)
P['wall_lantern'] = prop('lamps', 5, by='x', th=64); P['torch_green'] = prop('lamps', 6, by='x', th=56); P['torch_blue'] = prop('lamps', 7, by='x', th=56)
P['counter'] = prop('shop', 0, tw=188); P['shelf_potions'] = prop('shop', 1, th=118); P['shelf_books'] = prop('shop', 2, th=118)
P['chest'] = prop('shop', 3, tw=56); P['crates'] = prop('shop', 4, tw=58); P['sack'] = prop('shop', 5, tw=46)
P['barrel_small'] = prop('shop', 6, th=56); P['herbs'] = prop('shop', 7, th=46); P['rug'] = prop('shop', 8, tw=150, do_outline=False)
P['bed'] = prop('house', 0, tw=112); P['table_round'] = prop('house', 1, tw=70); P['chair'] = prop('house', 2, th=56)
P['hearth'] = prop('house', 3, tw=104); P['cupboard'] = prop('house', 4, tw=60)
P['cafe_table'] = prop('house', 5, tw=56); P['cafe_chair'] = prop('house', 6, th=54); P['planter'] = prop('house', 7, tw=108)
P['fence'] = prop('house', 8, tw=124); P['fence_post'] = prop('house', 9, tw=50)
P['tree_ash'] = prop('nature', 0, tw=196); P['fir'] = prop('nature', 1, th=176); P['bush'] = prop('nature', 2, tw=62)
P['bush_flower'] = prop('nature', 3, tw=62); P['bush_red'] = prop('nature', 4, tw=60); P['tallgrass'] = prop('nature', 5, tw=50)
P['flowers'] = prop('nature', 6, tw=50)
P['sign_potion'] = prop('street', 0, th=104); P['sign_mug'] = prop('street', 1, th=104); P['notice'] = prop('street', 2, tw=96)
P['rain_barrel'] = prop('street', 3, th=60); P['cart'] = prop('street', 4, tw=112); P['firewood'] = prop('street', 5, tw=64)
P['windowbox'] = prop('street', 6, tw=44); P['chimney'] = prop('street', 7, th=64); P['bench'] = prop('street', 8, tw=100)
P['pots'] = prop('street', 9, tw=58)
# v3 sources re-cut at the benchmark: barrel 64x64 box, crate 60x60
P['barrel'] = prop('props', 0, gen=GEN3, th=64); P['crate'] = prop('props', 3, gen=GEN3, tw=60)
P['well'] = Image.open(os.path.join(V3, 'props', 'well.png')); P['anvil'] = Image.open(os.path.join(V3, 'props', 'anvil.png'))
npc = [prop('npc', i, th=82) for i in range(4)]          # front, left, right, back
os.makedirs(os.path.join(OUT, 'props'), exist_ok=True)
for k, v in P.items(): v.save(os.path.join(OUT, 'props', k + '.png'))
sizes = {k: v.size for k, v in P.items()}

# ======================================================================== layout
# north buildings: back wall row y0, front (street) facade row y1; south buildings mirror below the street
NB = [dict(id='house_w', x0=2, x1=7, roof='brown', wall='plaster', door=5, enter=False),
      dict(id='shop', x0=9, x1=16, roof='red', wall='plaster', door=13, enter=True, floor='oak'),
      dict(id='tavern', x0=18, x1=25, roof='red', wall='brick', door=21, enter=False),
      dict(id='house', x0=29, x1=34, roof='brown', wall='plaster', door=32, enter=True, floor='pine'),
      dict(id='smithy', x0=36, x1=42, roof='slate', wall='stone', door=38, enter=False)]
for b in NB: b.update(y0=3, y1=8, side='N')
SB = [dict(id='s1', x0=1, x1=7, roof='red', wall='plaster'), dict(id='s2', x0=9, x1=15, roof='slate', wall='stone'),
      dict(id='s3', x0=21, x1=28, roof='brown', wall='brick'), dict(id='s4', x0=30, x1=35, roof='red', wall='plaster'),
      dict(id='s5', x0=37, x1=43, roof='brown', wall='plaster')]
for b in SB: b.update(y0=16, y1=21, side='S', door=None, enter=False)
BUILD = NB + SB
for gi, b in enumerate(BUILD): b['group'] = 40 + gi * 3          # roof group (written as the roof grounds' minimap colour)

def in_b(x, y):
    for b in BUILD:
        if b['x0'] <= x <= b['x1'] and b['y0'] <= y <= b['y1']: return b
    return None
TT = [['grass'] * W for _ in range(H)]
for y in range(H):
    for x in range(W):
        if y == 9 or y in (14, 15): TT[y][x] = 'flag'
        elif 10 <= y <= 13: TT[y][x] = 'cobble'
        b = in_b(x, y)
        if b: TT[y][x] = {'oak': 'oak', 'pine': 'pine'}.get(b.get('floor'), 'stonefloor')
for y in range(3, 9):
    for x in (8, 17, 35, 43): TT[y][x] = 'dirt'
for y in range(4, 9):
    for x in (27, 28): TT[y][x] = 'dirt' if (x == 27 and y >= 6) else TT[y][x]
for y in range(15, 19):
    for x in range(17, 21): TT[y][x] = 'flag'

# ======================================================================== ground painter (art res)
GW, GH = W * A, H * A
def grass_tex(h, w, seed):
    n1 = vnoise(h, w, 24, seed, 3); n2 = vnoise(h, w, 6, seed + 1, 2)
    base = lerp(R['moss'][0], R['moss'][2], np.clip(n1[..., None] * 1.15 - 0.1, 0, 1))
    base = base * (0.85 + 0.3 * n2[..., None])
    g = np.random.default_rng(seed); blades = g.random((h, w)) < 0.06
    base[blades] = base[blades] * 1.35
    dry = vnoise(h, w, 40, seed + 5) > 0.68
    base[dry] = lerp(base[dry], R['hay'][0], 0.35)
    return base
def dirt_tex(h, w, seed):
    n = vnoise(h, w, 10, seed, 3)
    base = lerp(R['leather'][0], R['leather'][2], n[..., None]); g = np.random.default_rng(seed)
    peb = g.random((h, w)) < 0.025; base[peb] = R['stone'][3]
    return base
def plank_tex(h, w, seed, ramp):
    g = np.random.default_rng(seed); img = np.zeros((h, w, 3), np.float32)
    bh = 6
    for r0 in range(0, h, bh):
        x = -g.integers(0, 30)
        while x < w:
            L = g.integers(18, 44); tone = g.uniform(0.0, 1.0)
            c = lerp(ramp[1], ramp[3], tone * 0.8 + 0.1)
            x0, x1 = max(0, x), min(w, x + L)
            img[r0:r0 + bh, x0:x1] = c
            grain = vnoise(bh, max(1, x1 - x0), 3, int(g.integers(1e6)))
            img[r0:r0 + bh, x0:x1] *= (0.9 + 0.2 * grain[..., None])
            img[r0 + 1, x0:x1] *= 1.12
            if x1 - x0 > 2: img[r0:r0 + bh, x1 - 1] = ramp[0]
            if 0 < x0 < w - 3 and r0 + 2 < h and g.random() < 0.6: img[r0 + 2, x0 + 2] = ramp[0]
            x += L
        img[min(h - 1, r0 + bh - 1), :] = ramp[0]
    return img
def stonefloor_tex(h, w, seed):
    g = np.random.default_rng(seed); img = np.zeros((h, w, 3), np.float32)
    for y in range(0, h, 16):
        off = 8 if (y // 16) % 2 else 0
        for x in range(-off, w, 16):
            c = lerp(R['stone'][2], R['stone'][3], g.uniform(0.2, 0.9))
            img[y:y + 16, max(0, x):x + 16] = c
            img[y, max(0, x):x + 16] *= 1.15
            img[min(h - 1, y + 15), max(0, x):x + 16] = R['stone'][1]
            if x >= 0: img[y:y + 16, x] = R['stone'][1]
    return img * (0.9 + 0.2 * vnoise(h, w, 8, seed)[..., None])
def cobble_tex(h, w, seed, sp=8.0):
    """rounded cobbles: jittered-grid voronoi, bevel lit from the upper left, dark mortar gaps with moss"""
    g = np.random.default_rng(seed)
    seeds = np.ones((h, w), np.uint8)
    for yy in np.arange(sp / 2, h, sp * 0.86):
        row_off = (int(yy / (sp * 0.86)) % 2) * sp / 2
        for xx in np.arange(row_off, w + sp, sp):
            sx, sy = int(xx + g.uniform(-1.6, 1.6)), int(yy + g.uniform(-1.4, 1.4))
            if 0 <= sx < w and 0 <= sy < h: seeds[sy, sx] = 0
    _, lbl = cv2.distanceTransformWithLabels(seeds, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    edge = np.zeros((h, w), bool)
    edge[:, 1:] |= lbl[:, 1:] != lbl[:, :-1]; edge[1:, :] |= lbl[1:, :] != lbl[:-1, :]
    d = cv2.distanceTransform((~edge).astype(np.uint8), cv2.DIST_L2, 3)
    n = lbl.max() + 1
    tone = g.uniform(0, 1, n); warm = g.uniform(0, 1, n)
    base = lerp(R['stone'][3], R['stone'][5], tone[lbl][..., None] * 0.7)
    base = lerp(base, R['bone'][0] * 0.75, (warm[lbl][..., None] > 0.82) * 0.45)
    gx = cv2.Sobel(d, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(d, cv2.CV_32F, 0, 1, ksize=3)
    lit = np.clip(-(gx + gy) * 0.18, -1, 1)          # faces turned to the upper left catch light
    bev = np.clip(d / 2.5, 0, 1)
    img = base * (0.74 + 0.26 * bev[..., None]) * (1 + 0.2 * lit[..., None])
    img *= (0.92 + 0.12 * vnoise(h, w, 4, seed + 1)[..., None])
    img[edge] = R['stone'][1]
    mossy = edge & (vnoise(h, w, 12, seed + 2) > 0.74)
    img[mossy] = R['moss'][1]
    return img
road = None
plaza = to_art(os.path.join(V3, 'floor', 'plaza_A.png'))[..., :3]
TEX = {'grass': grass_tex(GH, GW, 11), 'dirt': dirt_tex(GH, GW, 12), 'cobble': cobble_tex(GH, GW, 77),
       'flag': tile_tex(plaza, GH, GW, 37, 11) * 1.04, 'oak': plank_tex(GH, GW, 13, [R['wood'][0], R['wood'][1], R['wood'][2], R['wood'][3]]),
       'pine': plank_tex(GH, GW, 14, [R['wood'][1], R['wood'][2], R['wood'][3], R['wood'][4]]) * 0.92, 'stonefloor': stonefloor_tex(GH, GW, 15)}
# soft-edged composition: grass/dirt bleed with noise into the paving, built surfaces stay crisp
lab = np.zeros((GH, GW), np.int16); names = list(TEX)
for y in range(H):
    for x in range(W): lab[y * A:(y + 1) * A, x * A:(x + 1) * A] = names.index(TT[y][x])
ground = np.zeros((GH, GW, 3), np.float32)
for i, n in enumerate(names): ground[lab == i] = TEX[n][lab == i]
soft = (lab == names.index('grass')) | (lab == names.index('dirt'))
edge_noise = vnoise(GH, GW, 5, 21, 2)
dist_in = cv2.distanceTransform(soft.astype(np.uint8), cv2.DIST_L2, 3); dist_out = cv2.distanceTransform((~soft).astype(np.uint8), cv2.DIST_L2, 3)
sd = np.where(soft, dist_in, -dist_out)          # >0 inside grass
grow = (sd + (edge_noise - 0.5) * 9) > 0
paving = ~soft & ((lab == names.index('flag')) | (lab == names.index('cobble')))
take = grow & paving                               # grass creeping over paving edges
ground[take] = TEX['grass'][take]
recede = ~grow & soft & ~((lab == names.index('dirt')))
ground[recede] = TEX['flag'][recede] * 0.92
# dark seam on the grass edge
gm = (grow | (soft & ~recede)).astype(np.uint8)
edge = (cv2.dilate(gm, np.ones((3, 3), np.uint8)) > 0) & (gm == 0)
ground[edge] *= 0.7
# curbs along the street (row 10 top and row 13 bottom)
def curb(yart, down):
    g = np.random.default_rng(yart)
    x = 0
    while x < GW:
        L = int(g.integers(8, 15)); c = lerp(R['stone'][3], R['stone'][4], g.uniform(0, 1))
        ground[yart:yart + 3, x:x + L] = c; ground[yart, x:x + L] *= 1.12; ground[yart + 2, x:x + L] *= 0.85
        ground[yart:yart + 3, min(GW - 1, x + L - 1)] = R['stone'][1]; x += L
    gy = yart + 3 if down else yart - 1
    ground[gy, :] = R['stone'][1] * 0.9
curb(10 * A, True); curb(14 * A - 3, False)
# wheel ruts: subtle darker bands along the street
for ry in (11 * A + 6, 12 * A + 22):
    band = vnoise(4, GW, 30, ry)[..., None]
    ground[ry:ry + 4] *= (0.86 + 0.08 * band)
# drop shadow along the north facades (sun from the south-west, soft 2-step) and under props, painted later
for b in NB:
    shade_rect(ground, b['x0'] * A, (b['y1'] + 1) * A, (b['x1'] + 1) * A, (b['y1'] + 1) * A + 4, 0.72)
    shade_rect(ground, b['x0'] * A, (b['y1'] + 1) * A + 4, (b['x1'] + 1) * A, (b['y1'] + 1) * A + 7, 0.86)
# grates + puddles + decals
def grate(tx, ty):
    x0, y0 = tx * A + 4, ty * A + 9; w, h = 24, 14
    ground[y0 - 1:y0 + h + 1, x0 - 1:x0 + w + 1] = R['stone'][1]
    ground[y0:y0 + h, x0:x0 + w] = R['stone'][2] * 0.9
    for i in range(1, w, 4): ground[y0 + 1:y0 + h - 1, x0 + i:x0 + i + 2] = np.array(OUTLINE, np.float32)
    ground[y0, x0:x0 + w] *= 1.3
grate(20, 13); grate(33, 10); grate(6, 13)
for i, (tx, ty) in enumerate([(14, 12), (24, 11), (38, 13), (9, 10), (30, 12)]):
    pud = to_art(os.path.join(V3, 'floor', 'puddle%d.png' % (i % 5)))
    paste_rgba(ground, pud, tx * A + 2, ty * A + 8)
def scatter(cx, cy, r, n, cols, seed):
    g = np.random.default_rng(seed)
    for _ in range(n):
        x = int(cx + g.normal(0, r)); y = int(cy + g.normal(0, r * 0.6))
        if 0 <= x < GW - 2 and 0 <= y < GH - 1:
            c = cols[int(g.integers(len(cols)))]; ground[y, x:x + 2] = c
            if g.random() < 0.4: ground[y + 1, x] = c * 0.7
leafc = [R['ember'][2] * 0.8, R['mustard'][1], R['brick'][1], R['hay'][0]]
scatter(27 * A, 9 * A + 8, 14, 70, leafc, 1); scatter(29 * A, 10 * A + 8, 18, 40, leafc, 2); scatter(24 * A, 10 * A, 20, 25, leafc, 3)
scatter(5 * A, 1 * A + 20, 18, 30, leafc, 4); scatter(22 * A, 2 * A, 20, 30, leafc, 5); scatter(18 * A, 14 * A + 10, 16, 30, leafc, 6)
scatter(39 * A, 9 * A + 20, 12, 40, [R['leather'][0], np.array(OUTLINE, np.float32) * 2, R['stone'][1]], 7)   # soot by the anvil
# interior rugs (flat, painted into the floor)
rug = np.array(P['rug'].resize((P['rug'].width // 2, P['rug'].height // 2), Image.NEAREST)).astype(np.float32)
paste_rgba(ground, rug, 11 * A + 22, 6 * A - 2)
paste_rgba(ground, rug, 30 * A + 24, 6 * A - 4)

# ======================================================================== walls / facades / roofs
def wall_colors(kind):
    if kind == 'brick': return R['brick'][1] * 0.92, R['brick'][2] * 0.95
    if kind == 'stone': return R['stone'][2], R['stone'][3]
    return R['bone'][0] * 0.78, R['bone'][0] * 0.95
def stones(img, x0, y0, x1, y1, seed, ramp=('stone', 2, 4), rowh=6):
    g = np.random.default_rng(seed); r = R[ramp[0]]
    for y in range(y0, y1, rowh):
        x = x0 - int(g.integers(0, 8))
        while x < x1:
            L = int(g.integers(6, 13)); c = lerp(r[ramp[1]], r[ramp[2]], g.uniform(0, 0.8))
            xa, xb = max(x0, x), min(x1, x + L)
            img[y:min(y1, y + rowh), xa:xb] = c
            img[y, xa:xb] *= 1.14; img[min(y1, y + rowh) - 1, xa:xb] *= 0.72
            if xb < x1: img[y:min(y1, y + rowh), xb - 1] = r[max(0, ramp[1] - 1)] * 0.8
            x += L
def bricks(img, x0, y0, x1, y1, seed):
    g = np.random.default_rng(seed)
    for i, y in enumerate(range(y0, y1, 4)):
        off = 3 if i % 2 else 0
        for x in range(x0 - off, x1, 7):
            c = lerp(R['brick'][0], R['brick'][2], g.uniform(0.25, 0.8))
            xa, xb = max(x0, x), min(x1, x + 7)
            img[y:min(y1, y + 4), xa:xb] = c; img[min(y1, y + 4) - 1, xa:xb] = R['brick'][0] * 0.7
            if xb - 1 >= xa: img[y:min(y1, y + 4), xb - 1] = R['brick'][0] * 0.7
def window(img, cx, top, glow):
    w, h = 14, 17
    x0 = cx - w // 2
    img[top - 1:top + h + 1, x0 - 1:x0 + w + 1] = R['wood'][0]          # frame
    glass = lerp(R['navy'][0], R['navy'][1], 0.5) if not glow else lerp(R['gold'][2], R['gold'][3], 0.6)
    img[top:top + h, x0:x0 + w] = glass
    if glow: img[top + h // 2:top + h, x0:x0 + w] = lerp(R['gold'][1], R['gold'][2], 0.5)
    img[top:top + h, cx - 1:cx + 1] = R['wood'][1]; img[top + h // 2 - 1:top + h // 2 + 1, x0:x0 + w] = R['wood'][1]
    img[top + 1:top + 4, x0 + 1:x0 + 3] = np.minimum(glass * 1.5, 255)  # glint
    img[top - 2, x0 - 2:x0 + w + 2] = R['wood'][2]                       # lintel
    # shutters
    for sx in (x0 - 6, x0 + w + 1):
        img[top:top + h, sx:sx + 5] = R['teal'][1]
        for yy in range(top + 2, top + h, 3): img[yy, sx:sx + 5] = R['teal'][0]
    img[top + h + 1:top + h + 3, x0 - 2:x0 + w + 2] = R['stone'][3]       # sill
def facade(b, interior=False):
    """front (y1) facade, 2 tiles tall, art res. returns (img RGBA float, door column index or None, window cols)"""
    n = b['x1'] - b['x0'] + 1; w, h = n * A, 2 * A
    img = np.zeros((h, w, 4), np.float32); img[..., 3] = 255
    rgb = img[..., :3]
    c0, c1 = wall_colors(b['wall'])
    if b['wall'] == 'brick': bricks(rgb, 0, 0, w, h, hash(b['id']) % 1000)
    elif b['wall'] == 'stone': stones(rgb, 0, 0, w, h, hash(b['id']) % 1000, ('stone', 2, 4), 7)
    else:
        n_ = vnoise(h, w, 6, 7, 2)[..., None]; rgb[:] = lerp(c0, c1, n_ * 0.8 + 0.1)
        stains = vnoise(h, w, 14, 8) > 0.72; rgb[stains] *= 0.88
    if b['wall'] == 'plaster':                     # timber frame
        for x in list(range(0, w, 2 * A)) + [w - 3]:
            rgb[:, max(0, x):x + 3] = R['wood'][1]; rgb[:, max(0, x)] = R['wood'][0]
        rgb[30:33, :] = R['wood'][1]; rgb[30, :] = R['wood'][2]
        for i in range(0, w - 2 * A + 1, 2 * A):
            if (i // (2 * A)) % 2 == 0 and not interior:     # diagonal braces in the upper panels
                for t in range(0, 26):
                    xx = i + 3 + int(t * (2 * A - 6) / 26); yy = 3 + t
                    if 0 <= xx < w - 2: rgb[yy, xx:xx + 2] = R['wood'][1]
    # plinth
    stones(rgb, 0, h - 12, w, h, 5 + n, ('stone', 1, 3), 6)
    rgb[h - 13, :] = R['stone'][1]
    # eave shadow at the top (the roof overhangs)
    shade_rect(rgb, 0, 0, w, 4, 0.55); shade_rect(rgb, 0, 4, w, 7, 0.78)
    door_col = None; win_cols = []
    if not interior:
        door_col = (b['door'] - b['x0']) if b.get('door') is not None else None
        for i in range(n):
            if i == door_col: continue
            if i in (0, n - 1) and n > 4 and b['wall'] != 'stone': continue
            if b['id'] == 'smithy' and i in (3, 4):
                continue
            cx = i * A + A // 2
            glow = b['side'] == 'N' and (i % 2 == 1)
            window(rgb, cx, 12, glow); win_cols.append(i)
        if b['id'] == 'smithy':                        # wide forge opening glowing from inside
            x0 = 3 * A + 4; x1 = 5 * A - 4
            rgb[22:h - 12, x0 - 2:x1 + 2] = R['stone'][1]
            rgb[24:h - 12, x0:x1] = lerp(R['ember'][2], R['ember'][3], vnoise(h - 36, x1 - x0, 4, 3)[..., None])
            rgb[24:28, x0:x1] = R['ember'][1]
        if door_col is not None:                       # door frame + transom (static part)
            cx = door_col * A + A // 2
            rgb[13:h, cx - 16:cx + 16] = R['wood'][0]
            rgb[14:32, cx - 14:cx + 14] = lerp(R['gold'][1], R['gold'][2], 0.4) if b.get('enter') else R['navy'][0]
            for t in range(-14, 14, 4): rgb[14:32, cx + t] = R['wood'][0]
            rgb[13, cx - 16:cx + 16] = R['wood'][2]; rgb[31:33, cx - 16:cx + 16] = R['wood'][1]
            rgb[h - 2:h, cx - 18:cx + 18] = R['stone'][3]          # step
    else:                                             # interior face of the back wall: wainscot
        rgb[h - 22:h - 12, :] = lerp(R['wood'][1], R['wood'][2], 0.5); rgb[h - 22, :] = R['wood'][3]
        shade_rect(rgb, 0, 0, w, h, 0.82)
    return img, door_col, win_cols
def door_leaf(open_):
    """lower door tile overlay (art 32x32 RGBA); the frame is part of the facade"""
    d = np.zeros((A, A, 4), np.float32)
    if not open_:
        d[0:30, 2:30, :3] = R['wood'][2]; d[0:30, 2:30, 3] = 255
        for x in range(2, 30, 5): d[0:30, x, :3] = R['wood'][1]
        d[0:30, 2, :3] = R['wood'][3]
        d[8:10, 2:30, :3] = R['leather'][0]; d[20:22, 2:30, :3] = R['leather'][0]   # iron straps
        d[14:17, 24:27, :3] = R['gold'][3]                                          # handle
    else:
        d[0:30, 2:30, :3] = np.array(OUTLINE, np.float32) * 1.4; d[0:30, 2:30, 3] = 255
        d[20:30, 6:30, :3] = R['wood'][1] * 0.8                                     # interior floor glimpse
        d[0:30, 2:7, :3] = R['wood'][2]; d[0:30, 2:7, 3] = 255; d[0:30, 2, :3] = R['wood'][3]  # leaf, edge-on
    return d
def roof(b):
    """roof seen from the south, art res: n tiles wide, (y1 - y0) tiles tall (screen rows y0-1 .. y1-2)"""
    n = b['x1'] - b['x0'] + 1; rows = b['y1'] - b['y0']; w, h = n * A, rows * A
    g = np.random.default_rng(hash(b['id']) % 10000)
    base = {'red': (R['brick'][0] * 1.1, R['brick'][2] * 0.95), 'brown': (R['wood'][1], R['wood'][3]), 'slate': (R['stone'][1], R['stone'][3])}[b['roof']]
    img = np.zeros((h, w, 3), np.float32)
    ridge = int(h * 0.26)
    # back slope (foreshortened, darker)
    for y in range(0, ridge, 3):
        for x in range(-(y // 3 % 2) * 3, w, 6):
            c = lerp(base[0], base[1], g.uniform(0.1, 0.6)) * 0.72
            img[y:y + 3, max(0, x):x + 6] = c; img[y + 2:y + 3, max(0, x):x + 6] *= 0.75
    # front slope: staggered barrel (mission) tiles - lit left flank, shadowed right flank, rounded overlapping noses
    prof = np.array([0.55, 1.22, 1.16, 1.02, 0.92, 0.80, 0.66], np.float32)
    y = ridge + 4; course = 0; ch = 7
    while y < h - 4:
        off = 3 if course % 2 else 0
        for x in range(-off, w, 7):
            t_ = g.uniform(0, 1); c = lerp(base[0], base[1], 0.25 + 0.6 * t_)
            if g.random() < 0.06: c = c * 0.78
            for k in range(7):
                xx = x + k
                if 0 <= xx < w: img[y:y + ch, xx] = c * prof[k]
            xa, xb = max(0, x), min(w, x + 7)
            if xb > xa:
                img[y + ch - 1, xa:xb] *= 0.5                              # nose shadow
                img[y + ch - 2, max(0, x + 1):min(w, x + 6)] *= 1.08
                if x >= 0: img[y + ch - 1, x] = img[y + ch - 1, x] * 0.6
        img[y:y + 1, :] *= 0.7                                            # shadow cast by the course above
        y += ch - 1; course += 1
    # vertical light falloff (lit lower slope, darker near the ridge) + weathering + moss
    fall = np.linspace(0.86, 1.06, h)[:, None, None]; img *= fall
    wn = vnoise(h, w, 12, 3 + n, 2)[..., None]; img *= (0.9 + 0.18 * wn)
    moss = (vnoise(h, w, 5, 40 + n, 2) > 0.8) & (np.arange(h)[:, None] > h * 0.6)
    img[moss] = lerp(img[moss], R['moss'][1], 0.4)
    # ridge cap
    img[ridge:ridge + 4] = lerp(base[0], base[1], 0.3) * 0.8; img[ridge] *= 1.3; img[ridge + 3] *= 0.6
    for x in range(0, w, 5): img[ridge:ridge + 4, x] *= 0.7
    # verge boards at the gable ends + eave fascia
    img[:, 0:2] = R['wood'][0]; img[:, w - 2:w] = R['wood'][0]; img[:, 2] *= 0.8; img[:, w - 3] *= 0.8
    img[h - 4:h - 1] = R['wood'][1]; img[h - 4] = R['wood'][2]; img[h - 1] = np.array(OUTLINE, np.float32)
    img[0] = np.array(OUTLINE, np.float32) * 1.5
    # chimney(s)
    ch_img = np.array(P['chimney'].resize((P['chimney'].width // 2, P['chimney'].height // 2), Image.NEAREST)).astype(np.float32)
    for cx in ([w // 4] if n < 7 else [w // 4, int(w * 0.72)]):
        paste_rgba(img, ch_img, cx - ch_img.shape[1] // 2, max(0, ridge - ch_img.shape[0] + 14))
        shade_rect(img, cx + ch_img.shape[1] // 2, ridge + 4, cx + ch_img.shape[1] // 2 + 6, ridge + 18, 0.75)
    return img

# ======================================================================== item registry + map
items = []; names = {}; groups = {}
tiles = {}                            # (x, y, z) local -> [ground_id, items...]
lights_dbg = []
def new_item(name, imgs, w, h, attrs, phases=1):
    t = F.Thing(w=w, h=h, phases=phases, attrs=attrs)
    for ph, im in enumerate(imgs): t.set(im, phase=ph)
    items.append(t); sid = 99 + len(items); names[sid] = name
    if 'ground' in attrs: groups[sid] = 1
    return sid
def put(x, y, z, iid, ground=False):
    st = tiles.setdefault((x, y, z), [None])
    if ground: st[0] = iid
    else: st.append(iid)
SOLID = dict(notWalkable=True, notMoveable=True, blockProjectile=True)
def A_(**kw):
    """attrs dict in the order the dat expects (ascending codes)"""
    order = ['ground', 'onBottom', 'onTop', 'notWalkable', 'notMoveable', 'blockProjectile', 'light', 'dontHide', 'displacement', 'animateAlways', 'minimapColor']
    return {k: kw[k] for k in order if k in kw}
BLOCK = new_item('blocker', [Image.new('RGBA', (64, 64))], 1, 1, A_(notWalkable=1, notMoveable=1, blockProjectile=1))
def flame_frames(im, n=4):
    """subtle sprite-side flicker: brighten/dim the saturated flame pixels per frame (light breathing is engine-side)"""
    a = np.array(im).astype(np.float32); rgb = a[..., :3]
    mx = rgb.max(-1); mn = rgb.min(-1); sat = (mx - mn) / (mx + 1)
    flame = (a[..., 3] > 0) & (mx > 150) & (sat > 0.45)
    out = []
    for k, f in enumerate([1.0, 1.12, 0.9, 1.06][:n]):
        b = a.copy(); b[..., :3][flame] = np.clip(rgb[flame] * f, 0, 255)
        q = quantize(b[..., :3].astype(np.uint8)); b[..., :3] = q; b[a[..., 3] == 0] = 0
        out.append(Image.fromarray(b.astype(np.uint8), 'RGBA'))
    return out
def place(name, im, fx, fy, solid=True, light=None, block=(), anim=False, shadow=True, onTop=False):
    """put prop image so its foot (bottom-centre) is at world screen px (fx, fy) (local coords). Returns anchor tile."""
    iw, ih = im.size; left, top = int(round(fx - iw / 2)), int(fy - ih); right, bottom = left + iw, fy
    ax, ay = (right - 1) // T, (bottom - 1) // T
    w, h = ax - left // T + 1, ay - top // T + 1
    ox, oy = (ax - w + 1) * T, (ay - h + 1) * T
    frames = flame_frames(im) if anim else [im]
    imgs = []
    for fr in frames:
        c = Image.new('RGBA', (w * T, h * T)); c.alpha_composite(fr, (left - ox, top - oy)); imgs.append(c)
    at = {}
    if solid: at.update(notWalkable=1, notMoveable=1, blockProjectile=1)
    else: at.update(notMoveable=1)
    if onTop: at['onTop'] = 1
    if light: at['light'] = light; lights_dbg.append((name, fx, fy, light))
    if anim: at['animateAlways'] = 1
    iid = new_item(name, imgs, w, h, A_(**at), phases=len(imgs))
    put(ax, ay, 7, iid)
    for bx, by in block:
        if (bx, by) != (ax, ay): put(bx, by, 7, BLOCK)
    if shadow:                      # soft contact shadow painted into the ground
        sw = max(6, int(iw * 0.36)); sh = max(3, sw // 3)
        yy, xx = np.mgrid[-sh:sh + 1, -sw:sw + 1]; e = (xx / sw) ** 2 + (yy / sh) ** 2 < 1
        cx, cy = int(fx / 2), int(fy / 2) - 1
        ys, xs = np.nonzero(e)
        for yv, xv in zip(ys + cy - sh, xs + cx - sw):
            if 0 <= yv < GH and 0 <= xv < GW: ground[yv, xv] *= 0.74
    return (ax, ay)
LC = dict(cyan=65, green=68, amber=199, ember=192)   # 6x6x6 light colour index: soft cyan (51,204,255), soft emerald (51,255,102), amber, ember
def tilec(x, y, dx=0, dy=0): return x * T + T // 2 + dx, (y + 1) * T - 6 + dy       # foot point in a tile

# ---- facades, walls, roofs as items
world = dict(doors=[], X0=X0, Y0=Y0, W=W, H=H, buildings=[])
for b in BUILD:
    n = b['x1'] - b['x0'] + 1
    fimg, door_col, win_cols = facade(b)
    fq = quant_rgba_art(fimg)                                      # 2*T tall, n*T wide (screen)
    grp = b['group']
    for i in range(n):
        x = b['x0'] + i
        upper = Image.fromarray(fq[0:T, i * T:(i + 1) * T].copy(), 'RGBA')
        lower = Image.fromarray(fq[T:2 * T, i * T:(i + 1) * T].copy(), 'RGBA')
        # upper half lives on the roof floor (z6, one tile down-right) so it hides with the roof = cutaway
        gid = new_item('%s facade top' % b['id'], [upper], 1, 1, A_(ground=100, minimapColor=grp))
        put(x + 1, b['y1'], 6, gid, ground=True)
        if i == door_col:
            dimg = Image.fromarray(np.dstack([fq[T:2 * T, i * T:(i + 1) * T, :3], np.full((T, T), 255, np.uint8)]), 'RGBA')
            out = []
            for op in (False, True):
                leaf = quant_rgba_art(door_leaf(op)); c = dimg.copy(); c.alpha_composite(Image.fromarray(leaf, 'RGBA'), (0, 0)); out.append(c)
            closed = new_item('%s door (closed)' % b['id'], [out[0]], 1, 1, A_(onBottom=1, notWalkable=1, notMoveable=1, blockProjectile=1))
            opened = new_item('%s door (open)' % b['id'], [out[1]], 1, 1, A_(onBottom=1, notMoveable=1, blockProjectile=1))
            put(x, b['y1'], 7, closed)
            world['doors'].append(dict(x=x, y=b['y1'], closed=closed, open=opened, building=b['id'], enter=b['enter']))
        else:
            lt = {'light': (2, LC['amber'])} if (i in win_cols and b['side'] == 'N' and i % 2 == 1) else {}
            if b['id'] == 'smithy' and i in (3, 4): lt = {'light': (4, LC['ember'])}
            fid = new_item('%s facade' % b['id'], [lower], 1, 1, A_(onBottom=1, notWalkable=1, notMoveable=1, blockProjectile=1, **lt))
            put(x, b['y1'], 7, fid)
    # back wall (inside face), 1x2 items on row y0
    bimg, _, _ = facade(b, interior=True); bq = quant_rgba_art(bimg)
    for i in range(n):
        im = Image.fromarray(bq[:, i * T:(i + 1) * T].copy(), 'RGBA')
        put(b['x0'] + i, b['y0'], 7, new_item('%s back wall' % b['id'], [im], 1, 2, A_(onBottom=1, notWalkable=1, notMoveable=1, blockProjectile=1)))
    # side walls: thin timber/stone bands, 2 tiles tall, on the outer edge of the end columns
    for side, x in (('L', b['x0']), ('R', b['x1'])):
        sw = np.zeros((2 * A, A, 4), np.float32)
        xa, xb = (0, 9) if side == 'L' else (A - 9, A)
        c0, c1 = wall_colors(b['wall'])
        sw[:, xa:xb, :3] = lerp(c0, c1, 0.4) * 0.8; sw[:, xa:xb, 3] = 255
        sw[:, xa + 1:xa + 3, :3] = R['wood'][1]; sw[:, xb - 2:xb, :3] = R['wood'][0]
        sw[0:3, xa:xb, :3] *= 1.25
        sq = Image.fromarray(quant_rgba_art(sw), 'RGBA')
        sid = new_item('%s side wall' % b['id'], [sq], 1, 2, A_(onBottom=1, notWalkable=1, notMoveable=1, blockProjectile=1))
        for y in range(b['y0'] + 1, b['y1']): put(x, y, 7, sid)
    # roof (z6), one tile down-right of the screen cells it covers
    rq = quant_art(roof(b)); rows = b['y1'] - b['y0']
    for j in range(rows):
        for i in range(n):
            im = Image.fromarray(np.dstack([rq[j * T:(j + 1) * T, i * T:(i + 1) * T], np.full((T, T), 255, np.uint8)]), 'RGBA')
            gid = new_item('%s roof' % b['id'], [im], 1, 1, A_(ground=100, minimapColor=grp))
            put(b['x0'] + i + 1, b['y0'] + j, 6, gid, ground=True)
    world['buildings'].append(dict(id=b['id'], x0=b['x0'], x1=b['x1'], y0=b['y0'], y1=b['y1'], group=grp, enter=b['enter']))
    Image.fromarray(fq, 'RGBA').save(os.path.join(OUT, 'props', 'facade_%s.png' % b['id']))
    Image.fromarray(rq).save(os.path.join(OUT, 'props', 'roof_%s.png' % b['id']))

# ---- interiors
# shop: shelves on the back wall, counter with the shopkeeper behind it, stock around
place('shelf potions', P['shelf_potions'], *tilec(10, 3, 34, 2), shadow=False)
place('shelf books', P['shelf_books'], *tilec(14, 3, 34, 2), shadow=False)
place('hanging herbs', P['herbs'], *tilec(12, 3, 16, -40), solid=False, shadow=False)
place('counter', P['counter'], 13 * T + T - P['counter'].width // 2, 5 * T + T - 8, block=[(11, 5), (12, 5), (13, 5)],
      light=(2, LC['amber']))
place('chest', P['chest'], *tilec(10, 7)); place('crates', P['crates'], *tilec(15, 7, 0, 2))
place('sack', P['sack'], *tilec(15, 4)); place('barrel small', P['barrel_small'], *tilec(10, 5))
# house: bed, hearth with fire, table and chairs, cupboard with candle
place('bed', P['bed'], 31 * T + T - P['bed'].width // 2, 5 * T + T - 6, block=[(30, 5), (31, 5), (30, 4), (31, 4)])
place('hearth', P['hearth'], *tilec(33, 3, 0, 8), light=(3, LC['ember']), anim=True, shadow=False, block=[(33, 4)])
place('round table', P['table_round'], *tilec(32, 6)); place('chair', P['chair'], *tilec(33, 6), solid=True)
place('cupboard', P['cupboard'], *tilec(30, 7), light=(2, LC['amber']))
# ---- street furniture: lamps at building corners and street edges, colours cycle (emerald / cyan / amber)
lamp_n = [(8, 'lamp_cyan', 'cyan'), (17, 'lamp_green', 'green'), (26, 'lamp_amber', 'amber'), (35, 'lamp_cyan', 'cyan'), (43, 'lamp_green', 'green')]
for x, im, col in lamp_n: place('street lamp ' + col, P[im], *tilec(x, 9, 0, 0), light=(5, LC[col]), anim=True)
lamp_s = [(4, 'lamp_amber', 'amber'), (13, 'lamp_cyan', 'cyan'), (22, 'lamp_green', 'green'), (31, 'lamp_amber', 'amber'), (40, 'lamp_cyan', 'cyan')]
for x, im, col in lamp_s: place('street lamp ' + col, P[im], *tilec(x, 14, 0, 0), light=(5, LC[col]), anim=True)
# wall torches / lantern on facades (on the sidewalk tile, hung on the wall)
place('wall lantern', P['wall_lantern'], *tilec(20, 9, 8, -44), solid=False, light=(3, LC['amber']), anim=True, shadow=False)
place('wall lantern', P['wall_lantern'], *tilec(22, 9, -8, -44), solid=False, light=(3, LC['amber']), anim=True, shadow=False)
place('wall torch green', P['torch_green'], *tilec(37, 9, 8, -40), solid=False, light=(3, LC['green']), anim=True, shadow=False)
place('wall torch blue', P['torch_blue'], *tilec(11, 9, 0, -40), solid=False, light=(3, LC['cyan']), anim=True, shadow=False)
place('wall torch blue', P['torch_blue'], *tilec(31, 9, -6, -40), solid=False, light=(3, LC['cyan']), anim=True, shadow=False)
# signs, sidewalk clutter
place('potion sign', P['sign_potion'], *tilec(15, 9, 10)); place('tavern sign', P['sign_mug'], *tilec(19, 9, -6))
place('rain barrel', P['rain_barrel'], *tilec(25, 9, 10)); place('barrel', P['barrel'], *tilec(17, 8))
place('crate', P['crate'], *tilec(8, 8)); place('crates', P['crates'], *tilec(35, 8)); place('barrel', P['barrel'], *tilec(43, 8))
place('anvil', P['anvil'], *tilec(39, 9, 4)); place('firewood', P['firewood'], *tilec(41, 9, 4))
place('flower box', P['pots'], *tilec(2, 9, 6)); place('bench', P['bench'], *tilec(28, 14, -8), block=[(27, 14)])
place('notice board', P['notice'], *tilec(9, 14, 6), block=[(8, 14)])
place('cart', P['cart'], *tilec(36, 14, 0), block=[(35, 14)])
# yard: autumn tree, well, bushes, fence
place('well', P['well'], *tilec(27, 6, 16, 4), block=[(27, 6), (28, 6), (27, 5), (28, 5)])
place('ash tree', P['tree_ash'], *tilec(27, 4, 8, -4), block=[(26, 4), (27, 4), (28, 4)])
for y in range(3, 9): put(26, y, 7, BLOCK)
place('hedge', P['bush'], *tilec(26, 8)); place('bush', P['bush_flower'], *tilec(26, 7, 4)); place('flowers', P['flowers'], *tilec(28, 8, 4), solid=False)
place('tallgrass', P['tallgrass'], *tilec(27, 3, -8), solid=False)
# terrace south of the street: orange tables and chairs, planters
for (tx, ty) in ((18, 16), (20, 16)):
    place('cafe table', P['cafe_table'], *tilec(tx, ty)); place('cafe chair', P['cafe_chair'], *tilec(tx - 1, ty, 6)); 
place('planter', P['planter'], *tilec(19, 18, -32), block=[(18, 18)])
place('bush', P['bush_red'], *tilec(16, 15)); place('bush', P['bush'], *tilec(16, 16)); place('bush', P['bush_flower'], *tilec(16, 17))
place('bush', P['bush'], *tilec(21, 15, -4)); place('flowers', P['flowers'], *tilec(17, 15, 6), solid=False)
for x in range(17, 21): put(x, 19, 7, BLOCK)
# verge / under-eave row 15: blocked (hedge line + pots), keeps the south roofs from hiding on the sidewalk
for x in range(W):
    if not (17 <= x <= 20): put(x, 15, 7, BLOCK)
for x, k in [(0, 'bush'), (6, 'bush_flower'), (8, 'bush'), (14, 'bush_red'), (24, 'bush'), (27, 'pots'), (33, 'bush_flower'), (38, 'bush'), (45, 'bush_red')]:
    place(k, P[k], *tilec(x, 15, 0, -4))
# alleys: blocked with stock so the next roof never hides by accident
for x in (8, 17, 35, 43):
    for y in range(3, 8): put(x, y, 7, BLOCK)
place('barrel', P['barrel'], *tilec(8, 6)); place('crates', P['crates'], *tilec(17, 6)); place('firewood', P['firewood'], *tilec(43, 6))
# map edges and backyards: firs and bushes, all blocked
for y in range(0, H):
    for x in (0, 1, 44, 45):
        if y in range(9, 15) and x in (1, 44): pass
        put(x, y, 7, BLOCK)
for (x, y) in [(1, 10), (1, 12), (44, 11), (44, 13), (0, 14), (45, 9)]:
    place('fir', P['fir'], *tilec(x, y, 0, 0), block=[(x, y)])
for y in range(0, 3):
    for x in range(W): put(x, y, 7, BLOCK)
for (x, y, k) in [(4, 1, 'tree_ash'), (13, 2, 'fir'), (22, 1, 'tree_ash'), (31, 2, 'fir'), (39, 1, 'tree_ash')]:
    place(k, P[k], *tilec(x, y, 0, 0))
for y in range(16, H):
    for x in range(W):
        if not in_b(x, y) and not (17 <= x <= 20 and y <= 18): put(x, y, 7, BLOCK)

# ---- ground items (every tile unique cut of the painted ground) after all shadows were painted
gq = quant_art(ground)
Image.fromarray(gq).save(os.path.join(OUT, 'ground.png'))
for y in range(H):
    for x in range(W):
        im = Image.fromarray(np.dstack([gq[y * T:(y + 1) * T, x * T:(x + 1) * T], np.full((T, T), 255, np.uint8)]), 'RGBA')
        put(x, y, 7, new_item('ground %s' % TT[y][x], [im], 1, 1, A_(ground=150, minimapColor=0)), ground=True)

# ---- margins: the town continues past the playable block (street runs on, gardens and firs), all blocked
MX, MY = 12, 8
MW, MH = (W + 2 * MX) * A, (H + 2 * MY) * A
marg = grass_tex(MH, MW, 91)
cob = cobble_tex(MH, MW, 92); fl = tile_tex(plaza, MH, MW, 37, 11) * 1.04
for y in range(H + 2 * MY):
    ly = y - MY
    for x in range(W + 2 * MX):
        sl = (slice(y * A, (y + 1) * A), slice(x * A, (x + 1) * A))
        if 10 <= ly <= 13: marg[sl] = cob[sl]
        elif ly in (9, 14, 15): marg[sl] = fl[sl]
for yy, down in ((10 + MY) * A, True), ((14 + MY) * A - 3, False):
    g_ = np.random.default_rng(yy); x = 0
    while x < MW:
        L = int(g_.integers(8, 15)); c = lerp(R['stone'][3], R['stone'][4], g_.uniform(0, 1))
        marg[yy:yy + 3, x:x + L] = c; marg[yy, x:x + L] *= 1.12; marg[yy + 2, x:x + L] *= 0.85; x += L
mq = quant_art(marg)
gm_rng = np.random.default_rng(5)
for y in range(-MY, H + MY):
    for x in range(-MX, W + MX):
        if 0 <= x < W and 0 <= y < H: continue
        sx, sy = (x + MX) * T, (y + MY) * T
        im = Image.fromarray(np.dstack([mq[sy:sy + T, sx:sx + T], np.full((T, T), 255, np.uint8)]), 'RGBA')
        put(x, y, 7, new_item('ground edge', [im], 1, 1, A_(ground=150, minimapColor=0)), ground=True)
        put(x, y, 7, BLOCK)
for (x, y) in [(-3, 9), (-6, 14), (-9, 9), (49, 9), (52, 14), (56, 9), (-4, 15), (50, 15)]:
    place('street lamp', P['lamp_amber' if (x + y) % 2 else 'lamp_cyan'], *tilec(x, y), light=(5, LC['amber' if (x + y) % 2 else 'cyan']), anim=True, shadow=False)
for _ in range(70):
    x = int(gm_rng.integers(-MX, W + MX)); y = int(gm_rng.integers(-MY, H + MY))
    if (0 <= x < W and 0 <= y < H) or 9 <= y <= 15: continue
    k = ['fir', 'fir', 'tree_ash', 'bush', 'bush_red', 'bush_flower'][int(gm_rng.integers(6))]
    place(k, P[k], *tilec(x, y), shadow=False)

# ======================================================================== creatures (outfits): Strider body, back items, shopkeeper
def shift_cells(img, n_rows, n_cols, dx):
    """move every 128 cell's content right by dx so the feet sit in the centre of the bottom-right (tile) cell"""
    out = Image.new('RGBA', img.size)
    for r in range(n_rows):
        for c in range(n_cols):
            cell = img.crop((c * 128, r * 128, c * 128 + 128, r * 128 + 128))
            o = Image.new('RGBA', (128, 128)); o.alpha_composite(cell, (dx, 0)) if dx >= 0 else None
            out.paste(o, (c * 128, r * 128))
    return out
def outfit_from_sheet(path, dx=32):
    sh = shift_cells(Image.open(path).convert('RGBA'), 4, 8, dx)
    t = F.Thing(w=2, h=2, phases=9, px=4, attrs={})
    for d in range(4):                         # rows N, E, S, W == Otc::Direction 0..3
        idle = sh.crop((0, d * 128, 128, d * 128 + 128))
        # idle = neutral pose (frame 1 of the walk cycle is 'neutral')
        idle = sh.crop((1 * 128, d * 128, 2 * 128, d * 128 + 128))
        t.set(idle, phase=0, x=d)
        for f in range(8): t.set(sh.crop((f * 128, d * 128, f * 128 + 128, d * 128 + 128)), phase=f + 1, x=d)
    return t
outfits = [outfit_from_sheet(os.path.join(STRIDER, 'strider_walk.png'))]
for nm in ('hammer', 'sword', 'staff'): outfits.append(outfit_from_sheet(os.path.join(STRIDER, 'strider_back_%s.png' % nm)))
npc_t = F.Thing(w=2, h=2, phases=1, px=4, attrs={})
for d, idx in ((0, 3), (1, 2), (2, 0), (3, 1)):          # N=back, E=right, S=front, W=left
    im = npc[idx]; c = Image.new('RGBA', (128, 128)); c.alpha_composite(im, (96 - im.width // 2, 124 - im.height)); npc_t.set(c, x=d)
outfits.append(npc_t)
# ======================================================================== write client data
bank = F.SpriteBank()
D = os.path.join(OUT, 'things'); os.makedirs(D, exist_ok=True)
F.write_dat(os.path.join(D, 'Ao.dat'), items, outfits, bank)
bank.write_cwm(os.path.join(D, 'Ao.cwm'))
F.write_otb(os.path.join(D, 'items.otb'), len(items), groups)
F.write_items_xml(os.path.join(D, 'items.xml'), names)
absd = {}
for (x, y, z), st in tiles.items(): absd[(X0 + x, Y0 + y, z)] = st
F.write_otbm(os.path.join(D, 'street.otbm'), X0 + W + 8, Y0 + H + 8, absd)
world.update(npc=dict(x=12, y=4, outfit=5, name='Odo the Chandler'), spawn=dict(x=6, y=11), outfits=dict(body=1, hammer=2, sword=3, staff=4),
             items=len(items), sprites=len(bank.pngs), lights=len(lights_dbg))
json.dump(world, open(os.path.join(D, 'world.json'), 'w'), indent=1)
json.dump({k: list(v) for k, v in sizes.items()}, open(os.path.join(OUT, 'prop_sizes.json'), 'w'), indent=1)
print('items', len(items), 'sprites', len(bank.pngs), 'tiles', len(tiles), 'lights', len(lights_dbg))

# ======================================================================== flat preview (engine-like draw order, no lights)
def preview(hide_group=None, path='preview.png'):
    can = Image.new('RGBA', (W * T, H * T), (0, 0, 0, 255))
    for z in (7, 6):
        off = 0 if z == 7 else T
        for y in range(H + 1):
            for x in range(W + 1):
                st = tiles.get((x, y, z))
                if not st: continue
                if z == 6 and hide_group is not None and items[st[0] - 100].attrs.get('minimapColor') == hide_group: continue
                for iid in ([st[0]] if st[0] else []) + st[1:]:
                    t = items[iid - 100]; im = t.images[(0, 0, 0, 0, 0)]
                    px, py = (x + 1) * T - im.width - off, (y + 1) * T - im.height - off
                    can.alpha_composite(im, (max(0, px), max(0, py)), (max(0, -px), max(0, -py)))
    can.save(os.path.join(OUT, path))
preview(None, 'preview.png')
preview(next(b['group'] for b in BUILD if b['id'] == 'shop'), 'preview_shop_open.png')

# ======================================================================== Lua data for the client module
def lua(v):
    if isinstance(v, dict): return '{' + ', '.join('%s = %s' % (k, lua(x)) for k, x in v.items()) + '}'
    if isinstance(v, (list, tuple)): return '{' + ', '.join(lua(x) for x in v) + '}'
    if isinstance(v, bool): return 'true' if v else 'false'
    if isinstance(v, str): return '"%s"' % v
    return str(v)
with open(os.path.join(D, 'aoworld_data.lua'), 'w') as f:
    f.write('-- generated by tools/ao/tiles4/ao_v4_world.py - do not edit\nAO_WORLD = ' + lua(world) + '\n')
