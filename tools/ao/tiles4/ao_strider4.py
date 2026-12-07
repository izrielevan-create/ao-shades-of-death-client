"""Strider v4: 4-direction 8-frame walk built from AI-generated hammerless pose stills, at ONE art-pixel scale
(1 art px = 2 screen px, Strider = 50 art px tall = 100 screen px), plus separate back-slot weapon layers.
Usage: ao_strider3.py EDITDIR GENDIR OUTDIR"""
import sys, os, json
import numpy as np, cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'palette'))
from ao_palette import OUTLINE
EDIT, GEN, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)
G = 2                      # screen px per art px
H_ART = 43                 # v4: Strider height in art px (86 screen px, ~1.34 tiles)
CELL = 64                  # art px per cell (128 screen px)
BASE = 60                  # feet baseline row inside the cell (art px)
PAL = np.array(json.load(open('/workspace/mmo-notes/sprites/strider/run1/pal_ext.json'))['colors'], np.uint8)
PAL = np.vstack([PAL, np.array([OUTLINE], np.uint8)])
def lab(a): return cv2.cvtColor(a.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
PL = lab(PAL)
def lift(rgb):                       # brighter / more readable against stone
    f = (rgb.astype(np.float32) / 255.0) ** 0.74
    f = f * 1.10
    return np.clip(f * 255, 0, 255).astype(np.uint8)
def nearest(rgb):
    h, w, _ = rgb.shape; l = lab(rgb.reshape(-1, 3)); idx = np.empty(len(l), np.int32)
    for i in range(0, len(l), 30000):
        d = ((l[i:i + 30000, None] - PL[None]) ** 2); d[..., 0] *= 1.2; idx[i:i + 30000] = d.sum(-1).argmin(1)
    return idx.reshape(h, w)
def keyfg(rgb):
    r, g, b = [rgb[..., i].astype(int) for i in range(3)]
    bg = (r > 130) & (b > 130) & (g < 140) & ((r - g) > 70) & ((b - g) > 70)
    fg = (~bg).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); fg = cv2.erode(fg, np.ones((3, 3), np.uint8))
    n, l, st, _ = cv2.connectedComponentsWithStats(fg)
    if n > 2:
        keep = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA]); fg = (l == keep).astype(np.uint8)
    return fg.astype(bool)
def bleed(rgb, fg):
    inv = cv2.inpaint(rgb, (~fg).astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA); o = rgb.copy(); o[~fg] = inv[~fg]; return o
def vote2(idx):
    h, w = idx.shape; b = idx.reshape(h // 2, 2, w // 2, 2).transpose(0, 2, 1, 3).reshape(h // 2, w // 2, 4)
    lum = PAL.astype(int).sum(1)
    order = np.argsort(lum); rank = np.empty_like(order); rank[order] = np.arange(len(order))
    out = np.empty(b.shape[:2], np.int32)
    cnt = (b[..., :, None] == b[..., None, :]).sum(-1)          # count of equal members for each of the 4
    score = cnt * 1000 - rank[b]                                  # tie -> darker
    out = np.take_along_axis(b, score.argmax(-1)[..., None], -1)[..., 0]
    return out
def to_art(rgb, fg, sc, anchor_xy, dest_xy):
    """scale frame by sc (source px -> art px), return RGBA art-grid image placed on CELLxCELL canvas"""
    rgb = bleed(rgb, fg)
    s2 = sc * 2
    W2, H2 = int(round(rgb.shape[1] * s2)), int(round(rgb.shape[0] * s2))
    big = cv2.resize(lift(rgb), (W2, H2), interpolation=cv2.INTER_AREA)
    a2 = cv2.resize(fg.astype(np.float32), (W2, H2), interpolation=cv2.INTER_AREA)
    # unsharp so thin gold lines survive the vote
    bl = cv2.GaussianBlur(big, (0, 0), 1.2); big = np.clip(big.astype(np.float32) * 1.5 - bl.astype(np.float32) * 0.5, 0, 255).astype(np.uint8)
    # canvas in 2x space
    cw = CELL * 2
    can = np.zeros((cw, cw, 3), np.uint8); ca = np.zeros((cw, cw), np.float32)
    ox = int(round(dest_xy[0] * 2 - anchor_xy[0] * s2)); oy = int(round(dest_xy[1] * 2 - anchor_xy[1] * s2))
    x0, y0 = max(0, ox), max(0, oy); x1, y1 = min(cw, ox + W2), min(cw, oy + H2)
    can[y0:y1, x0:x1] = big[y0 - oy:y1 - oy, x0 - ox:x1 - ox]; ca[y0:y1, x0:x1] = a2[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    idx = vote2(nearest(can)); rgbq = PAL[idx]
    a = cv2.resize(ca, (CELL, CELL), interpolation=cv2.INTER_AREA) >= 0.5
    rgba = np.dstack([rgbq, (a * 255).astype(np.uint8)]); rgba[~a] = 0
    return rgba
def outline(rgba):
    a = rgba[..., 3] > 0; P = np.pad(a, 1)
    e = (P[:-2, 1:-1] | P[2:, 1:-1] | P[1:-1, :-2] | P[1:-1, 2:]) & ~a
    o = rgba.copy(); o[e] = (*OUTLINE, 255); return o
def load(name):
    return np.array(Image.open(os.path.join(EDIT, name)).convert('RGB'))
def info(rgb):
    fg = keyfg(rgb); ys, xs = np.nonzero(fg)
    top, bot = ys.min(), ys.max()
    body = fg[top:top + int((bot - top) * 0.5)]; yy, xx = np.nonzero(body)
    return fg, top, bot, float(xx.mean())
POSES = {'S': ['S_neutral.jpg', 'S_contactR.jpg'], 'N': ['N_neutral.jpg', 'N_contact.jpg'], 'E': ['E_neutral.jpg', 'E_contactA.jpg', 'E_contactB.jpg']}
frames = {}; heads = {}
for d, files in POSES.items():
    nf, ntop, nbot, ncx = info(load(files[0])); sc = H_ART / (nbot - ntop)
    out = {}
    for f in files:
        rgb = load(f); fg, top, bot, cx = info(rgb)
        # anchor = (torso centre x, lowest foot y) -> (CELL/2, BASE)
        rgba = outline(to_art(rgb, fg, sc, (cx, bot), (CELL / 2, BASE)))
        key = f.split('_', 1)[1].split('.')[0]; out[key] = rgba; heads[(d, key)] = (top - bot) * sc    # head height above feet (negative)
    frames[d] = out
def mirror(a): return a[:, ::-1].copy()
seq = {}
S, N, E = frames['S'], frames['N'], frames['E']
S['contactL'] = mirror(S['contactR']); N['contactL'] = mirror(N['contact']); N['contactR'] = N['contact']
heads[('S', 'contactL')] = heads[('S', 'contactR')]; heads[('N', 'contactL')] = heads[('N', 'contact')]; heads[('N', 'contactR')] = heads[('N', 'contact')]
seq['S'] = ['contactR', 'neutral', 'contactL', 'neutral']; seq['N'] = ['contactR', 'neutral', 'contactL', 'neutral']
seq['E'] = ['contactA', 'neutral', 'contactB', 'neutral']
rows = ['N', 'E', 'S', 'W']
body = Image.new('RGBA', (8 * CELL, 4 * CELL)); layout = {}
for r, d in enumerate(rows):
    src = {'N': N, 'E': E, 'S': S, 'W': E}[d]; sq = seq['E' if d == 'W' else d]
    for f in range(8):
        key = sq[f // 2]; im = src[key]
        if d == 'W': im = mirror(im)
        body.paste(Image.fromarray(im, 'RGBA'), (f * CELL, r * CELL)); layout[(d, f)] = (key, heads[('E' if d == 'W' else d, key)])
# ---- back-slot weapon layers (own sheets, same layout; swapped per equipped item)
wsrc = np.array(Image.open(os.path.join(GEN, 'weapons.jpg')).convert('RGB')); wfg = keyfg_all = None
r_, g_, b_ = [wsrc[..., i].astype(int) for i in range(3)]
wbg = (r_ > 130) & (b_ > 130) & (g_ < 140) & ((r_ - g_) > 70) & ((b_ - g_) > 70)
wfg = cv2.erode((~wbg).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
n, lbl, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(wfg.astype(np.uint8), np.ones((9, 9), np.uint8)))
comps = sorted([(st[i][0], i) for i in range(1, n) if st[i][4] > 5000])
items = {}
for name, (_, i) in zip(['hammer', 'sword', 'staff'], comps):
    m = (lbl == i) & wfg; ys, xs = np.nonzero(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    items[name] = (wsrc[y0:y1, x0:x1], m[y0:y1, x0:x1])
LEN = {'hammer': 34, 'sword': 40, 'staff': 43}          # art px along the item (v4, scaled with the body)
def item_art(name, angle_deg):
    rgb, m = items[name]; rgb = bleed(rgb, m)
    h, w = m.shape; sc = LEN[name] / h
    # rotate in hi-res first (clean), then pixelise
    pad = int(max(h, w) * 0.5); R = np.pad(rgb, ((pad, pad), (pad, pad), (0, 0)), mode='edge'); M = np.pad(m, pad).astype(np.float32)
    c = (R.shape[1] / 2, R.shape[0] / 2); T = cv2.getRotationMatrix2D(c, angle_deg, 1.0)
    R2 = cv2.warpAffine(R, T, (R.shape[1], R.shape[0]), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    M2 = cv2.warpAffine(M, T, (R.shape[1], R.shape[0]), flags=cv2.INTER_LINEAR) > 0.5
    return R2, M2, (R.shape[1] / 2, R.shape[0] / 2), sc
import ast
# v4 back mount. E/W: the item sits BEHIND the torso (dx toward the back), tilted so the head pokes up over the
# back shoulder and the grip end drops behind the hip -> reads as slung, not held. Override with AO_PLACE env (dict literal).
PLACE = {   # per facing: (angle deg CCW with head up, centre dx, centre y above feet, under body?)
    'N': (-33, 0, 25, False), 'S': (26, 3, 36, True), 'E': (12, -7, 28, True), 'W': (-12, 7, 28, True)}
PLACE.update(ast.literal_eval(os.environ.get('AO_PLACE', '{}')))
def weapon_sheet(name):
    sheet = Image.new('RGBA', (8 * CELL, 4 * CELL))
    for r, d in enumerate(rows):
        ang, dx, up, under = PLACE[d]
        R2, M2, cen, sc = item_art(name, ang)
        for f in range(8):
            key, hd = layout[(d, f)]
            dyb = (hd - heads[('E' if d == 'W' else d, 'neutral')])          # head moved relative to neutral
            sway = {'contactR': 1, 'contactL': -1}.get(key, 0) if d in ('N', 'S') else 0
            rgba = to_art(R2, M2, sc, cen, (CELL / 2 + dx + sway, BASE - up + dyb))
            # no 1px outline double-up: items already have dark edges; add a clean one
            sheet.paste(Image.fromarray(outline(rgba), 'RGBA'), (f * CELL, r * CELL))
    return sheet
def up2(im): return im.resize((im.width * G, im.height * G), Image.NEAREST)
up2(body).save(os.path.join(OUT, 'strider_walk.png'))
for name in items: up2(weapon_sheet(name)).save(os.path.join(OUT, 'strider_back_%s.png' % name))
json.dump({'cell': CELL * G, 'frames': 8, 'feet_y': BASE * G + 2, 'rows': {'N': 0, 'E': 1, 'S': 2, 'W': 3}, 'back_under': {d: PLACE[d][3] for d in rows}, 'art_px': G, 'height_art': H_ART}, open(os.path.join(OUT, 'meta.json'), 'w'))
print('ok', list(items))
