"""AO plaza tile + prop library (flat pixel art, locked palette, 32px logical tiles, 1px outline, hard alpha).
Usage: python3 ao_tiles.py OUTDIR   -> floor/wall tiles, props, buildings, base map, light pools, map json."""
import sys, os, json, math, random
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'palette')); sys.path.insert(0, os.path.join(HERE, '..', 'sprites'))
from ao_palette import RAMPS as R, OUTLINE, LIGHTS, POOL_ALPHA, POOL_RADII
from ao_strider_clean import Cv, outline, col
T = 32
def C(r, i): return col(r, i)

# ---------------------------------------------------------------- floor tiles (flat, no noise)
def flag_tile(variant):
    c = Cv(T)
    c.flat(0, 0, T - 1, T - 1, C('stone', 1))                       # mortar
    layouts = {
        0: [(0, 0, 15, 15), (16, 0, 31, 9), (16, 10, 31, 31), (0, 16, 15, 31)],
        1: [(0, 0, 9, 31), (10, 0, 31, 15), (10, 16, 20, 31), (21, 16, 31, 31)],
        2: [(0, 0, 31, 9), (0, 10, 15, 31), (16, 10, 31, 20), (16, 21, 31, 31)],
        3: [(0, 0, 20, 15), (21, 0, 31, 15), (0, 16, 10, 31), (11, 16, 31, 31)],
    }[variant % 4]
    for i, (x0, y0, x1, y1) in enumerate(layouts):
        x0 += 1; y0 += 1
        c.flat(x0, y0, x1, y1, C('stone', 2 + (1 if (i + variant) % 3 == 0 else 0)))
        c.flat(x0, y0, x1, y0, C('stone', 4 if (i + variant) % 3 == 0 else 3))   # lit top edge
        c.flat(x0, y0, x0, y1, C('stone', 3 if (i + variant) % 3 == 0 else 2))
        c.flat(x1, y0 + 1, x1, y1, C('stone', 1)); c.flat(x0, y1, x1, y1, C('stone', 1))
    if variant == 3:   # one crack
        for k in range(7): c.px(8 + k, 20 - k // 2, C('stone', 0))
    return c.im

def cobble_tile(variant, ramp='stone', lift=0):
    c = Cv(T); c.flat(0, 0, T - 1, T - 1, C(ramp, 1 + lift))
    for row in range(4):
        off = 8 if (row + variant) % 2 else 0
        for k in range(-1, 3):
            x0 = k * 16 + off; y0 = row * 8
            m = (3 if (row * 3 + k + variant) % 3 == 0 else 2) + lift
            c.flat(x0 + 1, y0 + 1, x0 + 14, y0 + 6, C(ramp, m))
            c.flat(x0 + 1, y0 + 1, x0 + 14, y0 + 1, C(ramp, m + 1))
            c.flat(x0 + 14, y0 + 2, x0 + 14, y0 + 6, C(ramp, m - 1))
    return c.im

def ring_tile():
    return cobble_tile(1, 'stone', 1)

def void_tile():
    c = Cv(T); c.flat(0, 0, T - 1, T - 1, C('stone', 0)); return c.im

def wall_h(kind='mid'):
    """low plaza wall, front-facing run: cap 10px + brick face 22px (anchor: bottom)"""
    c = Cv(T)
    c.flat(0, 0, T - 1, 9, C('stone', 4)); c.flat(0, 0, T - 1, 0, C('stone', 5)); c.flat(0, 9, T - 1, 9, C('stone', 3))
    c.flat(0, 10, T - 1, T - 1, C('stone', 2))
    for row, y0 in enumerate((10, 21)):
        c.flat(0, y0 + 10, T - 1, y0 + 10, C('stone', 1)) if y0 + 10 < T else None
        off = 0 if row % 2 == 0 else 8
        for x in range(off, T, 16): c.flat(x, y0, x, y0 + 9, C('stone', 1))
    c.flat(0, 10, T - 1, 10, C('stone', 3))
    c.flat(0, T - 3, T - 1, T - 1, C('stone', 1))
    if kind == 'capL': c.flat(0, 0, 1, T - 1, C('stone', 1))
    if kind == 'capR': c.flat(T - 2, 0, T - 1, T - 1, C('stone', 1))
    return c.im

def wall_v():
    c = Cv(T)
    c.flat(10, 0, 21, T - 1, C('stone', 4)); c.flat(10, 0, 10, T - 1, C('stone', 5))
    c.flat(21, 0, 21, T - 1, C('stone', 3)); c.flat(14, 0, 14, T - 1, C('stone', 3))
    c.flat(22, 0, 25, T - 1, C('stone', 0))        # drop shadow side
    return c.im

def pillar():
    c = Cv(T, 48)
    c.rect(8, 6, 23, 40, 'stone', 3); c.flat(6, 2, 25, 7, C('stone', 4)); c.flat(6, 2, 25, 2, C('stone', 5))
    c.flat(8, 40, 23, 47, C('stone', 2)); c.flat(10, 14, 21, 14, C('stone', 2)); c.flat(10, 26, 21, 26, C('stone', 2))
    return outline(c.im)

# ---------------------------------------------------------------- flames
def flame(c, cx, by, ramp, f, h=12):
    """stepped flame, 3 anim frames; widths tip->base; by = base row"""
    shapes = [[2, 2, 4, 6, 8, 8, 6], [2, 4, 4, 6, 8, 8, 6], [2, 2, 4, 6, 6, 8, 6]]
    widths = shapes[f % 3]; n = len(widths)
    def rc(i): return tuple(R[ramp][min(i, len(R[ramp]) - 1)]) + (255,)
    for i, w in enumerate(widths):
        yy = by - (n - 1) + i
        x0 = cx - w // 2; x1 = cx + w // 2 - 1
        c.flat(x0, yy, x1, yy, rc(1))
        if w >= 4: c.flat(x0 + 1, yy, x1 - 1, yy, rc(2))
        if w >= 6: c.flat(x0 + 2, yy, x1 - 2, yy, rc(3))
        if w >= 8 and i >= n - 3: c.flat(cx - 1, yy, cx, yy, rc(4))
    c.px(cx - 1 + (f % 2) * 2, by - n, rc(2))

def frames_strip(fn, n=3):
    ims = [fn(i) for i in range(n)]
    w, h = ims[0].size
    s = Image.new('RGBA', (w * n, h), (0, 0, 0, 0))
    for i, im in enumerate(ims): s.paste(im, (i * w, 0))
    return s

# ---------------------------------------------------------------- props (anchor = bottom-center)
def barrel(v=0):
    c = Cv(22, 28)
    c.rect(2, 8, 19, 26, 'wood', 2)
    c.flat(1, 12, 20, 22, C('wood', 2)); c.flat(1, 12, 1, 22, C('wood', 3)); c.flat(20, 12, 20, 22, C('wood', 1))
    for y in (10, 22):
        c.flat(1, y, 20, y + 1, C('stone', 3)); c.flat(1, y, 20, y, C('stone', 4))
    for x in (6, 11, 15): c.flat(x, 12, x, 21, C('wood', 1))
    c.d.ellipse([2, 3, 19, 12], fill=C('wood', 3)); c.d.ellipse([4, 5, 17, 10], fill=C('wood', 2))
    if v == 1: c.d.ellipse([5, 6, 16, 9], fill=C('frost', 1))      # water barrel
    c.flat(19, 25, 19, 26, C('wood', 0))
    return outline(c.im)

def bucket():
    c = Cv(14, 16)
    c.rect(2, 5, 11, 13, 'wood', 2)
    c.flat(2, 7, 11, 7, C('stone', 3)); c.flat(2, 11, 11, 11, C('stone', 3))
    c.d.ellipse([2, 3, 11, 7], fill=C('wood', 3)); c.d.ellipse([3, 4, 10, 6], fill=C('frost', 1))
    c.d.arc([1, 0, 12, 9], 180, 360, fill=C('stone', 4))
    return outline(c.im)

def crate(v=0):
    c = Cv(24, 28)
    c.flat(1, 2, 22, 9, C('wood', 3)); c.flat(1, 2, 22, 2, C('wood', 4)); c.flat(3, 4, 20, 7, C('wood', 2))
    c.flat(1, 10, 22, 26, C('wood', 2))
    c.flat(1, 10, 22, 10, C('wood', 3)); c.flat(1, 10, 2, 26, C('wood', 3)); c.flat(21, 10, 22, 26, C('wood', 1))
    for i in range(14):
        c.px(4 + i, 12 + i, C('wood', 1)); c.px(19 - i, 12 + i, C('wood', 1))
    c.flat(1, 24, 22, 26, C('wood', 1))
    if v == 1: c.flat(1, 2, 22, 9, C('wood', 3)); c.flat(5, 4, 8, 7, C('rune', 1))  # marked crate (rune stencil)
    return outline(c.im)

def hay(v=0):
    c = Cv(32, 24)
    if v == 0:   # bale
        c.rect(1, 6, 30, 21, 'hay', 1)
        c.flat(1, 6, 30, 9, C('hay', 2)); c.flat(1, 6, 30, 6, C('hay', 2))
        for x in (8, 22): c.flat(x, 6, x, 21, C('wood', 2))
        for y in (11, 15, 19):
            for x in range(3, 29, 5): c.px(x + (y % 3), y, C('hay', 0))
    else:        # loose pile
        pts = [(1, 22), (4, 12), (10, 6), (16, 3), (22, 6), (28, 12), (31, 22)]
        c.d.polygon(pts, fill=C('hay', 1))
        c.d.polygon([(4, 12), (10, 6), (16, 3), (22, 6), (20, 10), (10, 11)], fill=C('hay', 2))
        for k in range(8): c.d.line([(6 + k * 3, 21), (8 + k * 3, 15)], fill=C('hay', 0))
    return outline(c.im)

def wagon():
    c = Cv(88, 56)
    # tongue
    c.flat(0, 40, 14, 42, C('wood', 1)); c.flat(0, 40, 14, 40, C('wood', 2))
    # bed
    c.rect(12, 20, 80, 44, 'wood', 2)
    for y in (26, 32, 38): c.flat(12, y, 80, y, C('wood', 1))
    c.flat(12, 20, 80, 21, C('wood', 3)); c.flat(12, 44, 80, 46, C('wood', 0))
    # cloth cover (mustard) with bows
    c.d.polygon([(16, 20), (22, 6), (70, 6), (76, 20)], fill=C('mustard', 1))
    c.d.polygon([(22, 6), (70, 6), (68, 9), (24, 9)], fill=C('mustard', 2))
    for x in range(26, 70, 8): c.flat(x, 9, x + 3, 20, C('mustard', 0))
    c.flat(16, 19, 76, 21, C('mustard', 0))
    # wheels (near side)
    for wx in (28, 66):
        c.d.ellipse([wx - 13, 30, wx + 13, 56 - 1], fill=C('wood', 0))
        c.d.ellipse([wx - 11, 32, wx + 11, 54 - 1], fill=C('wood', 2))
        c.d.ellipse([wx - 8, 35, wx + 8, 51 - 1], fill=C('wood', 0))
        for a in range(0, 180, 45):
            r = 8; dx = int(round(r * math.cos(math.radians(a)))); dy = int(round(r * math.sin(math.radians(a))))
            c.d.line([(wx - dx, 43 - dy), (wx + dx, 43 + dy)], fill=C('wood', 3))
        c.d.ellipse([wx - 2, 41, wx + 2, 45], fill=C('stone', 3))
    return outline(c.im)

def stall():
    c = Cv(104, 76)
    # back posts
    c.rect(4, 14, 7, 74, 'wood', 1, hi=False); c.rect(96, 14, 99, 74, 'wood', 1, hi=False)
    # counter
    c.rect(6, 48, 97, 74, 'wood', 2)
    c.flat(6, 48, 97, 51, C('wood', 3)); c.flat(6, 48, 97, 48, C('wood', 4))
    for x in range(20, 97, 20): c.flat(x, 52, x, 73, C('wood', 1))
    # goods on counter: cloth rolls, bucket, crate
    c.rect(12, 40, 30, 48, 'teal', 1); c.rect(32, 42, 46, 48, 'brick', 1); c.rect(56, 38, 70, 48, 'mustard', 1)
    c.d.ellipse([78, 40, 92, 47], fill=C('hay', 1))
    # awning, striped
    for i, x in enumerate(range(0, 104, 8)):
        cc = 'mustard' if i % 2 == 0 else 'brick'
        c.flat(x, 4, min(x + 7, 103), 28, C(cc, 1))
        c.flat(x, 4, min(x + 7, 103), 5, C(cc, 2))
        c.flat(x, 26, min(x + 7, 103), 31, C(cc, 0 if False else 1))
        c.flat(x + 2, 32, min(x + 5, 103), 33, C(cc, 1))      # scallop
    c.flat(0, 28, 103, 28, C('stone', 0))
    return outline(c.im)

def banner():
    c = Cv(26, 76)
    c.rect(12, 6, 15, 74, 'wood', 1, hi=False)
    c.flat(2, 6, 24, 8, C('wood', 3)); c.flat(2, 6, 24, 6, C('wood', 4))
    c.flat(11, 2, 16, 5, C('gold', 3))
    c.flat(4, 9, 22, 40, C('brick', 1)); c.flat(4, 9, 4, 40, C('brick', 2)); c.flat(22, 9, 22, 40, C('brick', 0))
    for k in range(9): c.flat(4 + k, 41 + k, 22 - k, 41 + k, C('brick', 1))
    c.flat(11, 16, 15, 28, C('gold', 3)); c.flat(8, 20, 18, 22, C('gold', 3)); c.flat(12, 17, 14, 19, C('gold', 4))
    return outline(c.im)

def lantern_post(f):
    c = Cv(24, 72)
    c.flat(11, 28, 14, 70, C('stone', 3)); c.flat(11, 28, 11, 70, C('stone', 4)); c.flat(14, 28, 14, 70, C('stone', 2))
    c.flat(7, 66, 18, 70, C('stone', 2)); c.flat(7, 66, 18, 66, C('stone', 3))
    c.flat(5, 24, 20, 25, C('gold', 2))
    c.flat(6, 26, 19, 26, C('gold', 2))
    c.rect(6, 10, 19, 24, 'gold', 1, hi=False, sh=False)
    glow = [C('gold', 3), C('gold', 4), C('gold', 3)][f % 3]
    c.flat(8, 12, 17, 22, (248, 190, 84, 255)); c.flat(10, 14, 15, 20, (255, 226, 150, 255))
    c.flat(11 + (f % 2), 15, 13 + (f % 2), 19, (255, 244, 200, 255))
    c.flat(11, 12, 12, 22, (248, 190, 84, 255)) if False else None
    c.flat(6, 10, 6, 24, C('gold', 2)); c.flat(19, 10, 19, 24, C('gold', 1))
    c.flat(8, 7, 17, 9, C('gold', 2)); c.flat(10, 4, 15, 6, C('gold', 2)); c.px(12, 2, C('gold', 3)); c.px(13, 2, C('gold', 3))
    return outline(c.im)

def torch(ramp, f):
    c = Cv(24, 64)
    c.flat(11, 26, 12, 60, C('stone', 2)); c.flat(11, 26, 11, 60, C('stone', 3))
    c.flat(6, 60, 17, 63, C('stone', 2)); c.flat(6, 60, 17, 60, C('stone', 3))
    c.flat(8, 22, 15, 26, C('stone', 3)); c.flat(7, 20, 16, 21, C('stone', 4)); c.flat(8, 22, 15, 22, C('stone', 4))
    flame(c, 12, 20, ramp, f)
    return outline(c.im)

def anvil():
    c = Cv(28, 22)
    c.rect(4, 2, 25, 8, 'stone', 3); c.flat(0, 3, 4, 5, C('stone', 3)); c.flat(4, 2, 25, 2, C('stone', 5))
    c.rect(9, 9, 20, 14, 'stone', 2); c.rect(5, 15, 24, 20, 'stone', 2)
    c.flat(5, 15, 24, 15, C('stone', 3))
    return outline(c.im)

def well():
    c = Cv(64, 62)
    # back posts + beam + little roof
    c.rect(8, 6, 11, 40, 'wood', 1, hi=False); c.rect(52, 6, 55, 40, 'wood', 1, hi=False)
    c.flat(8, 6, 55, 9, C('wood', 2)); c.flat(8, 6, 55, 6, C('wood', 3))
    c.d.polygon([(2, 8), (12, 0), (52, 0), (62, 8)], fill=C('brick', 1))
    c.flat(2, 8, 62, 10, C('brick', 0)); c.flat(14, 1, 50, 1, C('brick', 2))
    c.flat(31, 10, 32, 28, C('leather', 2)); c.rect(27, 26, 36, 32, 'wood', 2)
    # curb
    c.d.ellipse([2, 30, 61, 60], fill=C('stone', 2))
    c.d.ellipse([2, 30, 61, 56], fill=C('stone', 4))
    c.d.ellipse([8, 34, 55, 51], fill=C('stone', 1))
    c.d.ellipse([10, 36, 53, 49], fill=C('frost', 0))
    c.d.ellipse([16, 39, 36, 44], fill=C('frost', 1))
    c.flat(1, 44, 62, 52, C('stone', 2)) if False else None
    # front lip shading band
    c.d.arc([2, 30, 61, 60], 20, 160, fill=C('stone', 1))
    return outline(c.im)

# ---------------------------------------------------------------- buildings
def shingles(c, x0, y0, x1, y1, ramp, step=8):
    for i, y in enumerate(range(y0, y1 + 1, step)):
        c.flat(x0, y, x1, min(y + step - 1, y1), C(ramp, 1))
        c.flat(x0, y, x1, y, C(ramp, 2))
        c.flat(x0, min(y + step - 1, y1), x1, min(y + step - 1, y1), C(ramp, 0))
        off = (i % 2) * 8
        for x in range(x0 + off, x1 + 1, 16): c.flat(x, y, x, min(y + step - 1, y1), C(ramp, 0))

def window_lit(c, x, y, w=14, h=16):
    c.flat(x - 1, y - 1, x + w, y + h, C('wood', 1))
    c.flat(x, y, x + w - 1, y + h - 1, (248, 190, 84, 255))
    c.flat(x + 2, y + 2, x + w - 3, y + h - 3, (255, 226, 150, 255))
    c.flat(x + w // 2 - 1, y, x + w // 2, y + h - 1, C('wood', 1)); c.flat(x, y + h // 2 - 1, x + w - 1, y + h // 2, C('wood', 1))

def door(c, x, y, w=48, h=52):
    c.flat(x - 3, y - 4, x + w + 2, y + h, C('wood', 0))            # frame
    c.flat(x - 3, y - 4, x + w + 2, y - 2, C('stone', 4))           # lintel
    c.flat(x, y, x + w - 1, y + h - 1, C('wood', 1))
    for k in range(w // 6): c.flat(x + k * 6, y, x + k * 6, y + h - 1, C('wood', 0))
    for yy in (y + 8, y + h - 12): c.flat(x, yy, x + w - 1, yy + 1, C('stone', 2))
    c.flat(x + w // 2 - 1, y, x + w // 2, y + h - 1, C('wood', 0))
    c.flat(x + w // 2 - 4, y + h // 2, x + w // 2 - 3, y + h // 2 + 2, C('gold', 3)); c.flat(x + w // 2 + 3, y + h // 2, x + w // 2 + 4, y + h // 2 + 2, C('gold', 3))
    c.flat(x - 4, y + h + 1, x + w + 3, y + h + 3, C('stone', 3))    # threshold step

def tavern(tw=12):
    W, H = tw * T, 5 * T
    c = Cv(W, H)
    # roof (brick shingles), eaves shadow
    shingles(c, 0, 0, W - 1, 78, 'brick', 8)
    c.flat(0, 78, W - 1, 80, C('brick', 0))
    for x in range(0, W, 16): c.flat(x, 80, x + 7, 83, C('wood', 0))   # eave brackets
    c.flat(0, 84, W - 1, 87, C('stone', 0))                             # eave shadow on wall
    # wall: timber over stone base
    c.flat(0, 88, W - 1, 150, C('bone', 0))
    c.flat(0, 88, W - 1, 90, C('stone', 2))
    for x in range(0, W, 48): c.flat(x, 88, x + 3, 150, C('wood', 1))
    c.flat(0, 118, W - 1, 120, C('wood', 1))
    c.flat(0, 128, W - 1, 159, C('stone', 2))
    for i, y in enumerate((128, 140, 150)):
        c.flat(0, y, W - 1, y, C('stone', 1))
        for x in range((i % 2) * 12, W, 24): c.flat(x, y, x, y + 11, C('stone', 1))
    c.flat(0, 128, W - 1, 128, C('stone', 3))
    # recompute timber lower (door height fits): door at center
    dx = W // 2 - 24
    c.flat(dx - 5, 104, dx + 52, 159, C('stone', 2))
    door(c, dx, 104, 48, 52)
    for wx in (28, W - 28 - 14, 108, W - 108 - 14):
        if abs(wx - (W // 2 - 7)) > 40: window_lit(c, wx, 96, 14, 18)
    # sign
    c.flat(dx + 52, 98, dx + 54, 112, C('wood', 1)); c.flat(dx + 54, 98, dx + 74, 108, C('wood', 2)); c.flat(dx + 54, 98, dx + 74, 98, C('wood', 3))
    c.flat(dx + 60, 102, dx + 68, 104, C('gold', 3))
    # chimney
    c.rect(W - 56, -0, W - 36, 30, 'stone', 2) if False else None
    return outline(c.im)

def forge(tw=10):
    W, H = tw * T, 5 * T
    c = Cv(W, H)
    shingles(c, 0, 20, W - 1, 78, 'stone', 8)
    c.flat(0, 78, W - 1, 80, C('stone', 0))
    # chimney
    cx0 = W - 70
    c.rect(cx0, 0, cx0 + 24, 52, 'stone', 2); c.flat(cx0 - 3, 0, cx0 + 27, 4, C('stone', 4)); c.flat(cx0 + 4, 4, cx0 + 20, 6, C('stone', 0))
    for y in range(8, 52, 8): c.flat(cx0, y, cx0 + 24, y, C('stone', 1))
    c.flat(0, 84, W - 1, 87, C('stone', 0))
    c.flat(0, 88, W - 1, 159, C('stone', 2))
    for i, y in enumerate(range(88, 160, 12)):
        c.flat(0, y, W - 1, y, C('stone', 1))
        for x in range((i % 2) * 12, W, 24): c.flat(x, y, x, y + 11, C('stone', 1))
    c.flat(0, 88, W - 1, 89, C('stone', 3))
    # forge mouth (arch) with ember glow
    ax = 36
    c.flat(ax - 4, 98, ax + 80, 159, C('stone', 0))
    c.flat(ax, 102, ax + 76, 159, C('ember', 0))
    c.flat(ax + 4, 106, ax + 72, 159, C('ember', 1))
    c.flat(ax + 10, 118, ax + 66, 159, C('ember', 2))
    c.flat(ax + 18, 128, ax + 58, 159, C('ember', 3))
    c.flat(ax + 26, 138, ax + 50, 159, C('ember', 4))
    c.flat(ax + 32, 146, ax + 44, 159, C('ember', 5))
    c.flat(ax - 4, 156, ax + 80, 159, C('stone', 3))                 # hearth lip
    # door (smith's) right side, 2 tiles wide
    dx = W - 118 + 20
    door(c, dx, 104, 48, 52)
    # banner mounted
    return outline(c.im)

# ---------------------------------------------------------------- light pools (stepped)
def pool(radius_tiles, tint, aspect=0.8):
    r = int(radius_tiles * T)
    W = 2 * r + 2; H = int(2 * r * aspect) + 2
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for rel, a in zip(POOL_RADII, POOL_ALPHA):
        rx = int(r * rel); ry = int(r * rel * aspect)
        # paint 'a' as step on top of previous: use overwrite with cumulative alpha
        d.ellipse([r + 1 - rx, H // 2 - ry, r + 1 + rx, H // 2 + ry], fill=tuple(tint) + (int(255 * a),))
    return im

# ---------------------------------------------------------------- map
MAPW, MAPH = 48, 34
def build_map(sp):
    """returns base image, props list, lights, collision rows"""
    base = Image.new('RGBA', (MAPW * T, MAPH * T), C('stone', 0))
    tile = sp['tile']
    blocked = [[0] * MAPW for _ in range(MAPH)]
    # inner plaza bounds
    X0, X1, Y0, Y1 = 4, 43, 9, 29     # floor rect (inclusive); buildings occupy y 3..8 above
    def put(im, tx, ty):
        base.alpha_composite(im, (int(tx * T), int(ty * T)))
    for ty in range(Y0, Y1 + 1):
        for tx in range(X0, X1 + 1):
            put(tile['flag%d' % ((tx * 7 + ty * 13 + (tx * ty) // 5) % 4)], tx, ty)
    # E-W road y 21..24 and N-S road x 22..25 (4 wide each), cobble
    for tx in range(X0, X1 + 1):
        for ty in range(21, 25): put(tile['cob%d' % ((tx + ty) % 2)], tx, ty)
    for ty in range(Y0, Y1 + 2):
        for tx in range(22, 26): put(tile['cob%d' % ((tx + ty) % 2)], tx, ty)
    # well ring (wood-brown cobble, radius 4 around well centre)
    wcx, wcy = 24.0, 15.5
    for ty in range(Y0, 22):
        for tx in range(X0, X1 + 1):
            dx = (tx + .5 - wcx); dy = (ty + .5 - wcy) * 1.25
            if dx * dx + dy * dy <= 3.1 ** 2: put(tile['ring'], tx, ty)
    # south gate road extension through the wall (x 22..25) down to margin
    for ty in range(Y1 + 1, MAPH):
        for tx in range(22, 26): put(tile['cob%d' % ((tx + ty) % 2)], tx, ty)
    # walls: south wall y=30.. with gate; west/east verticals; north has buildings
    wy = Y1 + 1   # 30
    for tx in range(X0 - 1, X1 + 2):
        if 22 <= tx <= 25: continue
        kind = 'wall_h'
        if tx == 21: kind = 'wall_capR'
        if tx == 26: kind = 'wall_capL'
        put(tile[kind], tx, wy)
        blocked[wy][tx] = 1
    for ty in range(Y0, Y1 + 1):
        put(tile['wall_v'], X0 - 1, ty); put(tile['wall_v'], X1 + 1, ty)
        blocked[ty][X0 - 1] = 1; blocked[ty][X1 + 1] = 1
    for tx in (22, 25):  # gate pillars
        pass
    # buildings (north): tavern x 8..19, forge x 31..40; gaps = low wall run
    props = []
    def building(img, tx, ty_bottom, tw):
        put(img, tx, ty_bottom - 5)
        for yy in range(ty_bottom - 5, ty_bottom):
            for xx in range(tx, tx + tw): blocked[yy][xx] = 1
    building(sp['tavern'], 8, Y0, 12)
    building(sp['forge'], 31, Y0, 10)
    # north low walls between/around buildings (row Y0-1)
    for tx in range(X0 - 1, X1 + 2):
        if 8 <= tx < 20 or 31 <= tx < 41: continue
        put(tile['wall_h'], tx, Y0 - 1); blocked[Y0 - 1][tx] = 1
    for tx in range(X0 - 1, X1 + 2):
        for ty in range(Y0 - 2, 0, -1):
            pass
    # void above north walls already base color; blocked rows above
    for ty in range(0, Y0 - 1):
        for tx in range(MAPW): blocked[ty][tx] = 1
    for tx in range(MAPW):
        for ty in range(MAPH):
            if tx < X0 - 1 or tx > X1 + 1 or ty > wy and not (22 <= tx <= 25): blocked[ty][tx] = 1
    # props: (name, feet_tx, feet_ty (in tiles, float), footprint (w,h) tiles centered on feet, light)
    P = lambda n, x, y, fw=1, fh=1, v=0: props.append(dict(n=n, x=x, y=y, fw=fw, fh=fh, v=v))
    P('well', 24.0, 17.1, 3, 2)
    P('wagon', 40.0, 19.3, 3, 1)
    P('hay0', 36.2, 19.4, 1, 1); P('hay1', 42.0, 17.6, 1, 1)
    P('stall', 8.2, 16.9, 3, 1); P('stall', 8.2, 25.6 + 0.0, 3, 1)
    P('barrel0', 12.2, 10.3, 1, 1); P('barrel1', 13.0, 10.45, 1, 1); P('barrel0', 12.6, 10.9, 1, 1)
    P('bucket', 22.6, 18.2, 1, 1); P('bucket', 14.5, 10.5, 1, 1); P('bucket', 11.6, 19.4, 1, 1)
    P('crate0', 17.4, 10.6, 1, 1); P('crate1', 18.5, 10.7, 1, 1); P('crate0', 17.9, 9.9, 1, 1)
    P('crate0', 5.6, 20.3, 1, 1); P('crate1', 6.6, 20.4, 1, 1)
    P('crate0', 31.5, 16.8, 1, 1); P('barrel1', 33.2, 17.0, 1, 1)
    P('anvil', 36.5, 10.5, 1, 1); P('barrel1', 39.6, 10.4, 1, 1); P('bucket', 38.4, 10.7, 1, 1)
    P('banner', 9.6, 10.6, 1, 1); P('banner', 18.6, 10.8, 1, 1)
    P('lantern', 20.5, 12.6, 1, 1); P('lantern', 28.5, 12.6, 1, 1); P('lantern', 10.5, 21.0, 1, 1)
    P('lantern', 36.5, 21.0, 1, 1)
    P('lantern', 21.5, 19.2, 1, 1); P('lantern', 26.5, 19.2, 1, 1); P('torch_blue', 21.5, 23.6, 1, 1); P('torch_green', 26.5, 23.6, 1, 1)
    P('torch_green', 21.0, 29.7, 1, 1); P('torch_green', 5.6, 12.2, 1, 1); P('torch_green', 43.0, 28.0, 1, 1)
    P('torch_blue', 27.0, 29.7, 1, 1); P('torch_blue', 5.2, 27.5, 1, 1); P('torch_blue', 29.5, 10.6, 1, 1)
    lights = []
    for p in props:
        if p['n'] == 'lantern': lights.append(dict(kind='amber', x=p['x'], y=p['y'] - 1.5, r=3.8))
        if p['n'] == 'torch_green': lights.append(dict(kind='green', x=p['x'], y=p['y'] - 1.5, r=3.4))
        if p['n'] == 'torch_blue': lights.append(dict(kind='blue', x=p['x'], y=p['y'] - 1.5, r=3.4))
    lights.append(dict(kind='ember', x=36.2, y=Y0 - 0.8, r=4.4))
    lights.append(dict(kind='amber', x=14.0, y=Y0 - 0.5, r=4.2))   # tavern windows/door
    # prop footprints into collision
    for p in props:
        x0 = int(p['x'] - p['fw'] / 2.0 + 0.0); y0 = int(p['y'] - p['fh'] / 2.0 - 0.0)
        for yy in range(int(math.floor(p['y'] - 0.01)), int(math.floor(p['y'] - 0.01)) + 1):
            for xx in range(int(math.floor(p['x'] - p['fw'] / 2.0 + 0.5)), int(math.floor(p['x'] - p['fw'] / 2.0 + 0.5)) + p['fw']):
                if 0 <= yy < MAPH and 0 <= xx < MAPW: blocked[yy][xx] = 1
        if p['n'] == 'well':
            for xx in (23, 24, 25): blocked[16][xx] = 1; blocked[15][xx] = 1
    # shadows baked into base for props + buildings
    sh = Image.new('RGBA', base.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    for p in props:
        w = {'well': 54, 'wagon': 80, 'stall': 96, 'hay0': 28, 'hay1': 26, 'anvil': 22}.get(p['n'], 18)
        px = p['x'] * T; py = p['y'] * T
        sd.ellipse([px - w // 2, py - 5, px + w // 2, py + 4], fill=(10, 8, 16, 120))
    # building ground shadow (south side)
    for tx, tw in ((8, 12), (31, 10)):
        sd.rectangle([tx * T, Y0 * T, (tx + tw) * T, Y0 * T + 10], fill=(10, 8, 16, 120))
    base.alpha_composite(sh)
    return base, props, lights, blocked, wcx, wcy

NIGHT = dict(color=(8, 10, 26), levels=(0.46, 0.33, 0.20, 0.07))
def night_overlay(m):
    """world-size darkness layer with hard-edged stepped holes at every light (same radii as the colour pools)"""
    import numpy as np
    W, H = m['w'] * T, m['h'] * T
    ys, xs = np.mgrid[0:H, 0:W]
    lvl = np.zeros((H, W), dtype=np.uint8)
    for L in m['lights']:
        r = m['pool_r'][L['kind']] * T
        d = np.sqrt(((xs - L['x'] * T) / r) ** 2 + (((ys - L['y'] * T) / 0.8) / r) ** 2)
        k = np.where(d < POOL_RADII[2], 3, np.where(d < POOL_RADII[1], 2, np.where(d < POOL_RADII[0], 1, 0))).astype(np.uint8)
        lvl = np.maximum(lvl, k)
    a = np.array([int(255 * v) for v in NIGHT['levels']], dtype=np.uint8)[lvl]
    out = np.zeros((H, W, 4), dtype=np.uint8); out[..., 0], out[..., 1], out[..., 2] = NIGHT['color']; out[..., 3] = a
    return Image.fromarray(out, 'RGBA')

def build_all(out):
    os.makedirs(out, exist_ok=True)
    tile = {}
    for v in range(4): tile['flag%d' % v] = flag_tile(v)
    tile['cob0'] = cobble_tile(0); tile['cob1'] = cobble_tile(1)
    tile['ring'] = ring_tile(); tile['void'] = void_tile()
    tile['wall_h'] = wall_h(); tile['wall_capL'] = wall_h('capL'); tile['wall_capR'] = wall_h('capR'); tile['wall_v'] = wall_v()
    spr = {'barrel0': barrel(0), 'barrel1': barrel(1), 'bucket': bucket(), 'crate0': crate(0), 'crate1': crate(1),
           'hay0': hay(0), 'hay1': hay(1), 'wagon': wagon(), 'stall': stall(), 'banner': banner(), 'anvil': anvil(), 'well': well(),
           'pillar': pillar()}
    anim = {'lantern': frames_strip(lantern_post), 'torch_green': frames_strip(lambda f: torch('rune', f)), 'torch_blue': frames_strip(lambda f: torch('frost', f))}
    sp = {'tile': tile, 'tavern': tavern(12), 'forge': forge(10)}
    base, props, lights, blocked, wcx, wcy = build_map(sp)
    # write
    d_t = os.path.join(out, 'tiles'); d_p = os.path.join(out, 'props'); d_l = os.path.join(out, 'lights')
    for d in (d_t, d_p, d_l): os.makedirs(d, exist_ok=True)
    for k, im in tile.items(): im.save(os.path.join(d_t, k + '.png'))
    for k, im in spr.items(): im.save(os.path.join(d_p, k + '.png'))
    for k, im in anim.items(): im.save(os.path.join(d_p, k + '.png'))
    sp['tavern'].save(os.path.join(d_p, 'tavern.png')); sp['forge'].save(os.path.join(d_p, 'forge.png'))
    base.save(os.path.join(out, 'plaza_base.png'))
    pools = {'green': 3.4, 'blue': 3.4, 'amber': 3.8, 'ember': 4.4}
    for k in pools:
        pool(pools[k], LIGHTS[k]['tint']).save(os.path.join(d_l, 'pool_%s.png' % k))
    meta = dict(tile=T, w=MAPW, h=MAPH, props=props, lights=lights, blocked=[''.join(map(str, r)) for r in blocked],
                sizes={k: list(v.size) for k, v in {**spr, **anim}.items()} | {'tavern': list(sp['tavern'].size), 'forge': list(sp['forge'].size)},
                pool_r=pools, start=[24.0, 20.2], well=[wcx, wcy])
    json.dump(meta, open(os.path.join(out, 'plaza_map.json'), 'w'), indent=1)
    night_overlay(meta).save(os.path.join(out, 'night.png'))
    # atlas sheet at 2x
    names = list(tile.items())
    cols = 6; rows = (len(names) + cols - 1) // cols
    sheet = Image.new('RGBA', (cols * 72, rows * 72), (28, 26, 36, 255))
    for i, (k, im) in enumerate(names):
        x, y = (i % cols) * 72 + 4, (i // cols) * 72 + 4
        sheet.alpha_composite(im.resize((64, 64), Image.NEAREST), (x, y))
    sheet.save(os.path.join(out, 'tile_atlas_x2.png'))
    return meta

if __name__ == '__main__':
    m = build_all(sys.argv[1] if len(sys.argv) > 1 else 'out_tiles')
    print('ok', m['w'], m['h'], len(m['props']), len(m['lights']))
