"""Ao v5 street (v4 + calm road/sidewalk, visible south fronts, enterable tavern/smithy/inn, warm tight lamp pools anchored
at the lamp heads). Paints the town (ground, facades, roofs, interiors), cuts props from the generated sheets at the measured
benchmark sizes, and writes real client data: Ao.dat (8.60 layout) + Ao.cwm (64 px PNG sprites) + items.otb/items.xml +
street.otbm. Also writes a flat Python preview and world.json (doors, NPC, lights) for the Lua side.
usage: ao_v5_world.py OUTDIR"""
import sys, os, json, math
import numpy as np, cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tiles3')); sys.path.insert(0, HERE)
from ao_clean3 import process, quantize, key_bg, components, load, PAL, outline_img
from ao_palette import RAMPS, OUTLINE
import ao5_formats as F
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
      dict(id='tavern', x0=18, x1=25, roof='red', wall='brick', door=21, enter=True, floor='pine'),
      dict(id='house', x0=29, x1=34, roof='brown', wall='plaster', door=32, enter=True, floor='pine'),
      dict(id='smithy', x0=36, x1=42, roof='slate', wall='stone', door=38, enter=True)]
for b in NB: b.update(y0=3, y1=8, side='N')
# south buildings: street facade on row y0 (1x2 z7 items, always visible = 'false front'), roof z6 from y0+2, back wall row y1
SB = [dict(id='cooper', x0=1, x1=7, roof='red', wall='plaster', door=4, enter=False),
      dict(id='chandlery', x0=9, x1=15, roof='slate', wall='stone', door=12, enter=False),
      dict(id='inn', x0=21, x1=28, roof='brown', wall='brick', door=24, enter=True, floor='oak'),
      dict(id='weaver', x0=30, x1=35, roof='red', wall='plaster', door=33, enter=False),
      dict(id='granary', x0=37, x1=43, roof='brown', wall='plaster', door=40, enter=False)]
for b in SB: b.update(y0=16, y1=21, side='S')
BUILD = NB + SB
for gi, b in enumerate(BUILD): b['group'] = 40 + gi * 3          # roof group (written as the roof grounds' minimap colour)

def in_b(x, y):
    for b in BUILD:
        if b['x0'] <= x <= b['x1'] and b['y0'] <= y <= b['y1']: return b
    return None
TT = [['grass'] * W for _ in range(H)]
for y in range(H):
    for x in range(W):
        if y in (9, 14, 15): TT[y][x] = 'flag'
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
MX, MY = 12, 8                                        # margin tiles around the playable block
MW, MH = (W + 2 * MX) * A, (H + 2 * MY) * A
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
def road_tex(h, w, seed, sp=13.0, wear_rows=()):
    """v5 road: large calm setts (jittered-grid voronoi, ~26 screen px), narrow tone range, thin dark joints, a soft bevel.
    wear_rows: art-y centres of worn lanes - stones there are flatter, smoother and a touch lighter (polished by wheels/feet)."""
    g = np.random.default_rng(seed)
    seeds = np.ones((h, w), np.uint8)
    for yy in np.arange(sp / 2, h, sp * 0.9):
        row_off = g.uniform(0, sp)
        xx = row_off - sp
        while xx < w + sp:
            xx += sp * g.uniform(0.85, 1.45)
            sx, sy = int(xx + g.uniform(-2.5, 2.5)), int(yy + g.uniform(-3.2, 3.2))
            if 0 <= sx < w and 0 <= sy < h: seeds[sy, sx] = 0
    _, lbl = cv2.distanceTransformWithLabels(seeds, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    edge = np.zeros((h, w), bool)
    edge[:, 1:] |= lbl[:, 1:] != lbl[:, :-1]; edge[1:, :] |= lbl[1:, :] != lbl[:-1, :]
    d = cv2.distanceTransform((~edge).astype(np.uint8), cv2.DIST_L2, 3)
    n = lbl.max() + 1
    tone = g.uniform(0, 1, n)
    base = lerp(R['stone'][3], R['stone'][4], 0.25 + tone[lbl][..., None] * 0.45)     # calm: one ramp step of spread
    yy_ = np.arange(h, dtype=np.float32)[:, None]
    wear = np.zeros((h, w), np.float32)
    for wy, ww in wear_rows:
        wear = np.maximum(wear, np.clip(1 - np.abs(yy_ - wy) / ww, 0, 1) * (0.75 + 0.25 * vnoise(h, w, 30, seed + int(wy))))
    gx = cv2.Sobel(d, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(d, cv2.CV_32F, 0, 1, ksize=3)
    lit = np.clip(-(gx + gy) * 0.12, -1, 1) * (1 - 0.7 * wear)
    bev = np.clip(d / 2.2, 0, 1)
    bevel_amt = 0.16 * (1 - 0.6 * wear)
    img = base * ((1 - bevel_amt) + bevel_amt * bev)[..., None] * (1 + 0.14 * lit[..., None])
    img *= (1 + 0.13 * wear)[..., None]                                       # polished lanes
    img *= (0.96 + 0.06 * vnoise(h, w, 18, seed + 1)[..., None])               # very low-frequency staining only
    img[edge] = lerp(R['stone'][1], R['stone'][2], 0.35)
    return img
def slab_tex(h, w, seed):
    """v5 sidewalk: big rectangular sandstone slabs (32x24 screen), warm, flat, thin joints, a few hairline cracks"""
    g = np.random.default_rng(seed); img = np.zeros((h, w, 3), np.float32)
    warm0 = lerp(R['bone'][0], R['hay'][0], 0.25) * 0.86; warm1 = lerp(R['bone'][0], R['bone'][1], 0.35) * 0.9
    sh, row = 12, 0
    for y in range(0, h, sh):
        x = -int(g.integers(0, 16)) if row % 2 else 0
        while x < w:
            L = int(g.integers(14, 21)); c = lerp(warm0, warm1, g.uniform(0.15, 0.85))
            xa, xb = max(0, x), min(w, x + L)
            img[y:y + sh, xa:xb] = c
            img[y, xa:xb] *= 1.06; img[min(h - 1, y + sh - 1), xa:xb] *= 0.9
            if xb - 1 >= 0: img[y:y + sh, xb - 1] = c * 0.62
            if g.random() < 0.12 and xb - xa > 8:                               # hairline crack
                cx = xa + int(g.integers(3, max(4, xb - xa - 3))); cy = y + 2
                for k in range(int(g.integers(4, 9))):
                    if cy + k < min(h, y + sh - 1): img[cy + k, min(w - 1, cx + (k // 3) * (1 if g.random() < .5 else -1))] *= 0.75
            x += L
        img[min(h - 1, y + sh - 1), :] *= 0.66
        row += 1
    return img * (0.95 + 0.08 * vnoise(h, w, 14, seed + 3)[..., None])
road = None
WEAR = ((11 * A + 2, 9.0), (12 * A + 22, 9.0))          # two worn wheel/foot lanes along the street (art y, half-width)
# grass / road / sidewalk are painted once over the whole town (margins included) so there is no seam at the block edge
BIG = {'grass': grass_tex(MH, MW, 11), 'cobble': road_tex(MH, MW, 77, wear_rows=tuple((wy + MY * A, ww) for wy, ww in WEAR)),
       'flag': slab_tex(MH, MW, 37)}
def inner(k): return BIG[k][MY * A:MY * A + GH, MX * A:MX * A + GW].copy()
TEX = {'grass': inner('grass'), 'dirt': dirt_tex(GH, GW, 12), 'cobble': inner('cobble'),
       'flag': inner('flag'), 'oak': plank_tex(GH, GW, 13, [R['wood'][0], R['wood'][1], R['wood'][2], R['wood'][3]]),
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
# curbs: raised kerb stones (5 art px) with a lit top, a dark gutter on the road side and a drop shadow
def curb(yart, down):
    g = np.random.default_rng(yart); x = 0
    while x < GW:
        L = int(g.integers(10, 18)); c = lerp(R['stone'][3], R['stone'][4], g.uniform(0.3, 0.9))
        ground[yart:yart + 5, x:x + L] = c
        ground[yart:yart + 2, x:x + L] *= 1.16                     # lit top face
        ground[yart + 4, x:x + L] *= 0.78
        ground[yart:yart + 5, min(GW - 1, x + L - 1)] = R['stone'][1]; x += L
    if down:                                                     # north kerb: face + gutter below it (road side)
        ground[yart + 5:yart + 7, :] = R['stone'][1] * 0.95; ground[yart + 7:yart + 9, :] *= 0.8
    else:                                                        # south kerb: gutter above it (road side)
        ground[yart - 3:yart - 1, :] = R['stone'][1] * 0.95; ground[yart - 5:yart - 3, :] *= 0.82
curb(10 * A, True); curb(14 * A - 5, False)
# drop shadow along the north facades
for b in NB:
    shade_rect(ground, b['x0'] * A, (b['y1'] + 1) * A, (b['x1'] + 1) * A, (b['y1'] + 1) * A + 4, 0.72)
    shade_rect(ground, b['x0'] * A, (b['y1'] + 1) * A + 4, (b['x1'] + 1) * A, (b['y1'] + 1) * A + 7, 0.86)
# grates + puddles (procedural: dark wet rim, sky-tinted water, a soft reflected highlight)
def grate(tx, ty):
    x0, y0 = tx * A + 4, ty * A + 9; w, h = 24, 14
    ground[y0 - 1:y0 + h + 1, x0 - 1:x0 + w + 1] = R['stone'][1]
    ground[y0:y0 + h, x0:x0 + w] = R['stone'][2] * 0.9
    for i in range(1, w, 4): ground[y0 + 1:y0 + h - 1, x0 + i:x0 + i + 2] = np.array(OUTLINE, np.float32)
    ground[y0, x0:x0 + w] *= 1.3
grate(20, 13); grate(33, 10); grate(6, 13)
def puddle(cx, cy, rx, ry, seed):
    g = np.random.default_rng(seed)
    yy, xx = np.mgrid[-ry - 3:ry + 4, -rx - 3:rx + 4]
    ang = np.arctan2(yy, xx); wob = 1 + 0.18 * np.sin(ang * 3 + g.uniform(0, 6)) + 0.1 * np.sin(ang * 5 + g.uniform(0, 6))
    r = np.sqrt((xx / rx) ** 2 + (yy / ry) ** 2) / wob
    ys, xs = yy + cy, xx + cx
    ok = (ys >= 0) & (ys < GH) & (xs >= 0) & (xs < GW)
    wet = ok & (r < 1.35); water = ok & (r < 1.0)
    ground[ys[wet], xs[wet]] *= 0.78                                           # wet stone darkens around the water
    t = np.clip((yy[water] + ry) / (2 * ry), 0, 1)[:, None]                    # sky gradient: lighter at the far (top) edge
    col = lerp(lerp(R['stone'][2], R['frost'][1], 0.45), lerp(R['stone'][1], R['navy'][0], 0.5), t)
    ground[ys[water], xs[water]] = lerp(ground[ys[water], xs[water]], col, 0.7)    # the stones still read through the water
    hl = water & (np.abs(yy + ry * 0.4) < 1.0) & (np.abs(xx + rx * 0.15) < rx * 0.35)
    ground[ys[hl], xs[hl]] = lerp(ground[ys[hl], xs[hl]], R['frost'][2], 0.5)     # soft reflected sky streak
    rim = ok & (r >= 0.92) & (r < 1.04) & (yy < 0); ground[ys[rim], xs[rim]] *= 0.7
for i, (tx, ty, rx, ry) in enumerate([(14, 12, 15, 6), (24, 11, 10, 4), (38, 13, 13, 5), (9, 10, 9, 4), (30, 12, 17, 6)]):
    puddle(tx * A + 16, ty * A + 18, rx, ry, 300 + i)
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
    if b['side'] == 'S' and not interior:          # false front: coping stone + a strip of the roof's eave tiles on top
        base_ = {'red': (R['brick'][0] * 1.1, R['brick'][2] * 0.95), 'brown': (R['wood'][1], R['wood'][3]), 'slate': (R['stone'][1], R['stone'][3])}[b['roof']]
        g_ = np.random.default_rng(len(b['id']))
        for x in range(0, w, 7):
            c = lerp(base_[0], base_[1], g_.uniform(0.3, 0.8))
            rgb[0:7, x:x + 7] = c; rgb[0:7, x] *= 0.6; rgb[1, x + 1:x + 6] *= 1.15
        rgb[7:9, :] = R['wood'][0]; rgb[9:11, :] = R['wood'][2]
        shade_rect(rgb, 0, 11, w, 14, 0.72)
    else:                                          # eave shadow at the top (the roof overhangs)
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
            glow = (i % 2 == 1)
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
    else:                                             # interior face of the back wall: plaster, posts, wainscot, a shelf, a window
        g_ = np.random.default_rng(n + len(b['id']))
        pl = lerp(R['bone'][0] * 0.8, R['bone'][1] * 0.78, vnoise(h, w, 9, n + 3, 2)[..., None] * 0.8 + 0.1)
        rgb[0:h - 12] = pl[0:h - 12]
        for x in range(0, w, A * 2):                                   # timber posts + a top beam
            rgb[0:h - 12, x:x + 4] = R['wood'][1]; rgb[0:h - 12, x] = R['wood'][0]; rgb[0:h - 12, x + 3] = R['wood'][2]
        rgb[6:10, :] = R['wood'][1]; rgb[6, :] = R['wood'][2]; rgb[9, :] = R['wood'][0]
        rgb[h - 26:h - 12, :] = lerp(R['wood'][1], R['wood'][2], 0.55)      # wainscot panels
        rgb[h - 26, :] = R['wood'][3]; rgb[h - 25, :] = R['wood'][2]
        for x in range(8, w, 12): rgb[h - 23:h - 14, x] = R['wood'][0]
        for i in range(1, n, 3):                                         # inside face of a small window, dusk light
            cx = i * A + A // 2
            rgb[14:31, cx - 8:cx + 8] = R['wood'][0]
            rgb[15:30, cx - 7:cx + 7] = lerp(R['navy'][1], R['frost'][2], 0.35)
            rgb[15:30, cx - 1:cx + 1] = R['wood'][1]; rgb[22, cx - 7:cx + 7] = R['wood'][1]
            rgb[31:33, cx - 10:cx + 10] = R['wood'][2]
        for i in range(2, n, 3):                                         # plank shelf with jars / a hanging pan
            cx = i * A + A // 2
            rgb[26:28, cx - 12:cx + 12] = R['wood'][3]; rgb[28, cx - 12:cx + 12] = R['wood'][0]
            for k, col in enumerate((R['teal'][2], R['mustard'][2], R['brick'][2])):
                jx = cx - 9 + k * 7; rgb[19:26, jx:jx + 5] = col; rgb[19, jx:jx + 5] = R['bone'][2]; rgb[25, jx:jx + 5] *= 0.7
        shade_rect(rgb, 0, 0, w, h, 0.9)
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
def roof(b, rows=None):
    """roof seen from the south, art res: n tiles wide, rows tiles tall (north: y1 - y0 rows, screen rows y0-1 .. y1-2)"""
    n = b['x1'] - b['x0'] + 1; rows = rows or (b['y1'] - b['y0']); w, h = n * A, rows * A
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
LC = dict(cyan=65, green=68, amber=199, ember=192, warm=205, pale=137)   # 6x6x6 light colour index: soft cyan (51,204,255), soft emerald (51,255,102), amber, ember
def tilec(x, y, dx=0, dy=0): return x * T + T // 2 + dx, (y + 1) * T - 6 + dy       # foot point in a tile

# ---- facades, walls, roofs as items
world = dict(doors=[], X0=X0, Y0=Y0, W=W, H=H, buildings=[])
SOLID_W = dict(onBottom=1, notWalkable=1, notMoveable=1, blockProjectile=1)
def make_door(b, x, y, dimg, n_tall=1):
    out = []
    for op in (False, True):
        leaf = quant_rgba_art(door_leaf(op)); c = dimg.copy(); c.alpha_composite(Image.fromarray(leaf, 'RGBA'), (0, c.height - T)); out.append(c)
    closed = new_item('%s door (closed)' % b['id'], [out[0]], 1, n_tall, A_(onBottom=1, notWalkable=1, notMoveable=1, blockProjectile=1))
    opened = new_item('%s door (open)' % b['id'], [out[1]], 1, n_tall, A_(onBottom=1, notMoveable=1, blockProjectile=1))
    put(x, y, 7, closed)
    world['doors'].append(dict(x=x, y=y, closed=closed, open=opened, building=b['id'], enter=b['enter']))
def side_walls(b, rows):
    for side, x in (('L', b['x0']), ('R', b['x1'])):
        sw = np.zeros((2 * A, A, 4), np.float32)
        xa, xb = (0, 9) if side == 'L' else (A - 9, A)
        c0, c1 = wall_colors(b['wall'])
        sw[:, xa:xb, :3] = lerp(c0, c1, 0.4) * 0.8; sw[:, xa:xb, 3] = 255
        sw[:, xa + 1:xa + 3, :3] = R['wood'][1]; sw[:, xb - 2:xb, :3] = R['wood'][0]
        sw[0:3, xa:xb, :3] *= 1.25
        sq = Image.fromarray(quant_rgba_art(sw), 'RGBA')
        sid = new_item('%s side wall' % b['id'], [sq], 1, 2, A_(**SOLID_W))
        for y in rows: put(x, y, 7, sid)
def roof_items(b, z6_rows, grp):
    n = b['x1'] - b['x0'] + 1
    rq = quant_art(roof(b, len(z6_rows)))
    for j, ry in enumerate(z6_rows):
        for i in range(n):
            im = Image.fromarray(np.dstack([rq[j * T:(j + 1) * T, i * T:(i + 1) * T], np.full((T, T), 255, np.uint8)]), 'RGBA')
            put(b['x0'] + i + 1, ry, 6, new_item('%s roof' % b['id'], [im], 1, 1, A_(ground=100, minimapColor=grp)), ground=True)
    Image.fromarray(rq).save(os.path.join(OUT, 'props', 'roof_%s.png' % b['id']))
for b in BUILD:
    n = b['x1'] - b['x0'] + 1
    fimg, door_col, win_cols = facade(b)
    grp = b['group']
    if b['side'] == 'N':
        fq = quant_rgba_art(fimg)                                      # 2*T tall, n*T wide (screen)
        for i in range(n):
            x = b['x0'] + i
            upper = Image.fromarray(fq[0:T, i * T:(i + 1) * T].copy(), 'RGBA')
            lower = Image.fromarray(fq[T:2 * T, i * T:(i + 1) * T].copy(), 'RGBA')
            # upper half lives on the roof floor (z6, one tile down-right) so it hides with the roof = cutaway
            put(x + 1, b['y1'], 6, new_item('%s facade top' % b['id'], [upper], 1, 1, A_(ground=100, minimapColor=grp)), ground=True)
            if i == door_col:
                make_door(b, x, b['y1'], Image.fromarray(np.dstack([fq[T:2 * T, i * T:(i + 1) * T, :3], np.full((T, T), 255, np.uint8)]), 'RGBA'))
            else:
                lt = {'light': (2, LC['amber'])} if (i in win_cols and i % 2 == 1) else {}
                if b['id'] == 'smithy' and i in (3, 4): lt = {'light': (3, LC['ember'])}
                put(x, b['y1'], 7, new_item('%s facade' % b['id'], [lower], 1, 1, A_(**SOLID_W, **lt)))
        bimg, _, _ = facade(b, interior=True); bq = quant_rgba_art(bimg)          # back wall (inside face), 1x2 on row y0
        for i in range(n):
            im = Image.fromarray(bq[:, i * T:(i + 1) * T].copy(), 'RGBA')
            put(b['x0'] + i, b['y0'], 7, new_item('%s back wall' % b['id'], [im], 1, 2, A_(**SOLID_W)))
        side_walls(b, range(b['y0'] + 1, b['y1']))
        roof_items(b, list(range(b['y0'], b['y1'])), grp)
    else:
        # street front on row y0 as whole 1x2 items (always visible). The door column's upper half is left open so a player
        # standing on the step (row y0-1) in front of the door is never covered; the neighbours carry the door posts.
        fa = fimg.copy()
        if door_col is not None:
            cx = door_col * A
            fa[0:A, cx:cx + A, 3] = 0
            fa[A - 18:A, cx - 3:cx, :3] = R['wood'][0]; fa[A - 18:A, cx + A:cx + A + 3, :3] = R['wood'][0]
            fa[A - 18, cx - 3:cx + A + 3, 3] = 0
        fq = quant_rgba_art(fa)
        for i in range(n):
            x = b['x0'] + i
            im = Image.fromarray(fq[:, i * T:(i + 1) * T].copy(), 'RGBA')
            if i == door_col:
                make_door(b, x, b['y0'], im, n_tall=2)
            else:
                lt = {'light': (2, LC['amber'])} if (i in win_cols and i % 2 == 1) else {}
                put(x, b['y0'], 7, new_item('%s front' % b['id'], [im], 1, 2, A_(**SOLID_W, **lt)))
        # back (south) wall: lower half z7 on row y1, upper half on z6 so it hides with the roof (cutaway), like a north front
        bimg, _, _ = facade(dict(b, side='N', door=None, id=b['id'] + '_back'), interior=False); bq = quant_rgba_art(bimg)
        for i in range(n):
            x = b['x0'] + i
            put(x + 1, b['y1'], 6, new_item('%s back top' % b['id'], [Image.fromarray(bq[0:T, i * T:(i + 1) * T].copy(), 'RGBA')], 1, 1,
                                            A_(ground=100, minimapColor=grp)), ground=True)
            put(x, b['y1'], 7, new_item('%s back wall' % b['id'], [Image.fromarray(bq[T:2 * T, i * T:(i + 1) * T].copy(), 'RGBA')], 1, 1, A_(**SOLID_W)))
        side_walls(b, range(b['y0'] + 1, b['y1']))
        roof_items(b, list(range(b['y0'] + 2, b['y1'])), grp)
    world['buildings'].append(dict(id=b['id'], x0=b['x0'], x1=b['x1'], y0=b['y0'], y1=b['y1'], group=grp, enter=b['enter'], side=b['side']))
    Image.fromarray(quant_rgba_art(fimg), 'RGBA').save(os.path.join(OUT, 'props', 'facade_%s.png' % b['id']))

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
# tavern (north, cols 19-24): bar counter with kegs behind it, hearth, two tables
place('bar counter', P['counter'], 24 * T + T - P['counter'].width // 2, 5 * T + T - 8, block=[(22, 5), (23, 5), (24, 5)], light=(2, LC['amber']))
place('keg', P['barrel'], *tilec(22, 4, 0, -4)); place('keg', P['barrel'], *tilec(24, 4, 0, -4))
place('tavern hearth', P['hearth'], *tilec(19, 3, 0, 8), light=(3, LC['ember']), anim=True, shadow=False, block=[(19, 4)])
place('tavern table', P['table_round'], *tilec(20, 6)); place('chair', P['chair'], *tilec(19, 6)); place('chair', P['chair'], *tilec(21, 6))
place('tavern table', P['table_round'], *tilec(23, 7)); place('chair', P['chair'], *tilec(24, 7))
place('sack', P['sack'], *tilec(19, 7))
# smithy (north, cols 37-41): forge, anvil, quench barrel, stock
place('forge', P['hearth'], *tilec(40, 3, 0, 8), light=(4, LC['ember']), anim=True, shadow=False, block=[(40, 4), (41, 4)])
place('anvil', P['anvil'], *tilec(39, 6)); place('quench barrel', P['rain_barrel'], *tilec(41, 6))
place('firewood', P['firewood'], *tilec(37, 4)); place('crates', P['crates'], *tilec(41, 7)); place('chest', P['chest'], *tilec(37, 7))
# inn (south, cols 22-27, rows 17-20): tables, hearth, kegs, cupboard with a candle
place('inn hearth', P['hearth'], *tilec(26, 18, 0, 0), light=(3, LC['ember']), anim=True, shadow=False, block=[(25, 18)])
place('inn table', P['table_round'], *tilec(23, 19)); place('chair', P['chair'], *tilec(22, 19)); place('chair', P['chair'], *tilec(24, 19))
place('inn table', P['table_round'], *tilec(26, 20)); place('chair', P['chair'], *tilec(27, 20))
place('keg', P['barrel'], *tilec(22, 18)); place('cupboard', P['cupboard'], *tilec(22, 20), light=(2, LC['amber']))
# ---- street furniture: warm street lamps; the light sits at the lamp HEAD (a light-only item on the tile behind the head)
#      plus a small pool at the foot, so the pool is tight and anchored to the lantern, not a fog over the street
LIGHT_ONLY = {}
def head_light(x, y, inten, col):
    k = (inten, col)
    if k not in LIGHT_ONLY:
        # one opaque pixel where the lantern glass is (the lamp sprite on the tile below covers it): the engine centres a
        # light on its sprite's opaque box, so this puts the light exactly in the lantern head
        dot = Image.new('RGBA', (64, 64)); dot.putpixel((32, 24), (255, 200, 110, 255))
        LIGHT_ONLY[k] = new_item('lamp light', [dot], 1, 1, A_(notMoveable=1, light=(inten, col)))
    put(x, y, 7, LIGHT_ONLY[k]); lights_dbg.append(('head', x, y, (inten, col)))
ROOM_LIGHT = {}
def room_light(x, y, inten=4, col=None):
    """ceiling lantern light of a room: a near-invisible 1 px sprite (alpha 3) centred in the tile carries the light"""
    col = col or LC['warm']
    if (inten, col) not in ROOM_LIGHT:
        dot = Image.new('RGBA', (64, 64)); dot.putpixel((32, 32), (255, 220, 160, 3))
        ROOM_LIGHT[(inten, col)] = new_item('room light', [dot], 1, 1, A_(notMoveable=1, light=(inten, col)))
    put(x, y, 7, ROOM_LIGHT[(inten, col)]); lights_dbg.append(('room', x, y, (inten, col)))
for (x, y) in [(12, 5), (21, 5), (32, 5), (39, 5), (24, 18)]: room_light(x, y)
def street_lamp(x, y, im='lamp_amber', col='warm'):
    place('street lamp', P[im], *tilec(x, y, 0, 0), light=(2, LC[col]), anim=True)
    head_light(x, y - 1, 3, LC[col])
for x in (8, 17, 26, 35, 43): street_lamp(x, 9)
for x in (2, 8, 20, 29, 38): street_lamp(x, 14)
# wall lanterns / one cool arcane torch at the shop door (the only cold light on the street)
place('wall lantern', P['wall_lantern'], *tilec(20, 9, 8, -44), solid=False, light=(2, LC['amber']), anim=True, shadow=False)
place('wall lantern', P['wall_lantern'], *tilec(22, 9, -8, -44), solid=False, light=(2, LC['amber']), anim=True, shadow=False)
place('wall lantern', P['wall_lantern'], *tilec(37, 9, 8, -44), solid=False, light=(2, LC['amber']), anim=True, shadow=False)
place('wall torch blue', P['torch_blue'], *tilec(11, 9, 0, -40), solid=False, light=(2, LC['pale']), anim=True, shadow=False)
place('wall lantern', P['wall_lantern'], *tilec(31, 9, -6, -44), solid=False, light=(2, LC['amber']), anim=True, shadow=False)
# signs, sidewalk clutter
place('potion sign', P['sign_potion'], *tilec(15, 9, 10)); place('tavern sign', P['sign_mug'], *tilec(19, 9, -6))
place('inn sign', P['sign_mug'], *tilec(26, 14, 6))
place('rain barrel', P['rain_barrel'], *tilec(25, 9, 10)); place('barrel', P['barrel'], *tilec(17, 8))
place('crate', P['crate'], *tilec(8, 8)); place('crates', P['crates'], *tilec(35, 8)); place('barrel', P['barrel'], *tilec(43, 8))
place('anvil', P['anvil'], *tilec(39, 9, 4)); place('firewood', P['firewood'], *tilec(41, 9, 4))
place('flower box', P['pots'], *tilec(2, 9, 6)); place('bench', P['bench'], *tilec(28, 14, -8), block=[(27, 14)])
place('notice board', P['notice'], *tilec(14, 14, 6), block=[(13, 14)])
place('cart', P['cart'], *tilec(36, 14, 0), block=[(35, 14)])
# yard: autumn tree, well, bushes, fence
place('well', P['well'], *tilec(27, 6, 16, 4), block=[(27, 6), (28, 6), (27, 5), (28, 5)])
place('ash tree', P['tree_ash'], *tilec(27, 4, 8, -4), block=[(26, 4), (27, 4), (28, 4)])
for y in range(3, 9): put(26, y, 7, BLOCK)
place('hedge', P['bush'], *tilec(26, 8)); place('bush', P['bush_flower'], *tilec(26, 7, 4)); place('flowers', P['flowers'], *tilec(28, 8, 4), solid=False)
place('tallgrass', P['tallgrass'], *tilec(27, 3, -8), solid=False)
# terrace between the chandlery and the inn: orange tables and chairs, planters
for (tx, ty) in ((18, 16), (20, 16)):
    place('cafe table', P['cafe_table'], *tilec(tx, ty)); place('cafe chair', P['cafe_chair'], *tilec(tx - 1, ty, 6))
place('planter', P['planter'], *tilec(19, 18, -32), block=[(18, 18)])
place('bush', P['bush_red'], *tilec(16, 15)); place('bush', P['bush'], *tilec(16, 16)); place('bush', P['bush_flower'], *tilec(16, 17))
for x in range(17, 21): put(x, 19, 7, BLOCK)
# row 15 sits visually behind the south fronts: blocked, except the door steps and the terrace
door_steps = {(b['door'], 15) for b in SB}
for x in range(W):
    if not (17 <= x <= 20) and (x, 15) not in door_steps: put(x, 15, 7, BLOCK)
# gaps between the south buildings: a fir / bushes
for (x, y, k) in [(8, 18, 'fir'), (29, 19, 'bush_flower'), (36, 18, 'fir'), (29, 17, 'bush')]:
    place(k, P[k], *tilec(x, y, 0, 0))
# alleys: blocked with stock so the next roof never hides by accident
for x in (8, 17, 35, 43):
    for y in range(3, 8): put(x, y, 7, BLOCK)
place('barrel', P['barrel'], *tilec(8, 6)); place('crates', P['crates'], *tilec(17, 6)); place('firewood', P['firewood'], *tilec(43, 6))
# map edges and backyards: firs and bushes, all blocked
for y in range(0, H):
    for x in (0, 1, 44, 45): put(x, y, 7, BLOCK)
for (x, y) in [(45, 8), (0, 8)]:
    place('fir', P['fir'], *tilec(x, y, 0, 0), block=[(x, y)])
for y in range(0, 3):
    for x in range(W): put(x, y, 7, BLOCK)
for (x, y, k) in [(4, 1, 'tree_ash'), (13, 2, 'fir'), (22, 1, 'tree_ash'), (31, 2, 'fir'), (39, 1, 'tree_ash')]:
    place(k, P[k], *tilec(x, y, 0, 0))
for y in range(16, H):
    for x in range(W):
        if not in_b(x, y) and not (17 <= x <= 20 and y <= 18): put(x, y, 7, BLOCK)

# south door steps: the tile in front of the door shows the dark recess of the doorway (the player stands inside the frame)
for b in SB:
    x0, y0 = b['door'] * A, 15 * A
    ground[y0 + 6:y0 + A, x0 + 1:x0 + A - 1] = R['wood'][0]                         # frame
    ground[y0 + 9:y0 + A, x0 + 4:x0 + A - 4] = lerp(np.array(OUTLINE, np.float32), R['wood'][0], 0.5)   # dark doorway
    ground[y0 + 6:y0 + 9, x0 + 1:x0 + A - 1] = R['wood'][2]; ground[y0 + 6, x0 + 1:x0 + A - 1] = R['wood'][3]   # lintel
    ground[y0 + A - 6:y0 + A, x0 + 4:x0 + A - 4] = lerp(R['wood'][1], R['wood'][0], 0.5)  # floor glimpse
# ---- ground items (every tile unique cut of the painted ground) after all shadows were painted
gq = quant_art(ground)
Image.fromarray(gq).save(os.path.join(OUT, 'ground.png'))
for y in range(H):
    for x in range(W):
        im = Image.fromarray(np.dstack([gq[y * T:(y + 1) * T, x * T:(x + 1) * T], np.full((T, T), 255, np.uint8)]), 'RGBA')
        put(x, y, 7, new_item('ground %s' % TT[y][x], [im], 1, 1, A_(ground=150, minimapColor=0)), ground=True)

# ---- margins: the town continues past the playable block (street runs on, gardens and firs), all blocked
marg = BIG['grass'].copy()
cob = BIG['cobble']; fl = BIG['flag']
for y in range(H + 2 * MY):
    ly = y - MY
    for x in range(W + 2 * MX):
        sl = (slice(y * A, (y + 1) * A), slice(x * A, (x + 1) * A))
        if 10 <= ly <= 13: marg[sl] = cob[sl]
        elif ly in (9, 14, 15): marg[sl] = fl[sl]
for yy, down in ((10 + MY) * A, True), ((14 + MY) * A - 5, False):
    g_ = np.random.default_rng(yy); x = 0
    while x < MW:
        L = int(g_.integers(10, 18)); c = lerp(R['stone'][3], R['stone'][4], g_.uniform(0.3, 0.9))
        marg[yy:yy + 5, x:x + L] = c; marg[yy:yy + 2, x:x + L] *= 1.16; marg[yy + 4, x:x + L] *= 0.78
        marg[yy:yy + 5, min(MW - 1, x + L - 1)] = R['stone'][1]; x += L
    if down: marg[yy + 5:yy + 7] = R['stone'][1] * 0.95
    else: marg[yy - 3:yy - 1] = R['stone'][1] * 0.95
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
    place('street lamp', P['lamp_amber'], *tilec(x, y), light=(2, LC['warm']), anim=True, shadow=False); head_light(x, y - 1, 3, LC['warm'])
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
F.write_otb(os.path.join(D, 'items.otb'), len(items), groups, attrs=[t.attrs for t in items])
F.write_items_xml(os.path.join(D, 'items.xml'), names)
absd = {}
for (x, y, z), st in tiles.items(): absd[(X0 + x, Y0 + y, z)] = st
F.write_otbm(os.path.join(D, 'street.otbm'), X0 + W + 8, Y0 + H + 8, absd)
world.update(npcs=[dict(x=12, y=4, outfit=5, name='Odo the Chandler'), dict(x=23, y=4, outfit=5, name='Mara the Barkeep')], spawn=dict(x=6, y=11), outfits=dict(body=1, hammer=2, sword=3, staff=4),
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
    f.write('-- generated by tools/ao/tiles5/ao_v5_world.py - do not edit\nAO_WORLD = ' + lua(world) + '\n')
