"""Generate-then-clean toolkit: AI image (magenta bg) -> keyed, graded, scaled, palette-quantized, hard-alpha, 1px-outlined sprite.
Palette = locked ramps + midpoint steps between neighbours + a desaturated 'moss' ramp (extra, documented)."""
import sys, os
import numpy as np, cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'palette'))
from ao_palette import RAMPS, OUTLINE

EXTRA = {'moss': [(26, 36, 22), (46, 62, 32), (74, 96, 46)],
         'emerald': [(16, 78, 40), (34, 150, 62), (96, 224, 92), (190, 255, 160)],      # NEW: saturated torch flame
         'cyan': [(18, 62, 132), (36, 120, 224), (104, 196, 255), (206, 238, 255)],      # NEW: saturated torch flame
         'slate': [(30, 30, 36), (52, 52, 58), (76, 76, 82), (104, 104, 108), (136, 134, 136)]}   # NEW ramps (not in the locked set): desaturated moss, neutral slate   # NEW ramp (not in the locked set): desaturated moss
def ext_palette():
    cols = []
    for k, r in {**RAMPS, **EXTRA}.items():
        r = [tuple(c) for c in r]
        cols += r
        for a, b in zip(r, r[1:]): cols.append(tuple((x + y) // 2 for x, y in zip(a, b)))   # extra ramp steps
    cols.append(tuple(OUTLINE))
    return np.array(sorted(set(cols)), dtype=np.uint8)
PAL = ext_palette()
def _lab(a):
    return cv2.cvtColor(a.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
PAL_LAB = _lab(PAL)

def quantize(rgb):
    h, w, _ = rgb.shape
    lab = _lab(rgb.reshape(-1, 3))
    out = np.empty(len(lab), dtype=np.uint8)
    for i in range(0, len(lab), 40000):
        d = ((lab[i:i + 40000, None, :] - PAL_LAB[None]) ** 2)
        d[..., 0] *= 1.3        # favour matching lightness
        out[i:i + 40000] = d.sum(-1).argmin(1)
    return PAL[out].reshape(h, w, 3)

def key_bg(rgb):
    r, g, b = [rgb[..., i].astype(int) for i in range(3)]
    bg = (r > 150) & (b > 80) & (g < 110) & ((r - g) > 90) & ((b - g) > 50)
    fg = ~bg
    fg = cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    fg = cv2.erode(fg, np.ones((3, 3), np.uint8))            # eat the pink/jpeg fringe
    return fg.astype(bool)

def components(fg, min_area=2500):
    n, lab, st, cen = cv2.connectedComponentsWithStats(cv2.dilate(fg.astype(np.uint8), np.ones((9, 9), np.uint8)))
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a >= min_area: out.append((x, y, w, h, lab == i))
    return out

def grade(rgb, bright=0.8, tint=(0.99, 0.99, 1.02)):
    f = rgb.astype(np.float32) * bright * np.array(tint, np.float32)
    return np.clip(f, 0, 255).astype(np.uint8)

def bleed(rgb, fg):
    """fill non-fg with nearest fg colour so resizing does not drag pink in"""
    dist, idx = cv2.distanceTransformWithLabels((~fg).astype(np.uint8), cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(fg); lab_of = {}
    lbl = np.zeros(fg.shape, np.int32); lbl[ys, xs] = 1
    out = rgb.copy()
    inv = cv2.inpaint(rgb, (~fg).astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA)
    out[~fg] = inv[~fg]
    return out

def outline_img(rgba):
    a = rgba[..., 3] > 0
    pad = np.pad(a, 1)
    nb = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
    edge = nb & ~a
    big = np.pad(rgba, ((1, 1), (1, 1), (0, 0)))[1:-1, 1:-1].copy()
    # extend canvas by 1px so outline is not cropped
    h, w = a.shape
    out = np.zeros((h + 2, w + 2, 4), np.uint8); out[1:-1, 1:-1] = rgba
    A = np.pad(a, 1); P = np.pad(A, 1)
    e = (P[:-2, 1:-1] | P[2:, 1:-1] | P[1:-1, :-2] | P[1:-1, 2:])[0:h + 2, 0:w + 2] & ~A
    out[e] = (*OUTLINE, 255)
    return out

G = 2     # screen px per art pixel (the one world density)
def process(rgb, fg, tw=None, th=None, scale=None, bright=0.8, do_outline=True, sharpen=True):
    """crop -> scale to an exact art-pixel grid (area average) -> palette -> hard alpha -> 1 art-px outline -> x2 nearest.
    tw/th/scale are in SCREEN px; the result is always a multiple of G."""
    ys, xs = np.nonzero(fg); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgb = rgb[y0:y1, x0:x1]; fg = fg[y0:y1, x0:x1]
    rgb = bleed(rgb, fg)
    h, w = fg.shape
    if scale is None: scale = (th / h) if th else (tw / w)
    aw, ah = max(2, round(w * scale / G)), max(2, round(h * scale / G))
    rgb = grade(rgb, bright)
    big = cv2.resize(rgb, (aw * 2, ah * 2), interpolation=cv2.INTER_AREA)
    if sharpen:
        bl = cv2.GaussianBlur(big, (0, 0), 1.0); big = np.clip(big.astype(np.float32) * 1.4 - bl.astype(np.float32) * 0.4, 0, 255).astype(np.uint8)
    small = cv2.resize(big, (aw, ah), interpolation=cv2.INTER_AREA)
    a = cv2.resize(fg.astype(np.float32), (aw, ah), interpolation=cv2.INTER_AREA) >= 0.5
    q = quantize(small)
    rgba = np.dstack([q, (a * 255).astype(np.uint8)]); rgba[~a] = 0
    if do_outline: rgba = outline_img(rgba)
    im = Image.fromarray(rgba, 'RGBA')
    return im.resize((im.width * G, im.height * G), Image.NEAREST)

def snap_art(rgb):
    """snap a screen-space RGB texture to the art grid (area average at 1/G, then nearest up)"""
    h, w = rgb.shape[:2]; h2, w2 = h // G, w // G
    s = cv2.resize(rgb, (w2, h2), interpolation=cv2.INTER_AREA)
    return cv2.resize(s, (w2 * G, h2 * G), interpolation=cv2.INTER_NEAREST)

def load(path):
    return np.array(Image.open(path).convert('RGB'))
