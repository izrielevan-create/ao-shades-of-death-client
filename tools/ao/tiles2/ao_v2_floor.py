"""Seamless floor textures + puddle decals + wall strip from generated sheets."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ao_clean import *
GEN = sys.argv[1]; OUT = sys.argv[2]
os.makedirs(os.path.join(OUT, 'floor'), exist_ok=True)
def cosw(n):
    t = np.linspace(0, 1, n, endpoint=False)
    return 0.5 - 0.5 * np.cos(2 * np.pi * (t + 0.0)) if False else np.sin(np.pi * t) ** 2   # 0 at edges, 1 in the middle
def seamless(a):
    h, w = a.shape[:2]
    R = np.roll(np.roll(a, h // 2, 0), w // 2, 1)
    M = (cosw(h)[:, None] * cosw(w)[None, :])[..., None]
    M = np.clip(M * 1.0, 0, 1) ** 0.6
    return (a.astype(np.float32) * M + R.astype(np.float32) * (1 - M)).astype(np.uint8)
def seamless_x(a):
    h, w = a.shape[:2]; R = np.roll(a, w // 2, 1)
    M = (cosw(w)[None, :, None]) ** 0.6
    return (a.astype(np.float32) * M + R.astype(np.float32) * (1 - M)).astype(np.uint8)
def finish(a, scale, name, bright=0.8, snap=1, contrast=1.55):
    h, w = a.shape[:2]
    g = grade(a, bright).astype(np.float32); g = np.clip((g - 80) * contrast + 80, 0, 255).astype(np.uint8)
    small = cv2.resize(g, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
    if snap > 1:
        sw, sh = small.shape[1] // snap, small.shape[0] // snap
        small = cv2.resize(cv2.resize(small, (sw, sh), interpolation=cv2.INTER_AREA), (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST)
    q = quantize(small); Image.fromarray(q).save(os.path.join(OUT, 'floor', name + '.png')); return q
# --- plaza flagstones (floor_a): remove puddles by inpaint, keep moss + cracks
fa = load(os.path.join(GEN, 'floor_a.jpg'))
r, g, b = [fa[..., i].astype(int) for i in range(3)]
puddle = ((b > r + 28) & (b > g + 8)).astype(np.uint8)
puddle = cv2.morphologyEx(puddle, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
n, lab, st, cen = cv2.connectedComponentsWithStats(cv2.dilate(puddle, np.ones((5, 5), np.uint8)))
decals = []
for i in range(1, n):
    x, y, w, h, a = st[i]
    if a > 1800 and y > 70 and y + h < 950:
        decals.append((x, y, w, h, lab == i))
# puddle-free bands (no inpainting smears): A = upper band, B = lower band
bandA = fa[225:535, 90:1000].astype(np.float32); bandB = fa[625:850, 20:1000].astype(np.float32)
bandB = (bandB - bandB.mean((0, 1))) / bandB.std((0, 1)) * bandA.std((0, 1)) + bandA.mean((0, 1))
def flatten(a):
    a = a.astype(np.float32); bl = cv2.GaussianBlur(a, (0, 0), 38)
    return np.clip(a - bl + a.mean((0, 1)), 0, 255).astype(np.uint8)
bandA = flatten(bandA); bandB = flatten(bandB)
q = finish(seamless(bandA), 0.62, 'plaza_A', bright=1.0); print('plaza A', q.shape)
q = finish(seamless(bandB), 0.62, 'plaza_B', bright=1.0); print('plaza B', q.shape)
# --- road cobbles (floor_b)
fb = load(os.path.join(GEN, 'floor_b.jpg'))
sb = seamless(fb[100:100 + 768, 100:100 + 768])
q2 = finish(sb, 0.5, 'road_6x6', snap=1)               # 384 px = 6x6 tiles
print('road tex', q2.shape)
# --- puddle decals
k = 0
for x, y, w, h, m in decals:
    pad = 14
    x0, y0 = max(0, x - pad), max(0, y - pad); x1, y1 = min(1024, x + w + pad), min(1024, y + h + pad)
    mm = cv2.dilate((lab[y0:y1, x0:x1] == lab[y + h // 2, x + w // 2]).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    mm = mm & (cv2.dilate(puddle[y0:y1, x0:x1], np.ones((7, 7), np.uint8)) > 0)
    if mm.sum() < 500: continue
    im = process(fa[y0:y1, x0:x1], mm, scale=0.56, bright=1.1, do_outline=False)
    im.save(os.path.join(OUT, 'floor', 'puddle%d.png' % k)); k += 1
print('puddles', k)
# --- wall strip: segment rows between magenta bands
wl = load(os.path.join(GEN, 'wall.jpg')); fg = key_bg(wl)
ys, xs = np.nonzero(fg); y0, y1 = ys.min(), ys.max() + 1
strip = wl[y0:y1]
strip = seamless_x(strip[:, :1280])
sm = cv2.resize(grade(strip, 0.8), (round(1280 * 0.32), round(strip.shape[0] * 0.32)), interpolation=cv2.INTER_AREA)
Image.fromarray(quantize(sm)).save(os.path.join(OUT, 'floor', 'wall_strip.png')); print('wall', sm.shape)
