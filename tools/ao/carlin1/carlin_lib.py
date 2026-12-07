"""Shared painter helpers for Carlin builds, copied from tools/ao/tiles5/ao_v5_world.py (v5) so the v5 street stays frozen.
Adds the Carlin palette extension: a documented NEW 'violet' ramp (obsidian sheen, Death-cult cloth)."""
import sys, os, math
import numpy as np, cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tiles3')); sys.path.insert(0, os.path.join(HERE, '..', 'palette'))
import ao_clean3 as C
from ao_palette import RAMPS, OUTLINE
VIOLET = [(22, 14, 32), (40, 26, 58), (64, 42, 90), (98, 68, 130), (142, 108, 172), (196, 170, 222)]
_extra = list(VIOLET) + [tuple((a + b) // 2 for a, b in zip(p, q)) for p, q in zip(VIOLET, VIOLET[1:])]
C.PAL = np.array(sorted(set([tuple(c) for c in C.PAL.tolist()] + _extra)), dtype=np.uint8)
C.PAL_LAB = C._lab(C.PAL)
from ao_clean3 import process, key_bg, components, load, outline_img
quantize = C.quantize
T = 64; A = 32
R = {k: [np.array(c, np.float32) for c in v] for k, v in RAMPS.items()}
R['moss'] = [np.array(c, np.float32) for c in [(26, 36, 22), (46, 62, 32), (74, 96, 46)]]
R['violet'] = [np.array(c, np.float32) for c in VIOLET]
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

# ---- v5 facade / window / roof (needs carlin_lib.P = {"chimney": ...} for roof chimneys)
P = {}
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
    while y < h - ch - 1:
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
