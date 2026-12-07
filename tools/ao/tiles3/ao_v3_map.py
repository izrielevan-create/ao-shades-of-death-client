"""v3 plaza: compose baked ground/walls/buildings, prop layout, lights, light-pass overlays (flicker frames), fog, vignette, glow.
Pixel scale = screen scale (tile = 64 px, no 2x).  python3 ao_v3_map.py ASSETS_OUT"""
import sys, os, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'palette'))
from ao_palette import RAMPS, OUTLINE, LIGHTS
from ao_clean3 import quantize
OUT = sys.argv[1]
T = 64; MW, MH = 48, 38
rng = random.Random(7)
def P(n): return Image.open(os.path.join(OUT, 'props', n + '.png')).convert('RGBA')
def F(n): return Image.open(os.path.join(OUT, 'floor', n + '.png')).convert('RGBA')
sizes = json.load(open(os.path.join(OUT, 'sizes.json')))
VOID = tuple(RAMPS['stone'][0]) + (255,)
base = Image.new('RGBA', (MW * T, MH * T), VOID)
X0, X1, Y0, Y1 = 4, 43, 14, 33            # plaza floor tile rect (inclusive)
fx0, fy0, fx1, fy1 = X0 * T, Y0 * T, (X1 + 1) * T, (Y1 + 1) * T
# ---- ground: ONE seamless texture, macro wear variation (re-quantized), then hand-scattered decals to break repetition
A = F('plaza_A')
ground = Image.new('RGBA', (fx1 - fx0, fy1 - fy0))
for yy in range(0, ground.height, A.height):
    for xx in range(0, ground.width, A.width): ground.paste(A, (xx, yy))
g = np.array(ground)[..., :3].astype(np.float32)
nz = cv2.resize(np.random.RandomState(11).rand(9, 24).astype(np.float32), (g.shape[1], g.shape[0]), interpolation=cv2.INTER_CUBIC)
nz = (nz - nz.mean()) / (nz.std() + 1e-6)
nz = cv2.resize(cv2.resize(nz, (g.shape[1] // 2, g.shape[0] // 2), interpolation=cv2.INTER_AREA), (g.shape[1], g.shape[0]), interpolation=cv2.INTER_NEAREST)
g = np.clip(g * (1 + 0.075 * nz[..., None]), 0, 255).astype(np.uint8)
ground = Image.fromarray(np.dstack([quantize(g), np.full(g.shape[:2], 255, np.uint8)]), 'RGBA')
base.alpha_composite(ground, (fx0, fy0))
def D(n): return Image.open(os.path.join(OUT, 'decals', n + '.png')).convert('RGBA')
DEC = {n: D(n) for n in ('moss', 'lichen', 'dirt', 'straw', 'hole', 'leaves', 'bones', 'soot')}
wts = [('moss', 10), ('lichen', 6), ('dirt', 6), ('straw', 6), ('hole', 3), ('leaves', 8), ('bones', 2), ('soot', 6)]
bag = [n for n, w in wts for _ in range(w)]
placed = 0; tries = 0
while placed < 40 and tries < 800:
    tries += 1
    n = rng.choice(bag); im = DEC[n]
    x = rng.randrange(fx0 + 20, fx1 - im.width - 20); y = rng.randrange(fy0 + 40, fy1 - im.height - 10)
    cx, cy = x + im.width // 2, y + im.height // 2
    if 22 * T - 20 <= cx <= 26 * T + 20 or 27 * T - 20 <= cy <= 31 * T + 20: continue            # keep roads clean
    if abs(cx - (23.5 * T)) < 220 and abs(cy - (28.5 * T)) < 200: continue
    if rng.random() < 0.5: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    # irregular blob mask on the art grid so square source patches never read as pasted tiles
    aw, ah = im.width // 2, im.height // 2
    yy_, xx_ = np.mgrid[0:ah, 0:aw].astype(np.float32); u = (xx_ - aw / 2) / (aw / 2); v_ = (yy_ - ah / 2) / (ah / 2)
    th = np.arctan2(v_, u); rr_ = np.hypot(u, v_)
    ph = [rng.random() * 6.28 for _ in range(3)]
    lim = 0.78 + 0.16 * np.sin(2 * th + ph[0]) + 0.1 * np.sin(3 * th + ph[1]) + 0.07 * np.sin(5 * th + ph[2])
    bm = np.kron((rr_ < lim).astype(np.uint8), np.ones((2, 2), np.uint8)).astype(bool)
    arr_ = np.array(im); arr_[~bm] = 0; im = Image.fromarray(arr_, 'RGBA')
    base.alpha_composite(im, (x, y)); placed += 1
# ---- roads (cobbles) N-S x 22..25 and E-W y 27..30, with a darker rough edge
road = F('road_6x6')
def road_rect(x0, y0, x1, y1):
    w, h = x1 - x0, y1 - y0
    tile = Image.new('RGBA', (w, h))
    for yy in range(0, h, road.height):
        for xx in range(0, w, road.width): tile.paste(road, (xx, yy))
    m = Image.new('L', (w, h), 255); d = ImageDraw.Draw(m)
    for xx in range(0, w, 6):                                   # rough top/bottom edge (stones missing)
        d.rectangle([xx, 0, xx + 5, rng.randrange(0, 5)], fill=0); d.rectangle([xx, h - 1 - rng.randrange(0, 5), xx + 5, h], fill=0)
    for yy in range(0, h, 6):
        d.rectangle([0, yy, rng.randrange(0, 5), yy + 5], fill=0); d.rectangle([w - 1 - rng.randrange(0, 5), yy, w, yy + 5], fill=0)
    tile.putalpha(m)
    edge = Image.new('RGBA', (w + 4, h + 4), (0, 0, 0, 0)); ed = Image.new('RGBA', (w + 4, h + 4), tuple(RAMPS['stone'][1]) + (255,))
    mm = Image.new('L', (w + 4, h + 4), 0); mm.paste(m.point(lambda v: 255 if v else 0), (2, 2)); mm = mm.filter(__import__('PIL.ImageFilter', fromlist=['x']).MaxFilter(5))
    base.paste(ed, (x0 - 2, y0 - 2), mm); base.alpha_composite(tile, (x0, y0))
road_rect(22 * T, Y0 * T, 26 * T, 38 * T)
road_rect(X0 * T, 27 * T, (X1 + 1) * T, 31 * T)
# ---- puddles (decals) incl. light reflections added later
puddles = [(1300, 1560, 0, 0), (2050, 2080, 1, 1), (640, 1700, 2, 0), (2420, 1560, 3, 0), (1000, 2020, 4, 1), (1850, 1100, 1, 0), (1500, 2200, 0, 1)]
pud_pos = []
for x, y, i, fl in puddles:
    try: p = F('puddle%d' % (i % 5))
    except Exception: continue
    if fl: p = p.transpose(Image.FLIP_LEFT_RIGHT)
    base.alpha_composite(p, (x - p.width // 2, y - p.height // 2)); pud_pos.append((x, y, p.width, p.height))
# ---- wall strip: south wall with gate, north gaps
wall = F('wall_strip'); wh = wall.height
def wall_run(x0, x1, ybot):
    x = x0
    while x < x1:
        seg = wall.crop((0, 0, min(wall.width, x1 - x), wh)); base.alpha_composite(seg, (x, ybot - wh)); x += seg.width
wall_run((X0 - 1) * T, 22 * T, (Y1 + 2) * T); wall_run(26 * T, (X1 + 2) * T, (Y1 + 2) * T)
wall_run((X0 - 1) * T, 8 * T, Y0 * T); wall_run(14 * T + 55, 31 * T, Y0 * T) if False else None
# north gaps beside the buildings
tav, forge = P('tavern'), P('forge')
tx_px = 8 * T; fx_px = 31 * T
wall_run((X0 - 1) * T, tx_px, Y0 * T); wall_run(tx_px + tav.width, fx_px, Y0 * T); wall_run(fx_px + forge.width, (X1 + 2) * T, Y0 * T)
# west/east parapet caps: top rows of the strip, rotated
cap = wall.crop((0, 0, 200, 14)).rotate(90, expand=True)
for yy in range(Y0 * T, (Y1 + 2) * T, cap.height):
    base.alpha_composite(cap, ((X0 - 1) * T + 24, yy)); base.alpha_composite(cap.transpose(Image.FLIP_LEFT_RIGHT), ((X1 + 1) * T + 24, yy))
# ---- building contact shadows then buildings
sh = Image.new('RGBA', base.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
def shadow_ellipse(cx, cy, w, h, a=110): sd.ellipse([cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2], fill=(8, 6, 14, a))
sd.rectangle([tx_px, Y0 * T - 2, tx_px + tav.width, Y0 * T + 14], fill=(8, 6, 14, 100))
sd.rectangle([fx_px, Y0 * T - 2, fx_px + forge.width, Y0 * T + 14], fill=(8, 6, 14, 100))
base.alpha_composite(sh); sh = Image.new('RGBA', base.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
base.alpha_composite(tav, (tx_px, Y0 * T - tav.height)); base.alpha_composite(forge, (fx_px, Y0 * T - forge.height))
# ---- props (feet position in tiles) ----
props = []; blocked = [[0] * MW for _ in range(MH)]
def add(n, x, y, fw=1, flip=False, block=True, light=None, anim=0):
    w, h = sizes[n]; props.append(dict(n=n, x=x, y=y, w=w, h=h, fw=fw, flip=flip, anim=anim))
    if block:
        tx0 = int(math.floor(x - fw / 2.0 + 0.5)); ty = int(math.floor(y - 0.01))
        for xx in range(tx0, tx0 + fw):
            if 0 <= xx < MW and 0 <= ty < MH: blocked[ty][xx] = 1
add('well', 24.0, 21.4, 2)
for yy in (21, 20): blocked[yy][23] = 1; blocked[yy][24] = 1
add('wagon', 40.4, 21.8, 3); add('hay0', 37.2, 21.2, 1); add('hay1', 42.6, 19.6, 1)
add('stall', 7.6, 22.8, 2); add('stall', 40.8, 31.6, 2, flip=True)
add('barrel0', 12.9, 15.4); add('barrel1', 13.7, 15.5); add('barrel_side', 11.6, 16.6, block=False)
add('bucket', 14.6, 15.5); add('bucket', 22.5, 22.6, block=False); add('bucket', 9.5, 24.3, block=False)
add('crate_rune', 9.7, 15.5); add('crate_rune', 10.8, 15.7); add('crate_rune', 6.2, 25.8); add('crate_rune', 33.4, 24.0)
add('barrel1', 35.0, 24.1); add('anvil', 33.2, 15.7); add('barrel0', 36.7, 15.3); add('bucket', 35.7, 15.8, block=False)
add('banner', 8.4, 15.5); add('banner', 15.5, 15.5)
# hand-placed clutter (v3): clusters near the tavern, market, well, forge and gate; none on the tour corridors
add('bench', 11.0, 17.9, 2); add('sacks', 8.9, 17.2); add('firewood', 13.9, 18.7); add('haystack', 19.0, 17.9)
add('crates2', 5.9, 19.6); add('sacks', 6.9, 20.0); add('rack', 36.5, 17.7, 2); add('firewood', 38.4, 17.0)
add('rubble', 31.0, 17.6, block=False); add('trough', 30.3, 19.7, 2); add('signpost', 27.5, 26.8)
add('trough', 21.2, 23.5, 2); add('bench', 28.5, 24.0, 2); add('bench', 19.0, 31.3, 2); add('wheel', 38.8, 25.8)
add('sacks', 42.0, 25.5); add('rubble', 18.0, 21.3, block=False); add('haystack', 8.9, 29.9); add('crates2', 14.3, 31.9)
add('firewood', 30.5, 32.2); add('rope', 25.6, 32.9, block=False); add('rope', 20.6, 24.9, block=False)
for (x, y) in ((21.3, 25.0), (26.7, 25.0), (15.2, 18.4), (36.2, 24.5), (10.0, 29.0)): add('lantern', x, y, anim=3)
for (n, x, y) in (('torch_green', 21.3, 32.2), ('torch_blue', 26.7, 32.2), ('torch_green', 21.0, 35.0), ('torch_blue', 27.0, 35.0), ('torch_blue', 29.5, 15.3), ('torch_green', 5.2, 18.0), ('torch_blue', 5.2, 32.5), ('torch_green', 42.8, 28.0)): add(n, x, y, anim=3)
# collision: buildings / walls / void
for yy in range(MH):
    for xx in range(MW):
        if yy < Y0 or xx < X0 or xx > X1 or yy > Y1 + 1 and not (22 <= xx <= 25): blocked[yy][xx] = 1
for xx in range(MW):
    for yy in (Y1 + 1,):
        if not (22 <= xx <= 25): blocked[yy][xx] = 1
# ---- prop shadows baked under props
for p in props:
    w = {'well': 118, 'wagon': 150, 'stall': 136}.get(p['n'], max(24, int(p['w'] * 0.95)))
    if p['n'] in ('torch_green', 'torch_blue', 'lantern', 'banner'): w = 28
    cx, cy = p['x'] * T, p['y'] * T
    sd.ellipse([cx - w // 2, cy - 7, cx + w // 2, cy + 8], fill=(8, 6, 14, 120))
base.alpha_composite(sh)
# ---- lights (px) ----
def L(kind, x, y, R, pw=1.0): return dict(kind=kind, x=int(x), y=int(y), R=R, pw=pw)
lights = []
for p in props:
    if p['n'] == 'lantern': lights.append(L('amber', p['x'] * T + 10, p['y'] * T - int(p['h'] * 0.84), 400))
    if p['n'] == 'torch_green': lights.append(L('green', p['x'] * T, p['y'] * T - int(p['h'] * 0.9), 320))
    if p['n'] == 'torch_blue': lights.append(L('blue', p['x'] * T, p['y'] * T - int(p['h'] * 0.9), 320))
tdoor = tx_px + tav.width // 2
lights.append(L('amber', tdoor, Y0 * T - 70, 300)); lights.append(L('amber', tx_px + 78, Y0 * T - 110, 170, .8)); lights.append(L('amber', tx_px + tav.width - 78, Y0 * T - 110, 170, .8))
mouth_x = fx_px + int(forge.width * 0.44)
lights.append(L('ember', mouth_x, Y0 * T - 55, 440)); lights.append(L('ember', mouth_x, Y0 * T - 105, 210, 1.0))
json.dump(dict(w=MW, h=MH, tile=T, props=props, lights=lights, blocked=[''.join(map(str, r)) for r in blocked],
               tavern=[tx_px, Y0 * T - tav.height], forge=[fx_px, Y0 * T - forge.height], start=[23, 28], puddles=pud_pos, mouth=[mouth_x, Y0 * T - 55],
               sizes=sizes), open(os.path.join(OUT, 'map.json'), 'w'), indent=1)
# ---- puddle light reflections (static, baked): puddle pixels near a light pick up its colour
arr = np.array(base)
for (px, py, pw, ph) in pud_pos:
    x0, y0, x1, y1 = px - pw // 2, py - ph // 2, px + pw // 2, py + ph // 2
    sub = arr[y0:y1, x0:x1]
    r_, g_, b_ = [sub[..., i].astype(int) for i in range(3)]
    water = (b_ > r_ + 6) & (b_ > g_ - 2)
    for Lg in lights:
        d = math.hypot(Lg['x'] - px, (Lg['y'] - py) / 0.85)
        if d < Lg['R'] * 1.15:
            I = 1 - d / (Lg['R'] * 1.15); col = np.array(LIGHTS[Lg['kind']]['hi'], np.float32)
            yy, xx = np.nonzero(water)
            streak = ((xx * 2 + yy) % 7 < 2) | (((xx - 3) * 2 + yy) % 11 < 1)
            for j in range(len(yy)):
                if streak[j]: sub[yy[j], xx[j], :3] = np.clip(sub[yy[j], xx[j], :3] * (1 - 0.55 * I) + col * 0.55 * I, 0, 255).astype(np.uint8)
base = Image.fromarray(arr)
base.save(os.path.join(OUT, 'base.png'))
# ---- light pass overlays: ambient navy + stepped coloured light; 8 loop frames with per-light breathing (sine) + flicker harmonics.
# The client cross-fades neighbouring frames, so intensity changes read as smooth breathing while every band edge stays crisp.
NF = 8; SC = 2
H, W = MH * T // SC, MW * T // SC
ys, xs = np.mgrid[0:H, 0:W].astype(np.float32); xs *= SC; ys *= SC
navy = np.array([10, 11, 22], np.float32); BANDS = 9
# water mask (puddles) at overlay resolution: puddle pixels pick up the light colour and flicker with it
wm = np.zeros((MH * T, MW * T), bool)
arr0 = np.array(base)
for (px, py, pw, ph) in pud_pos:
    x0, y0, x1, y1 = px - pw // 2, py - ph // 2, px + pw // 2, py + ph // 2
    sub = arr0[y0:y1, x0:x1]; r_, g_, b_ = [sub[..., i].astype(int) for i in range(3)]
    wm[y0:y1, x0:x1] = (sub[..., 3] > 0) & (b_ > r_ + 6) & (b_ > g_ - 2)
wmask = cv2.resize(wm.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST).astype(bool)
LP = []
for i, Lg in enumerate(lights):
    rr = random.Random(i * 53 + 5)
    amp = {'amber': 0.055, 'green': 0.085, 'blue': 0.075, 'ember': 0.15}.get(Lg['kind'], 0.06)
    LP.append(dict(a1=amp, m1=1 + (i % 2), p1=rr.random(), a2=amp * 0.45, m2=3 + (i % 2), p2=rr.random()))
def overlay(frame):
    I_tot = np.zeros((H, W), np.float32); col_acc = np.zeros((H, W, 3), np.float32); wsum = np.zeros((H, W), np.float32) + 1e-6
    t = frame / NF
    for i, Lg in enumerate(lights):
        q = LP[i]
        s_i = 1 + q['a1'] * math.sin(2 * math.pi * (q['m1'] * t + q['p1'])) + q['a2'] * math.sin(2 * math.pi * (q['m2'] * t + q['p2']))
        R = Lg['R'] * (1 + 0.55 * (s_i - 1))
        d = np.sqrt(((xs - Lg['x']) / R) ** 2 + (((ys - Lg['y']) / 0.85) / R) ** 2)
        I = np.clip(1 - d, 0, 1) ** 1.35 * Lg['pw'] * np.clip(s_i, 0.7, 1.3)
        I = np.floor(np.clip(I, 0, 1) * BANDS + 0.5) / BANDS                      # stepped bands: crisp, no gradient
        c = np.array(LIGHTS[Lg['kind']]['tint'], np.float32)
        col_acc += I[..., None] * c; wsum += I; I_tot = 1 - (1 - I_tot) * (1 - I)
    col = col_acc / wsum[..., None]
    Ic = np.clip(I_tot, 0, 1)
    a1 = 0.72 * (1 - np.minimum(1.0, Ic * 1.3))
    a2 = 0.46 * (Ic ** 1.5)
    a = a1 + a2 - a1 * a2
    c1 = navy[None, None]
    c = (c1 * (a1 * (1 - a2))[..., None] + col * a2[..., None]) / np.maximum(a, 1e-4)[..., None]
    # puddles: catch the light colour (brighter, tinted) and breathe with it
    wl = wmask & (Ic > 0.04)
    gl = np.clip(Ic * 1.5, 0, 1)
    c[wl] = np.clip(c[wl] * (1 - 0.65 * gl[wl, None]) + np.minimum(255, col[wl] * 1.25) * 0.65 * gl[wl, None], 0, 255)
    a[wl] = a[wl] * (1 - 0.8 * gl[wl])
    out = np.zeros((H, W, 4), np.uint8); out[..., :3] = np.clip(c, 0, 255).astype(np.uint8); out[..., 3] = (np.clip(a, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(out, 'RGBA')
os.makedirs(os.path.join(OUT, 'light'), exist_ok=True)
for f in range(NF): overlay(f).save(os.path.join(OUT, 'light', 'night_%d.png' % f))
# ---- fog (stepped, 3 alpha levels, tileable) and vignette (screen space, 3 hard steps)
fh, fw = 360, 640
n1 = cv2.resize(np.random.RandomState(3).rand(9, 16).astype(np.float32), (fw, fh), interpolation=cv2.INTER_CUBIC)
n1 = (n1 - n1.min()) / (n1.max() - n1.min())
fog = np.zeros((fh, fw, 4), np.uint8); lvl = np.digitize(n1, [0.55, 0.7, 0.85])
for i, a in enumerate([0, 14, 24, 34]): fog[lvl == i] = (150, 170, 200, a)
Image.fromarray(fog, 'RGBA').save(os.path.join(OUT, 'light', 'fog.png'))
vw, vh = 1280, 720; yy, xx = np.mgrid[0:vh, 0:vw].astype(np.float32)
dd = np.sqrt(((xx - vw / 2) / (vw / 2)) ** 2 + ((yy - vh / 2) / (vh / 2)) ** 2)
v = np.zeros((vh, vw, 4), np.uint8); v[..., :3] = (4, 5, 14)
v[..., 3] = np.select([dd > 1.25, dd > 1.1, dd > 0.95], [150, 95, 50], 0).astype(np.uint8)
Image.fromarray(v, 'RGBA').save(os.path.join(OUT, 'light', 'vignette.png'))
# ---- equipped glow: small stepped green pool for Strider's feet/hammer
g = Image.new('RGBA', (200, 170), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
for rel, a in zip((1.0, .66, .36), (30, 48, 70)):
    rx, ry = int(95 * rel), int(80 * rel); gd.ellipse([100 - rx, 85 - ry, 100 + rx, 85 + ry], fill=(98, 232, 82, a))
g.save(os.path.join(OUT, 'light', 'hero_glow.png'))
print('map ok', len(props), 'props', len(lights), 'lights')
