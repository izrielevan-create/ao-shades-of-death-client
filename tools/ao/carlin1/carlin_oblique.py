"""Tibia-style 45-degree oblique boxes for Carlin (the 'depth rule').
Ground stays a flat top-down grid; anything that stands up is projected (x, y, height k) -> (x - k, y - k): each art pixel
of height moves one pixel up AND one pixel left (TibiaKing 'O Basico: Perspectiva'; OTLand sprite threads). So a box shows
its top (shifted up-left by its height), its south face (horizontal top/bottom, 45-degree sides) and its east face
(vertical sides, 45-degree top/bottom - side windows run diagonally). North and west faces are never seen.
Light comes from the upper left: tops 1.0, south faces 0.8, east faces 0.58; shadows fall to the lower right."""
import numpy as np, cv2
from carlin_lib import *
OUTL = np.array(OUTLINE, np.float32)
class Box:
    def __init__(self, x0, y0, x1, y1, h, base=0.0, top=None, south=None, east=None, name='box', solid=True, sdeco=None, edeco=None):
        # tile units, inclusive tile ranges -> continuous [x0, x1+1) ; h, base in tiles
        self.X0, self.Y0, self.X1, self.Y1 = x0, y0, x1 + 1, y1 + 1
        self.h, self.base, self.top, self.south, self.east, self.name, self.solid = h, base, top, south, east, name, solid
        self.sdeco, self.edeco = sdeco, edeco
def render(boxes, ox, oy, wt, ht, layer=None):
    """draw boxes (painter order: north-west first) onto an art-res RGBA canvas whose top-left is tile (ox, oy)"""
    C = np.zeros((ht * A, wt * A, 4), np.float32) if layer is None else layer
    for b in sorted(boxes, key=lambda b: (b.Y1 + 3 * b.base, b.X1)):
        X0, Y0, X1, Y1 = [int(round((v - o) * A)) for v, o in ((b.X0, ox), (b.Y0, oy), (b.X1, ox), (b.Y1, oy))]
        kb, kt = int(round(b.base * A)), int(round((b.base + b.h) * A))
        hh = kt - kb
        if hh > 0:
            if b.east is not None:                             # east face: column x = X1-1-k, rows Y0-k .. Y1-k
                tex = b.east(Y1 - Y0, hh) * 0.58               # tex[v (0 = top), u (north->south)]
                for k in range(kb, kt):
                    x = X1 - 1 - k; v = kt - 1 - k
                    if not (0 <= x < C.shape[1]): continue
                    ya, yb = Y0 - k, Y1 - k
                    sa, sb = max(0, ya), min(C.shape[0], yb)
                    if sb <= sa: continue
                    C[sa:sb, x, :3] = tex[v, sa - ya:sb - ya]; C[sa:sb, x, 3] = 255
            if b.south is not None:                            # south face: row y = Y1-1-k, cols X0-k .. X1-k
                tex = b.south(X1 - X0, hh) * 0.8               # tex[v (0 = top), u (west->east)]
                for k in range(kb, kt):
                    y = Y1 - 1 - k; v = kt - 1 - k
                    if not (0 <= y < C.shape[0]): continue
                    xa, xb = X0 - k, X1 - k
                    sa, sb = max(0, xa), min(C.shape[1], xb)
                    if sb <= sa: continue
                    C[y, sa:sb, :3] = tex[v, sa - xa:sb - xa]; C[y, sa:sb, 3] = 255
        if hh > 0 and b.sdeco: b.sdeco(C, X0, Y0, X1, Y1, kb, kt)           # upright decoration (windows, arches) painted over the sheared face
        if hh > 0 and b.edeco: b.edeco(C, X0, Y0, X1, Y1, kb, kt)
        if b.top is not None:
            tex = b.top(X1 - X0, Y1 - Y0)
            ya, xa = Y0 - kt, X0 - kt
            sa, sb, ta, tb = max(0, ya), min(C.shape[0], ya + tex.shape[0]), max(0, xa), min(C.shape[1], xa + tex.shape[1])
            if sb > sa and tb > ta:
                t = tex[sa - ya:sb - ya, ta - xa:tb - xa]
                if t.shape[2] == 4:
                    m = t[..., 3] > 0; sub = C[sa:sb, ta:tb]; sub[m, :3] = t[m, :3]; sub[m, 3] = 255
                else:
                    C[sa:sb, ta:tb, :3] = t; C[sa:sb, ta:tb, 3] = 255
        # crisp dark outline on the silhouette edges that face the camera (thick-outline look, R3-A) + a lit rim on the top edge
        if hh > 0:
            for k in (kb, kt - 1):
                y = Y1 - 1 - k
                if 0 <= y < C.shape[0]: C[y, max(0, X0 - k):max(0, X1 - k), :3] *= 0.45
            if b.south is not None:
                for k, f in ((kt - 2, 1.38), (kt - 3, 1.18)):
                    y = Y1 - 1 - k
                    if 0 <= y < C.shape[0] and k > kb: C[y, max(0, X0 - k):max(0, X1 - k), :3] = np.minimum(C[y, max(0, X0 - k):max(0, X1 - k), :3] * f, 255)
            if b.east is not None:
                for k in (kt - 1, kb):
                    x = X1 - 1 - k
                    if 0 <= x < C.shape[1]: C[max(0, Y0 - k):max(0, Y1 - k), x, :3] *= 0.5
    return C
def shadows(ground, boxes, ox, oy, mask=None, strength=0.62, slope=0.7, ao_on=True):
    """cast shadows to the lower right (light from the upper left) + ambient occlusion where walls meet the ground"""
    H_, W_ = ground.shape[:2]
    sh = np.zeros((H_, W_), np.uint8); ao = np.zeros((H_, W_), np.uint8)
    for b in boxes:
        X0, Y0, X1, Y1 = [int(round((v - o) * A)) for v, o in ((b.X0, ox), (b.Y0, oy), (b.X1, ox), (b.Y1, oy))]
        if b.base > 0.05: continue
        d = int(round(b.h * A * slope))
        pts = np.array([(X1, Y0), (X1 + d, Y0 + d), (X1 + d, Y1 + d), (X0 + d, Y1 + d), (X0, Y1), (X1, Y1)], np.int32)
        cv2.fillPoly(sh, [pts], 1); cv2.rectangle(ao, (X0, Y0), (X1 - 1, Y1 - 1), 1, -1)
        cv2.rectangle(sh, (X0, Y0), (X1 - 1, Y1 - 1), 0, -1)
    aod = cv2.distanceTransform((1 - ao).astype(np.uint8), cv2.DIST_L2, 3)
    aof = np.clip(aod / 7.0, 0, 1) * 0.35 + 0.65 if ao_on else np.ones_like(aod)
    f = np.where(sh > 0, strength, 1.0) * aof
    if mask is not None: f = np.where(mask, f, 1.0)
    ground *= f[..., None]
    return ground
# ---------------------------------------------------------------- materials (return float RGB [h, w, 3] art)
def m_ashlar(seed, ramp=('stone', 2, 4), rowh=8, tint=None, tt=0.0, slits=0, slit_col=(255, 178, 80)):
    def f(w, h):
        img = np.zeros((h, w, 3), np.float32); stones(img, 0, 0, w, h, seed, ramp, rowh)
        if tint is not None: img[:] = lerp(img, tint, tt)
        if slits and h >= 22:                                   # tall lit arrow-slit windows (window glow)
            for cx in range(slits * A // 2 + 3, w - 4, slits * A):
                top, hg = int(h * 0.28), int(h * 0.42)
                for yy in range(top, top + hg):
                    k = (yy - top) / hg; half = 2 if yy > top + 3 else 1
                    img[yy, cx - half - 1:cx + half + 1] = OUTL * 1.3
                    img[yy, cx - half:cx + half] = lerp(np.array(slit_col, np.float32) * 0.8, np.array(slit_col, np.float32) * 1.15, k)
                img[top - 2:top, cx - 3:cx + 3] = R['stone'][4]; img[top + hg:top + hg + 2, cx - 4:cx + 4] = R['stone'][3]
        img[0:2] = np.minimum(img[0:2] * 1.3, 255); img[h - 2:h] *= 0.55
        moss = (vnoise(h, w, 4, seed + 1, 2) > 0.72) & (np.arange(h)[:, None] > h * 0.6); img[moss] = lerp(img[moss], R['moss'][1], 0.5)
        return img
    return f
def m_arcade(seed, bay=2, pier=10, tint=None, tt=0.0, lantern=False, glow=True):
    """ashlar face with round arches every `bay` tiles: the openings are deep shadow (a cloister behind)"""
    base = m_ashlar(seed, tint=tint, tt=tt)
    def f(w, h):
        img = base(w, h)
        bw = bay * A; spring = int(h * 0.42)
        for x0 in range(0, w, bw):
            xa, xb = x0 + pier // 2, min(w, x0 + bw - pier // 2)
            cx, r = (xa + xb) / 2, (xb - xa) / 2
            for y in range(int(spring - r), h - 3):
                if y < 0: continue
                if y < spring:
                    dx = np.sqrt(max(0.0, r * r - (spring - y) ** 2))
                    a_, b_ = int(cx - dx), int(cx + dx)
                else: a_, b_ = xa, xb
                if b_ > a_:
                    dep = np.linspace(0.0, 1.0, h)[y]
                    img[y, a_:b_] = lerp(OUTL * 1.1, R['violet'][0] * 1.3, 0.3 + 0.4 * dep)
                    if glow and (x0 // bw + seed) % 2 == 0:          # a lit bay: a lamp burning in the cloister behind
                        gx = 1.0 - abs((np.arange(a_, b_) - cx) / max(1.0, r))
                        img[y, a_:b_] = lerp(img[y, a_:b_], np.array([255, 178, 80], np.float32), np.clip(0.25 + 0.55 * gx * (0.4 + 0.6 * dep), 0, 0.85)[:, None])
                    img[y, a_:min(b_, a_ + 2)] = R['stone'][1]
            ya = max(0, int(spring - r) - 3)                     # voussoir ring
            for t in np.linspace(np.pi, 2 * np.pi, 40):
                xx, yy = int(cx + (r + 1.5) * np.cos(t)), int(spring + (r + 1.5) * np.sin(t))
                if 0 <= yy < h and 0 <= xx < w: img[max(0, yy - 1):yy + 2, max(0, xx - 1):xx + 2] = R['stone'][4]
        img[h - 3:h] = R['stone'][2] * 0.7
        return img
    return f
def m_slate(seed, dark=True):
    def f(w, h):
        img = np.zeros((h, w, 3), np.float32); g = np.random.default_rng(seed)
        c0 = lerp(R['violet'][0], R['stone'][0], 0.4) if dark else R['stone'][1]; c1 = lerp(R['violet'][2], R['stone'][2], 0.5) if dark else R['stone'][3]
        for y in range(0, h, 5):
            off = 4 if (y // 5) % 2 else 0
            for x in range(-off, w, 8):
                c = lerp(c0, c1, g.uniform(0.2, 0.8)); img[y:y + 5, max(0, x):x + 8] = c
                img[y + 4:y + 5, max(0, x):x + 8] *= 0.6
                if x >= 0: img[y:y + 5, x] *= 0.6
        img[0:2] = np.minimum(img[0:2] * 1.25, 255); img[h - 2:h] = OUTL
        return img
    return f
def m_walk(seed):
    """the raised walkway / dais tread: big pale flags with a lit front edge"""
    def f(w, h):
        img = np.zeros((h, w, 3), np.float32); stones(img, 0, 0, w, h, seed, ('stone', 3, 5), 16)
        img[h - 2:h] *= 0.7
        return img
    return f
def m_obsidian(seed):
    def f(w, h):
        img = np.zeros((h, w, 3), np.float32); stones(img, 0, 0, w, h, seed, ('stone', 0, 2), 8)
        img[:] = lerp(img, R['violet'][1], 0.45); img[0:2] = lerp(R['violet'][3], R['stone'][3], 0.4)
        return img
    return f
def m_merlons(seed):
    """parapet top with merlons (as an RGBA top texture)"""
    def f(w, h):
        img = np.zeros((h, w, 4), np.float32); img[..., 3] = 255
        img[..., :3] = lerp(R['stone'][2], R['stone'][3], 0.5)
        img[:, :, :3] *= (0.9 + 0.2 * vnoise(h, w, 4, seed)[..., None])
        img[h - 2:h, :, :3] *= 0.6
        return img
    return f

# ---------------------------------------------------------------- upright decoration: windows and arches stay vertical on screen
# (only the wall silhouette is sheared, like a Tibia sprite: the openings read as openings, not as diagonal slashes)
def _opening(C, x_of_k, ks, hw_of_k, X0, X1, Y1, colfn, rim=None):
    for k in ks:
        y = Y1 - 1 - k
        if not (0 <= y < C.shape[0]): continue
        xc = x_of_k(k); hw = hw_of_k(k)
        xa, xb = int(round(xc - hw)), int(round(xc + hw))
        xa, xb = max(xa, X0 - k, 0), min(xb, X1 - k, C.shape[1])
        if xb <= xa: continue
        C[y, xa:xb, :3] = colfn(k, xa, xb); C[y, xa:xb, 3] = 255
        if rim is not None:
            C[y, xa:xa + 1, :3] = rim; C[y, max(xa, xb - 1):xb, :3] = rim * 0.6
def s_openings(bay=1, hw=5, k0=7, k1=24, kind='lancet', lit=(1, 2), glow=(150, 100, 235), skip=(), every=1, off=0):
    """upright openings along a south face. lit = (modulus, residue): bays with i % modulus == residue-1 glow, others are dark"""
    def f(C, X0, Y0, X1, Y1, kb, kt):
        n = (X1 - X0) // (bay * A); kmid = (k0 + k1) // 2
        for i in range(n):
            if i in skip or (i + off) % every: continue
            xc_base = X0 + (i + 0.5) * bay * A
            xc = xc_base - kmid
            top = k1; lit_ = (i % lit[0]) == lit[1] - 1
            def hwk(k, hw=hw, top=top):
                if kind == 'rect': return hw
                r = hw
                if kind == 'lancet': return max(1.0, hw * min(1.0, (top - k + 1) / (hw * 1.6))) if k > top - hw * 1.6 else hw
                if k > top - r: return np.sqrt(max(0.0, r * r - (k - (top - r)) ** 2))
                return hw
            def colfn(k, xa, xb, lit_=lit_):
                t = (k - k0) / max(1, k1 - k0)
                g = np.array(glow, np.float32)
                if lit_: c = lerp(g * 0.55, g * 1.15, t)
                else: c = lerp(OUTL * 1.2, R['violet'][0] * 1.4, t * 0.6)
                return np.minimum(np.broadcast_to(c, (xb - xa, 3)), 255)
            _opening(C, lambda k, xc=xc: xc, range(k0, k1), hwk, X0, X1, Y1, colfn, rim=R['stone'][3] if kind != 'rect' else R['stone'][2])
            # sill + lintel
            for kk, w_ in ((k0 - 1, hw + 2), (k1, hw + 1)):
                y = Y1 - 1 - kk
                if 0 <= y < C.shape[0]:
                    xa, xb = max(int(xc - w_), X0 - kk, 0), min(int(xc + w_), X1 - kk, C.shape[1])
                    if xb > xa: C[y, xa:xb, :3] = R['stone'][4] if kk == k0 - 1 else R['stone'][3]
    return f
def e_openings(every=3, hw=3, hgt=18, base=7, glow=(255, 178, 80), first=1):
    """upright slit windows on an east face: the strip is one tile wide, windows sit in its middle"""
    def f(C, X0, Y0, X1, Y1, kb, kt):
        n = (Y1 - Y0) // A; kmid = (kb + kt) // 2
        for i in range(first, n, every):
            xc = X1 - 1 - kmid; yc = Y0 + i * A + A // 2 - kmid
            for dy in range(hgt):
                y = yc - hgt // 2 + dy
                if not (0 <= y < C.shape[0]): continue
                w_ = hw if dy > 3 else max(1, int(hw * (dy + 1) / 4))
                xa, xb = max(0, xc - w_), min(C.shape[1], xc + w_)
                t = dy / hgt
                C[y, xa:xb, :3] = lerp(np.array(glow, np.float32) * 0.6, np.array(glow, np.float32) * 1.1, t); C[y, xa:xb, 3] = 255
                C[y, xa - 1:xa, :3] = OUTL * 1.3; C[y, xb:xb + 1, :3] = OUTL * 1.3
            y = yc + hgt // 2
            if 0 <= y < C.shape[0]: C[y, max(0, xc - hw - 1):xc + hw + 1, :3] = R['stone'][3]
    return f
