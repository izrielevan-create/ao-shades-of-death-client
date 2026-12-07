"""Carlin Phase 1 - the crown and the axis (plan v2): Obsidian Temple on the crown, round Death's Square with the Lord Death
statue, Gate Road from the East gate to the West gate, the Pilgrim Stair, real height levels (z7 lowland .. z4 crown) joined by
TFS-style floorchange ramps. Depot & Bank is a locked shell (Phase 2), the wall ring near the gates is the frame (Phase 3 polish),
every other building is an empty roped plot. v5 art rules: 64 px tiles, 2 px art grid, locked palette (+ the documented violet
ramp), generated art only (GenerateImage sheets in /workspace/mmo-notes/tiles/carlin1/gen + the v4/v3 sheets).
usage: ao_carlin_p1.py OUTDIR"""
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'tiles5'))
from carlin_lib import *
import carlin_geo as G
import ao5_formats as F
OUT = sys.argv[1]; os.makedirs(os.path.join(OUT, 'props'), exist_ok=True)
GEN = '/workspace/mmo-notes/tiles/carlin1/gen'; GEN4 = '/workspace/mmo-notes/tiles/v4/gen'; GEN3 = '/workspace/mmo-notes/tiles/v3/gen'
V3 = '/workspace/mmo-notes/tiles/v3/out'; STRIDER = '/workspace/mmo-notes/sprites/strider/v4/out'
XMIN, YMIN, W, H = G.XMIN, G.YMIN, G.W, G.H
rng = np.random.default_rng(2026)
OUTL = np.array(OUTLINE, np.float32)

# ======================================================================== fast palette quantize for whole floors (6-bit LUT)
_LUT = None
def qbig(rgb):
    global _LUT
    if _LUT is None:
        g = (np.arange(64) * 4 + 2).astype(np.uint8)
        grid = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 1, 3)
        _LUT = quantize(grid).reshape(64, 64, 64, 3)
    q = np.clip(rgb, 0, 255).astype(np.uint8) >> 2
    return _LUT[q[..., 0], q[..., 1], q[..., 2]]
def x2(a): return np.repeat(np.repeat(a, 2, 0), 2, 1)
def rgba(a3): return np.dstack([a3, np.full(a3.shape[:2], 255, np.uint8)])

# ======================================================================== props (generated sheets, measured sizes)
_sheets = {}
def sheet(path, by='band', band=220, ma=1500):
    if path not in _sheets:
        rgb = load(path); fg = key_bg(rgb); cs = components(fg, ma)
        cs.sort(key=(lambda c: c[0]) if by == 'x' else (lambda c: (round((c[1] + c[3] / 2) / band), c[0])))
        _sheets[path] = (rgb, fg, cs)
    return _sheets[path]
def prop(path, i, by='band', **kw):
    rgb, fg, cs = sheet(path, by); return process(rgb, cs[i][4] & fg, **kw)
P = {}
g4 = lambda n: os.path.join(GEN4, n + '.jpg')
P['lamp_amber'] = prop(g4('lamps'), 2, by='x', th=114); P['lamp_short'] = prop(g4('lamps'), 3, by='x', th=96)
P['wall_lantern'] = prop(g4('lamps'), 5, by='x', th=64); P['torch_blue'] = prop(g4('lamps'), 7, by='x', th=56)
P['tree_ash'] = prop(g4('nature'), 0, tw=196); P['fir'] = prop(g4('nature'), 1, th=176); P['bush'] = prop(g4('nature'), 2, tw=62)
P['bush_flower'] = prop(g4('nature'), 3, tw=62); P['tallgrass'] = prop(g4('nature'), 5, tw=50); P['flowers'] = prop(g4('nature'), 6, tw=50)
P['bench'] = prop(g4('street'), 8, tw=100); P['notice'] = prop(g4('street'), 2, tw=96); P['rain_barrel'] = prop(g4('street'), 3, th=60)
P['cart'] = prop(g4('street'), 4, tw=112); P['crates'] = prop(g4('shop'), 4, tw=58); P['sack'] = prop(g4('shop'), 5, tw=46)
P['fence'] = prop(g4('house'), 8, tw=124)
def _fence_tile():
    """a weathered field-fence run (one tile, N-S): two rails, a squared post with a lit cap (drawn at 32 art px, 2x like every tile)"""
    from PIL import ImageDraw
    im = Image.new('RGBA', (32, 32), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for x0 in (12, 17):                                               # rails run the whole tile so neighbours join
        d.rectangle([x0, 0, x0 + 2, 31], fill=(92, 66, 44, 255)); d.line([x0, 0, x0, 31], fill=(128, 96, 66, 255)); d.line([x0 + 2, 0, x0 + 2, 31], fill=(58, 40, 30, 255))
    d.rectangle([11, 9, 20, 27], fill=(104, 76, 50, 255)); d.rectangle([11, 9, 20, 11], fill=(150, 116, 80, 255))
    d.line([11, 12, 11, 27], fill=(130, 98, 68, 255)); d.rectangle([18, 12, 20, 27], fill=(66, 46, 32, 255)); d.rectangle([11, 26, 20, 27], fill=(48, 34, 26, 255))
    a = np.array(im); return Image.fromarray(np.array(Image.fromarray(a).resize((64, 64), Image.NEAREST)), 'RGBA')
P['fence_post'] = _fence_tile()
P['barrel'] = prop(os.path.join(GEN3, 'props.jpg'), 0, th=64)
# Carlin sheets (GenerateImage, 2026-12-07): x-sorted where the sheet is one row
tp = os.path.join(GEN, 'temple_props.jpg')
P['cot'] = prop(tp, 0, tw=112); P['brazier'] = prop(tp, 1, th=92); P['bell'] = prop(tp, 2, th=112); P['altar'] = prop(tp, 3, tw=124)
P['incense'] = prop(tp, 4, th=100); P['candles'] = prop(tp, 5, tw=60); P['banner'] = prop(tp, 6, th=132); P['basin'] = prop(tp, 7, tw=66)
P['statue'] = prop(os.path.join(GEN, 'statue.jpg'), 0, th=232)
P['statue_big'] = prop(os.path.join(GEN, 'statue.jpg'), 0, th=360)
monk = [prop(os.path.join(GEN, 'monk.jpg'), i, by='x', th=88) for i in range(4)]      # front, faces-left, faces-right, back
for k, v in P.items(): v.save(os.path.join(OUT, 'props', k + '.png'))
sizes = {k: v.size for k, v in P.items()}

# ======================================================================== item registry + map
items = []; names = {}; groups = {}; tiles = {}; lights_dbg = []
def new_item(name, imgs, w, h, attrs, phases=1, floorchange=None):
    t = F.Thing(w=w, h=h, phases=phases, attrs=attrs)
    for ph, im in enumerate(imgs): t.set(im, phase=ph)
    items.append(t); sid = 99 + len(items); names[sid] = name
    if floorchange: FLOORCHANGE[sid] = floorchange
    if 'ground' in attrs: groups[sid] = 1
    return sid
FLOORCHANGE = {}
def put(x, y, z, iid, ground=False):
    st = tiles.setdefault((x, y, z), [None])
    if ground: st[0] = iid
    else: st.append(iid)
def A_(**kw):
    order = ['ground', 'onBottom', 'onTop', 'notWalkable', 'notMoveable', 'blockProjectile', 'light', 'dontHide', 'displacement', 'animateAlways', 'minimapColor']
    return {k: kw[k] for k in order if k in kw}
BLOCK = new_item('blocker', [Image.new('RGBA', (64, 64))], 1, 1, A_(notWalkable=1, notMoveable=1, blockProjectile=1))
SOLID_W = dict(onBottom=1, notWalkable=1, notMoveable=1, blockProjectile=1)
LC = dict(cyan=65, green=68, amber=199, ember=192, warm=205, pale=137, violet=167)
GRP = dict(temple=180, depot=181, archW=182, archE=183, archN=184)          # roof groups (minimap colour) - terrain uses 0 + dontHide
def tilec(x, y, dx=0, dy=0): return (x - XMIN) * T + T // 2 + dx, (y - YMIN + 1) * T - 6 + dy
def flame_frames(im, n=4):
    a = np.array(im).astype(np.float32); rgb = a[..., :3]
    mx = rgb.max(-1); mn = rgb.min(-1); sat = (mx - mn) / (mx + 1)
    flame = (a[..., 3] > 0) & (mx > 140) & (sat > 0.4)
    out = []
    for k, f in enumerate([1.0, 1.12, 0.9, 1.06][:n]):
        b = a.copy(); b[..., :3][flame] = np.clip(rgb[flame] * f, 0, 255)
        q = quantize(b[..., :3].astype(np.uint8)); b[..., :3] = q; b[a[..., 3] == 0] = 0
        out.append(Image.fromarray(b.astype(np.uint8), 'RGBA'))
    return out
CAN = {}                                   # floor -> art canvas currently being painted (for contact shadows)
def place(name, im, fx, fy, z, solid=True, light=None, block=(), anim=False, shadow=True, onTop=False):
    iw, ih = im.size; left, top = int(round(fx - iw / 2)), int(fy - ih); right, bottom = left + iw, fy
    ax, ay = (right - 1) // T, (bottom - 1) // T
    w, h = ax - left // T + 1, ay - top // T + 1
    ox, oy = (ax - w + 1) * T, (ay - h + 1) * T
    frames = flame_frames(im) if anim else [im]
    imgs = []
    for fr in frames:
        c = Image.new('RGBA', (w * T, h * T)); c.alpha_composite(fr, (left - ox, top - oy)); imgs.append(c)
    at = dict(notWalkable=1, notMoveable=1, blockProjectile=1) if solid else dict(notMoveable=1)
    if onTop: at['onTop'] = 1
    if light: at['light'] = light; lights_dbg.append((name, fx, fy, z, light))
    if anim: at['animateAlways'] = 1
    iid = new_item(name, imgs, w, h, A_(**at), phases=len(imgs))
    tx, ty = ax + XMIN, ay + YMIN
    put(tx, ty, z, iid)
    for bx, by in block:
        if (bx, by) != (tx, ty): put(bx, by, z, BLOCK)
    if shadow and z in CAN:
        g = CAN[z]; sw = max(6, int(iw * 0.36)); sh = max(3, sw // 3)
        yy, xx = np.mgrid[-sh:sh + 1, -sw:sw + 1]; e = (xx / sw) ** 2 + (yy / sh) ** 2 < 1
        cx, cy = int(fx / 2), int(fy / 2) - 1
        ys, xs = np.nonzero(e); ys = ys + cy - sh; xs = xs + cx - sw
        ok = (ys >= 0) & (ys < g.shape[0]) & (xs >= 0) & (xs < g.shape[1])
        g[ys[ok], xs[ok]] *= 0.74
    if light and z in CAN:                                           # painted light pool on the floor under every lit prop
        k = {167: 'violet', 199: 'amber', 205: 'warm', 137: 'pale', 192: 'ember'}.get(light[1])
        if k: glow_pool(CAN[z], fx, fy, 1.5 + 0.55 * light[0], *POOL[k])
    return (tx, ty)
LIGHT_ONLY = {}
def head_light(x, y, z, inten, col):
    k = (inten, col)
    if k not in LIGHT_ONLY:
        dot = Image.new('RGBA', (64, 64)); dot.putpixel((32, 24), (255, 200, 110, 255))
        LIGHT_ONLY[k] = new_item('lamp light', [dot], 1, 1, A_(notMoveable=1, light=(inten, col)))
    put(x, y, z, LIGHT_ONLY[k]); lights_dbg.append(('head', x, y, z, (inten, col)))
ROOM_LIGHT = {}
def room_light(x, y, z, inten=4, col=None):
    col = col or LC['warm']
    if (inten, col) not in ROOM_LIGHT:
        dot = Image.new('RGBA', (64, 64)); dot.putpixel((32, 32), (255, 220, 160, 3))
        ROOM_LIGHT[(inten, col)] = new_item('room light', [dot], 1, 1, A_(notMoveable=1, light=(inten, col)))
    put(x, y, z, ROOM_LIGHT[(inten, col)]); lights_dbg.append(('room', x, y, z, (inten, col)))
def light_ok(x, y, z):
    """the engine skips a light whose tile sits under a ground on the floor above (roof rule): keep lights in the open"""
    return not G.at(G.UP.get(z - 1, G.M()), x + 1, y + 1)
def street_lamp(x, y, z, col='warm'):
    if not (light_ok(x, y, z) and light_ok(x, y - 1, z)): print('lamp under cover skipped', x, y, z); return
    place('street lamp', P['lamp_amber'], *tilec(x, y), z, light=(2, LC[col]), anim=True)
    head_light(x, y - 1, z, 3, LC[col])

# ======================================================================== ground textures (art res, whole floor)
AH, AW = H * A, W * A
def apos(x, y): return (y - YMIN) * A, (x - XMIN) * A          # art px (row, col) of a tile's top-left
def art_dist(polys):
    """distance in art px from every art pixel to the road centre lines (cv2 distance transform)"""
    m = np.full((AH, AW), 255, np.uint8)
    for pl in polys:
        pts = np.array([((x - XMIN) * A, (y - YMIN) * A) for x, y in pl], np.int32)
        cv2.polylines(m, [pts], False, 0, 1)
    return cv2.distanceTransform(m, cv2.DIST_L2, 5)
def tile_mask_art(m):
    return x_up(m.astype(np.uint8), A).astype(bool)
def x_up(m, k): return np.repeat(np.repeat(m, k, 0), k, 1)
def dark_stone_tex(h, w, seed):
    """polished obsidian flagstones with a faint violet sheen (crown precinct, temple floor)"""
    g = np.random.default_rng(seed); img = np.zeros((h, w, 3), np.float32)
    n = vnoise(h, w, 7, seed, 2)[..., None]
    base0, base1 = R['violet'][0] * 1.05, lerp(R['violet'][1], R['stone'][1], 0.5)
    img[:] = lerp(base0, base1, n * 0.9)
    rowh = 16
    for y0 in range(0, h, rowh):
        off = g.integers(0, 24)
        x = -off
        while x < w:
            L = int(g.integers(14, 30)); c = g.uniform(0.85, 1.15)
            xa, xb = max(0, x), min(w, x + L)
            img[y0:y0 + rowh, xa:xb] *= c
            img[y0:y0 + rowh, xa:min(w, xa + 1)] = OUTL * 1.2
            img[y0 + 1:y0 + 2, xa:xb] = np.minimum(img[y0 + 1:y0 + 2, xa:xb] * 1.45, 255)   # polished top edge
            x += L
        img[y0:y0 + 1, :] = OUTL * 1.2
    return img
def precinct_tex(h, w, seed):
    """the crown precinct: pale grey ashlar flagstones (so the black temple reads against it), obsidian kerb lines"""
    img = stonefloor_tex(h, w, seed) * np.array([1.02, 1.0, 1.06], np.float32)
    return img
def rock_tex(h, w, seed, dark=False):
    n = vnoise(h, w, 5, seed, 3)[..., None]; n2 = vnoise(h, w, 2, seed + 3, 1)[..., None]
    c0, c1 = (R['stone'][0] * 0.8, R['stone'][2] * 0.9) if not dark else (OUTL * 1.3, R['stone'][1] * 0.8)
    img = lerp(c0, c1, n * 0.8 + n2 * 0.2)
    cr = vnoise(h, w, 9, seed + 7) > 0.74; img[cr] *= 0.65
    return img

def paint_floor(z):
    """returns the art canvas of floor z: base terrain + roads + square + edges (faces and ramps for the floor above)"""
    can = np.zeros((AH, AW, 3), np.float32)
    exist = G.G[z]
    if z in (7, 6, 5):
        can[:] = grass_tex(AH, AW, 100 + z)
        if z == 7:                                          # lowland: a touch darker / wetter
            can *= 0.9
    if z == 7:
        hol = tile_mask_art(G.HOLLOW)
        can[hol] = rock_tex(AH, AW, 71, dark=True)[hol]
        # the stream at the bottom of the Hollow, wandering around x = -9
        yy = np.arange(AH)[:, None]; xx = np.arange(AW)[None, :]
        cx = (-9 - XMIN) * A + 22 * np.sin(yy / 90.0) + 10 * np.sin(yy / 23.0)
        dd = np.abs(xx - cx)
        water = (dd < 9) & hol
        can[water] = lerp(R['navy'][0], R['teal'][1], np.clip(vnoise(AH, AW, 6, 5)[water][..., None], 0, 1) * 0.6)
        can[(dd < 3) & hol & (vnoise(AH, AW, 3, 6) > 0.6)] = R['frost'][2] * 0.8
        bank = (dd >= 9) & (dd < 12) & hol; can[bank] *= 0.7
    if z == 4:
        can[:] = precinct_tex(AH, AW, 44)
    if z == 5:                                              # wall walk / tower tops paving
        wt = tile_mask_art(G.W5 & ~G.S5)
        can[wt] = stonefloor_tex(AH, AW, 55)[wt] * 0.92
    if z == 4:
        wt = tile_mask_art(G.W4)
        can[wt] = stonefloor_tex(AH, AW, 56)[wt] * 0.9
    # roads: cobbled carriageway (4 tiles) + sandstone sidewalks (1 tile) + kerbs
    if z in G.ROADS:
        d = art_dist(G.ROADS[z])
        rd = road_tex(AH, AW, 300 + z); sl = slab_tex(AH, AW, 310 + z)
        side = (d <= 3 * A) & (d > 2 * A); road = d <= 2 * A
        can[side] = sl[side]; can[road] = rd[road]
        kerb = (np.abs(d - 2 * A) < 2.6); can[kerb] = lerp(R['stone'][3], R['stone'][4], 0.4); can[np.abs(d - 2 * A - 2.6) < 1.2] *= 0.7
        edge = (d > 3 * A) & (d < 3 * A + 2.5); can[edge] *= 0.78                     # grass edge seam
    if z == 5: plaza_ground(can)
    if z == 4:                                              # temple porch slabs (rows 27-28) + steps
        pr = tile_mask_art(G.rect(41, 63, 27, 29) & G.S4)
        can[pr] = slab_tex(AH, AW, 401)[pr] * np.array([0.82, 0.8, 0.86], np.float32)
    plots(can, z)
    return can
def plots(can, z):
    """empty plots: a rope on wooden stakes round the plan footprint; inside the grass is trodden (reserved, Phase 2+)"""
    for (n, nm, x0, y0, x1, y1) in G.PLOTS:
        cxm, cym = int((x0 + x1) / 2), int((y0 + y1) / 2)
        zz = 4 if G.at(G.S4, cxm, cym) else 5 if G.at(G.S5, cxm, cym) else 6
        if zz != z: continue
        r0, c0 = apos(x0, y0); r1, c1 = apos(x1 + 1, y1 + 1)
        inside = np.zeros((AH, AW), bool); inside[r0 + 3:r1 - 3, c0 + 3:c1 - 3] = True
        ok = tile_mask_art(G.WALK[z] & ~G.band(z, 3.01) if z in G.ROADS else G.WALK[z])
        tr = inside & ok & (vnoise(AH, AW, 6, 900 + x0) > 0.62)
        can[tr] = lerp(can[tr], dirt_tex(AH, AW, 901)[tr] * 0.85, 0.35)
        for (ra, ca, rb, cb) in ((r0 + 3, c0 + 3, r0 + 4, c1 - 3), (r1 - 4, c0 + 3, r1 - 3, c1 - 3), (r0 + 3, c0 + 3, r1 - 3, c0 + 4), (r0 + 3, c1 - 4, r1 - 3, c1 - 3)):
            seg = np.zeros((AH, AW), bool); seg[ra:rb, ca:cb] = True; seg &= ok
            can[seg] = lerp(R['hay'][0], R['hay'][1], 0.5) * 0.85
            sh = np.roll(seg, 1, 0) & ~seg & ok; can[sh] *= 0.7
        for yy in range(r0 + 3, r1 - 2, 3 * A):
            for xx in (c0 + 2, c1 - 5):
                if ok[min(AH - 1, yy + 1), min(AW - 1, xx + 1)]: can[yy - 1:yy + 3, xx:xx + 3] = R['wood'][0]; can[yy - 1, xx:xx + 3] = R['wood'][2]
        for xx in range(c0 + 2, c1 - 2, 3 * A):
            for yy in (r0 + 2, r1 - 5):
                if ok[min(AH - 1, yy + 1), min(AW - 1, xx + 1)]: can[yy - 1:yy + 3, xx:xx + 3] = R['wood'][0]; can[yy - 1, xx:xx + 3] = R['wood'][2]

FACE_KIND = {7: 'cliff', 6: 'terrace', 5: 'crown', 4: 'tower'}
def face_tex(kind, seed, w, h):
    img = np.zeros((h, w, 3), np.float32)
    if kind == 'cliff':
        img[:] = rock_tex(h, w, seed)
        img[0:5] = lerp(R['moss'][1], R['moss'][2], 0.5); img[5:7] = R['moss'][0]
        for x in range(0, w, 3):
            L = int(np.random.default_rng(seed + x).integers(2, 9)); img[5:5 + L, x:x + 2] = R['moss'][1]   # grass hanging over the lip
    elif kind in ('terrace', 'wall'):
        stones(img, 0, 0, w, h, seed, ('stone', 1, 3) if kind == 'terrace' else ('stone', 2, 4), 8 if kind == 'terrace' else 7)
        img[0:4] = lerp(R['stone'][3], R['stone'][4], 0.5); img[0] *= 1.1; img[3] *= 0.7               # coping
        moss = (vnoise(h, w, 4, seed, 2) > 0.7) & (np.arange(h)[:, None] > h * 0.55); img[moss] = lerp(img[moss], R['moss'][1], 0.5)
    elif kind in ('crown', 'tower'):
        if kind == 'crown':
            stones(img, 0, 0, w, h, seed, ('stone', 0, 2), 8)
            img[:] = lerp(img, R['violet'][1], 0.35)
        else:
            stones(img, 0, 0, w, h, seed, ('stone', 2, 4), 7)
        img[0:4] = lerp(R['stone'][2], R['violet'][2], 0.3) if kind == 'crown' else R['stone'][4]; img[3] *= 0.6
    img[h - 2:h] *= 0.55                                                              # foot shadow
    return img
def paint_faces(can, z):
    """faces of the solid floor above (z-1) on floor z, plus the stair flights on them"""
    if (z - 1) not in G.UP: return
    up = G.UP[z - 1]
    fz = G.FACE[z]
    for (x, y) in G.tiles_of(fz):
        r0, c0 = apos(x, y)
        south = not G.at(up, x, y + 1); east = not G.at(up, x + 1, y)
        kind = FACE_KIND[z]
        if z == 6 and G.at(G.W5, x, y) and not G.at(G.S5, x, y): kind = 'wall'
        if z == 5 and G.at(G.W4, x, y): kind = 'tower'
        if z == 6 and kind == 'wall' and G.at(G.ARCH, x, y): continue
        t = face_tex(kind, (x * 31 + y * 17) & 0xffff, A, A)
        if east and not south:
            t = t * 0.72; t[:, 0:2] = OUTL * 1.2
            for yy in range(0, A, 7): t[yy, :] *= 0.8
        elif east and south:
            t[:, A - 6:] *= 0.7
        if kind == 'wall' and (x + y) % 5 == 0 and south:                                  # arrow slit
            t[9:23, 14:17] = lerp(OUTL, np.array([255, 170, 80], np.float32), 0.42); t[9, 13:18] = R['stone'][1]; t[8:24, 13] = OUTL; t[8:24, 17] = OUTL
        can[r0:r0 + A, c0:c0 + A] = t
    fset = set(G.tiles_of(fz))
    for (x, y) in fset:                                                                 # ambient occlusion + cast shadow where a face meets the ground
        r0, c0 = apos(x, y)
        if not G.at(up, x, y + 1) and (x, y + 1) not in fset and r0 + A + 18 <= can.shape[0]:
            can[r0 + A:r0 + A + 18, c0:c0 + A] *= np.linspace(0.58, 1.0, 18)[:, None, None]
            can[r0 + A + 18:r0 + A + 26, c0 + 8:c0 + A + 8] *= 0.9
        if not G.at(up, x + 1, y) and (x + 1, y) not in fset and c0 + A + 18 <= can.shape[1]:
            can[r0:r0 + A, c0 + A:c0 + A + 18] *= np.linspace(0.62, 1.0, 18)[None, :, None]
    for (x, y, zz), d in G.RAMPSET.items():
        if zz != z: continue
        r0, c0 = apos(x, y); t = can[r0:r0 + A, c0:c0 + A]
        base = lerp(R['stone'][2], R['stone'][3], 0.5) if z != 5 else lerp(R['violet'][1], R['stone'][2], 0.55)
        if d == 'north':
            for k in range(4):
                y0 = k * 8; t[y0:y0 + 8] = base * (0.82 + 0.06 * k); t[y0:y0 + 2] = np.minimum(base * 1.35, 255); t[y0 + 7] = OUTL * 1.4
            t[:, 0:2] *= 0.6; t[:, A - 2:] *= 0.6
        else:                                                                            # west-climbing flight on an east face
            for k in range(4):
                x0 = k * 8; t[:, x0:x0 + 8] = base * (0.78 + 0.07 * k); t[:, x0:x0 + 2] = np.minimum(base * 1.3, 255); t[:, x0 + 7] = OUTL * 1.4
            t[0:2] *= 0.6; t[A - 2:] *= 0.6
    for (x, y, zz) in G.CHEEKS:
        if zz != z: continue
        r0, c0 = apos(x, y); t = can[r0:r0 + A, c0:c0 + A]
        t[0:6] = lerp(R['stone'][3], R['stone'][4], 0.6); t[5] *= 0.6
def paint_rims(can, z):
    """the top edge of a raised floor: coping along its south / east rims, ramp tops as landing steps"""
    if z not in G.UP or z == 7: return
    up = G.UP[z]
    for (x, y) in G.tiles_of(G.G[z] & up):
        r0, c0 = apos(x, y)
        s = not G.at(up, x, y + 1); e = not G.at(up, x + 1, y)
        if not (s or e): continue
        cope = lerp(R['stone'][3], R['stone'][4], 0.5) if z != 4 else lerp(R['stone'][2], R['violet'][3], 0.35)
        if z == 6: cope = None                                                          # plateau rim: grass lip only
        if s:
            if cope is not None: can[r0 + A - 5:r0 + A, c0:c0 + A] = cope; can[r0 + A - 1, c0:c0 + A] *= 0.6
            else: can[r0 + A - 3:r0 + A, c0:c0 + A] *= 0.8
        if e:
            if cope is not None: can[r0:r0 + A, c0 + A - 5:c0 + A] = cope * 0.9; can[r0:r0 + A, c0 + A - 1] *= 0.6
            else: can[r0:r0 + A, c0 + A - 3:c0 + A] *= 0.8
    for (x, y, zz), d in G.TOPSET.items():
        if zz != z: continue
        r0, c0 = apos(x, y); t = can[r0:r0 + A, c0:c0 + A]
        base = lerp(R['stone'][2], R['stone'][3], 0.6) if z != 4 else lerp(R['violet'][1], R['stone'][2], 0.6)
        if d == 'north':
            for k in range(2):
                y0 = 16 + k * 8; t[y0:y0 + 8] = base * (0.95 - 0.06 * k); t[y0:y0 + 2] = np.minimum(base * 1.35, 255); t[y0 + 7] *= 0.6
        else:
            for k in range(2):
                x0 = 16 + k * 8; t[:, x0:x0 + 8] = base * (0.93 - 0.06 * k); t[:, x0:x0 + 2] = np.minimum(base * 1.3, 255); t[:, x0 + 7] *= 0.6
def paint_wall_tops(can, z):
    """merlons on the outer edge of the wall walk / tower tops"""
    m = (G.W5 & ~G.S5) if z == 5 else G.W4 if z == 4 else None
    if m is None: return
    for (x, y) in G.tiles_of(m & G.G[z]):
        r0, c0 = apos(x, y)
        out_e = not G.at(G.UP[z], x + 1, y) or (z == 5 and G.at(G.INSIDE, x - 2, y) and not G.at(G.INSIDE, x + 2, y))
        out_s = not G.at(G.UP[z], x, y + 1)
        out_w = not G.at(G.UP[z], x - 1, y); out_n = not G.at(G.UP[z], x, y - 1)
        mer = lerp(R['stone'][3], R['stone'][4], 0.5)
        for (cond, sl) in ((out_n, (slice(0, 7), None)), (out_s, (slice(A - 7, A), None)), (out_w, (None, slice(0, 7))), (out_e, (None, slice(A - 7, A)))):
            if not cond: continue
            for k in range(0, A, 12):
                if sl[0] is not None:
                    ra_, rb_ = r0 + sl[0].start, r0 + sl[0].stop
                    can[ra_:rb_, c0 + k:c0 + k + 7] = mer; can[ra_, c0 + k:c0 + k + 7] = np.minimum(mer * 1.3, 255)
                    can[rb_ - 3:rb_, c0 + k:c0 + k + 7] = mer * 0.58; can[ra_:rb_, c0 + k + 6] *= 0.6; can[ra_:rb_, c0 + k] *= 0.8
                    can[rb_:rb_ + 3, c0 + k + 3:c0 + k + 10] *= 0.72 if rb_ + 3 <= can.shape[0] else 1
                else:
                    ca_, cb_ = c0 + sl[1].start, c0 + sl[1].stop
                    can[r0 + k:r0 + k + 7, ca_:cb_] = mer * 0.9; can[r0 + k, ca_:cb_] = np.minimum(mer * 1.2, 255)
                    can[r0 + k:r0 + k + 7, cb_ - 3:cb_] = mer * 0.55; can[r0 + k + 6, ca_:cb_] *= 0.6
                    can[r0 + k + 3:r0 + k + 10, cb_:cb_ + 3] *= 0.72
        if z == 5 and G.at(G.ARCH, x, y):
            can[r0:r0 + A, c0:c0 + A] *= 0.94

def cut_floor(can, z, name):
    """quantize the floor and turn every existing tile into its own ground item (terrain: dontHide; arch: roof group)"""
    q = qbig(can)
    Image.fromarray(q[::2, ::2]).save(os.path.join(OUT, 'floor%d_small.png' % z))
    for (x, y) in G.tiles_of(G.G[z]):
        r0, c0 = apos(x, y)
        im = Image.fromarray(rgba(x2(q[r0:r0 + A, c0:c0 + A])), 'RGBA')
        if z == 5 and G.at(G.ARCH, x, y):
            gk = 'archW' if x < 20 else 'archE' if x > 90 else 'archN'
            at = A_(ground=150, minimapColor=GRP[gk])
        else:
            at = A_(ground=150, dontHide=1, minimapColor=0)
        fc = None
        if (x, y, z) in G.RAMPSET: fc = G.RAMPSET[(x, y, z)]
        if (x, y, z) in G.TOPSET: fc = 'down'
        put(x, y, z, new_item('%s %d' % (name, z), [im], 1, 1, at, floorchange=fc), ground=True)
        if not G.at(G.WALK[z], x, y): put(x, y, z, BLOCK)
    return q

# ======================================================================== structures as items
import carlin_lib as _L
_L.P['chimney'] = prop(g4('street'), 7, th=64)
world = dict(X0=G.X0, Y0=G.Y0, doors=[], buildings=[], npcs=[], ramps=[], tops=[])
def make_door(bid, x, y, z, dimg, enter, n_tall=1, style='wood'):
    out = []
    for op in (False, True):
        leaf = door_leaf(op)
        if style == 'temple' and not op:
            leaf[0:30, 2:30, :3] = lerp(R['violet'][0], R['violet'][1], 0.6)
            for xx in range(2, 30, 6): leaf[0:30, xx, :3] = OUTL
            leaf[10:12, 2:30, :3] = R['stone'][2]; leaf[22:24, 2:30, :3] = R['stone'][2]
            leaf[13:18, 13:19, :3] = R['bone'][2]; leaf[14:16, 14:15, :3] = OUTL; leaf[14:16, 17:18, :3] = OUTL   # skull boss
        lq = quant_rgba_art(leaf); c = dimg.copy(); c.alpha_composite(Image.fromarray(lq, 'RGBA'), (0, c.height - T)); out.append(c)
    closed = new_item('%s door (closed)' % bid, [out[0]], 1, n_tall, A_(**SOLID_W))
    opened = new_item('%s door (open)' % bid, [out[1]], 1, n_tall, A_(onBottom=1, notMoveable=1, blockProjectile=1))
    put(x, y, z, closed)
    world['doors'].append(dict(x=x, y=y, z=z, closed=closed, open=opened, building=bid, enter=enter))
def split_tiles(q, n, rows):
    return [[Image.fromarray(q[r * T:(r + 1) * T, i * T:(i + 1) * T].copy(), 'RGBA') for i in range(n)] for r in range(rows)]

# ---- Obsidian Temple (crown, z4; roof + facade top on z3) ------------------------------------------------------------
TB = G.TEMPLE; TN = TB['x1'] - TB['x0'] + 1
def obsidian_wall(w, h, seed):
    img = np.zeros((h, w, 3), np.float32)
    stones(img, 0, 0, w, h, seed, ('stone', 0, 2), 8)
    img[:] = lerp(img, R['violet'][1], 0.4)
    return img
def lancet(img, cx, top, hgt, glow=True):
    w = 8
    for yy in range(top, top + hgt):
        k = yy - top; half = w // 2 if k > 5 else max(1, int(w / 2 * (k + 1) / 6))
        img[yy, cx - half - 1:cx + half + 1] = R['stone'][2]
        img[yy, cx - half:cx + half] = lerp(R['violet'][3], R['violet'][4], 0.5 + 0.4 * (k / hgt)) if glow else OUTL * 1.4
    img[top + hgt // 2, cx - 4:cx + 4] = R['stone'][2]; img[top:top + hgt, cx] = R['stone'][1]
    img[top + hgt:top + hgt + 2, cx - 6:cx + 6] = R['stone'][3]
def temple_facade():
    w, h = TN * A, 2 * A
    img = np.zeros((h, w, 4), np.float32); img[..., 3] = 255; rgb = img[..., :3]
    rgb[:] = obsidian_wall(w, h, 7)
    stones(rgb, 0, h - 12, w, h, 9, ('stone', 1, 3), 6); rgb[h - 13] = R['stone'][1]           # plinth
    rgb[0:6] = lerp(R['stone'][2], R['violet'][2], 0.3); rgb[6:8] = OUTL * 1.3                   # cornice
    for i in range(0, TN, 2):                                                                  # bone skull frieze
        cx = i * A + A // 2; rgb[1:5, cx - 3:cx + 3] = R['bone'][2]; rgb[2:4, cx - 2] = OUTL; rgb[2:4, cx + 1] = OUTL; rgb[4, cx - 1:cx + 1] = OUTL
    dc = TB['door'] - TB['x0']
    for i in range(TN):
        if abs(i - dc) <= 1 or i in (0, TN - 1): continue
        if i % 2 == 0: lancet(rgb, i * A + A // 2, 14, 30, glow=True)
    cx = dc * A + A // 2                                                                       # grand pointed doorway
    for yy in range(8, h - 2):
        k = yy - 8; half = 22 if k > 14 else int(6 + 16 * (k / 14))
        rgb[yy, cx - half - 4:cx - half] = lerp(R['stone'][2], R['stone'][3], 0.5); rgb[yy, cx + half:cx + half + 4] = lerp(R['stone'][2], R['stone'][3], 0.5)
        rgb[yy, cx - half:cx + half] = OUTL * 1.3 if yy < h - A else rgb[yy, cx - half:cx + half]
    rgb[8:12, cx - 3:cx + 3] = R['bone'][2]
    return img
def temple_roof(rows):
    """obsidian slate roof seen from the south: foreshortened back slope, bone-finial ridge, front slope of pointed slates
    in two tones, pale stone ribs every 3 tiles (the vault lines), a lead gutter at the eave"""
    w, h = TN * A, rows * A
    g = np.random.default_rng(31)
    img = np.zeros((h, w, 3), np.float32)
    ridge = int(h * 0.28)
    c_dark, c_lite = lerp(R['violet'][0], R['stone'][0], 0.3), lerp(R['violet'][2], R['stone'][2], 0.45)
    for y in range(0, ridge, 4):                                   # back slope
        for x in range(-(y // 4 % 2) * 5, w, 10):
            img[y:y + 4, max(0, x):x + 10] = lerp(c_dark, c_lite, g.uniform(0.0, 0.35)) * 0.85; img[y + 3, max(0, x):x + 10] *= 0.6
            if x >= 0: img[y:y + 4, x] *= 0.6
    y = ridge + 5; course = 0
    while y < h - 9:                                               # front slope: pointed slates, lit upper edge
        off = 5 if course % 2 else 0
        lit = 0.25 + 0.6 * (y - ridge) / (h - ridge)               # lower slope catches more light
        for x in range(-off, w, 10):
            c = lerp(c_dark, c_lite, np.clip(lit + g.uniform(-0.18, 0.18), 0, 1))
            xa, xb = max(0, x), min(w, x + 10)
            if xb <= xa: continue
            img[y:y + 7, xa:xb] = c
            img[y, xa:xb] = np.minimum(c * 1.3, 255)
            img[y + 6, xa:xb] = c * 0.55
            if x + 4 >= 0 and x + 6 <= w: img[y + 7, max(0, x + 3):min(w, x + 7)] = c * 0.55   # pointed tip
            img[y:y + 7, xa] = c * 0.6
        y += 7; course += 1
    for rx in range(3 * A, w - A, 3 * A):                          # stone ribs over the vault lines
        img[ridge + 4:h - 6, rx - 2:rx + 2] = lerp(R['stone'][2], R['stone'][3], 0.5); img[ridge + 4:h - 6, rx + 2] *= 0.0; img[ridge + 4:h - 6, rx + 2] += OUTL * 1.2
        img[ridge + 4:h - 6, rx - 2] = np.minimum(img[ridge + 4:h - 6, rx - 2] * 1.2, 255)
    img[ridge:ridge + 5] = lerp(R['stone'][2], R['violet'][2], 0.3); img[ridge] = np.minimum(img[ridge] * 1.35, 255); img[ridge + 4] *= 0.5
    for x in range(10, w, 24):                                     # bone finials on the ridge
        img[ridge - 5:ridge, x:x + 4] = R['bone'][2]; img[ridge - 7:ridge - 5, x + 1:x + 3] = R['bone'][2]
    img[:, 0:3] = lerp(R['stone'][1], R['violet'][1], 0.4); img[:, w - 3:w] = lerp(R['stone'][1], R['violet'][1], 0.4)
    img[h - 6:h - 2] = lerp(R['stone'][1], R['stone'][2], 0.5); img[h - 6] = np.minimum(img[h - 6] * 1.3, 255); img[h - 2:h] = OUTL
    for x in range(6, w, 32): img[h - 6:h - 1, x:x + 3] = R['bone'][1]          # gargoyle spouts
    return img
def spire_img(tw, th, seed):
    """an obsidian needle spire: square belfry with violet lancets, tapering needle, bone finial (art res, RGBA)"""
    w, h = tw * A, th * A
    im = np.zeros((h, w, 4), np.float32)
    cx = w // 2; base_w = int(w * 0.62); bel_h = int(h * 0.3); top = 6
    for yy in range(h):
        if yy >= h - bel_h:                              # belfry
            half = base_w // 2
        else:
            t = (yy - top) / max(1, (h - bel_h - top)); half = max(1, int(1 + (base_w // 2 - 3) * max(0, t) ** 1.25))
            if yy < top: continue
        xa, xb = cx - half, cx + half
        im[yy, xa:xb, 3] = 255
        sh = np.linspace(1.25, 0.6, xb - xa)[:, None]
        im[yy, xa:xb, :3] = lerp(R['violet'][0], lerp(R['violet'][1], R['stone'][1], 0.4), 0.7) * sh
        if yy % 6 == 0 and yy < h - bel_h: im[yy, xa:xb, :3] *= 0.7
        im[yy, xa, :3] = OUTL; im[yy, xb - 1, :3] = OUTL
    bt = h - bel_h
    im[bt:bt + 3, cx - base_w // 2 - 2:cx + base_w // 2 + 2, :3] = R['stone'][2]; im[bt:bt + 3, cx - base_w // 2 - 2:cx + base_w // 2 + 2, 3] = 255
    lancet(im[..., :3], cx, bt + 8, min(22, bel_h - 14), glow=True)
    im[0:top + 2, cx - 1:cx + 2, :3] = R['bone'][2]; im[0:top + 2, cx - 1:cx + 2, 3] = 255; im[2, cx - 3:cx + 4, :3] = R['bone'][2]; im[2, cx - 3:cx + 4, 3] = 255
    return im
def pillar_img(th):
    w, h = 24, th * A
    im = np.zeros((h, w, 4), np.float32); im[..., 3] = 255
    sh = np.linspace(1.3, 0.55, w)[None, :, None]
    im[..., :3] = lerp(R['stone'][2], R['violet'][2], 0.35) * sh
    for x in (6, 12, 18): im[:, x, :3] *= 0.7                                              # flutes
    im[0:8, :, :3] = lerp(R['stone'][2], R['violet'][2], 0.3) * sh; im[8, :, :3] = OUTL      # capital
    im[h - 8:h, :, :3] = lerp(R['stone'][2], R['stone'][3], 0.5) * sh; im[h - 9, :, :3] = OUTL
    im[:, 0, :3] = OUTL; im[:, w - 1, :3] = OUTL
    return im
# ---- oblique buildings: south + east faces as sheared boxes (Box renderer), roof as the floor above ----------------------------
def temple_south(w, h):
    img = np.zeros((h, w, 3), np.float32)
    img[:] = obsidian_wall(w, h, 7)
    stones(img, 0, h - 6, w, h, 9, ('stone', 1, 3), 4); img[h - 7] = R['stone'][1]               # plinth
    img[0:3] = lerp(R['stone'][2], R['violet'][2], 0.3); img[3:4] = OUTL * 1.3                      # cornice
    for i in range(0, TN, 2):                                                                  # bone skull frieze
        cx = i * A + A // 2; img[4:7, cx - 2:cx + 2] = R['bone'][2]; img[5, cx - 1] = OUTL; img[5, cx] = OUTL
    for i in range(1, TN, 4): img[4:h - 6, i * A - 1:i * A + 1] = lerp(R['stone'][2], R['violet'][3], 0.4)   # pilasters
    dc = TB['door'] - TB['x0']
    return img
def temple_east(w, h):
    img = np.zeros((h, w, 3), np.float32)
    img[:] = obsidian_wall(w, h, 11)
    stones(img, 0, h - 6, w, h, 12, ('stone', 1, 3), 4); img[h - 7] = R['stone'][1]
    img[0:3] = lerp(R['stone'][2], R['violet'][2], 0.3); img[3:4] = OUTL * 1.3
    for i in range(0, w // A, 6): img[4:h - 6, i * A:i * A + 2] = lerp(R['stone'][2], R['violet'][3], 0.35)   # buttress lines
    return img
def depot_south(b, door_col, win_cols):
    n = b['x1'] - b['x0'] + 1
    def f(w, h):
        img = np.zeros((h, w, 3), np.float32); stones(img, 0, 0, w, h, 41, ('stone', 2, 4), 7)
        img[0:3] = R['stone'][4]; img[3:4] = OUTL * 1.2
        stones(img, 0, h - 6, w, h, 42, ('stone', 1, 3), 4); img[h - 7] = R['stone'][1]
        return img
    return f
def depot_east(w, h):
    img = np.zeros((h, w, 3), np.float32); stones(img, 0, 0, w, h, 43, ('stone', 2, 4), 7)
    img[0:3] = R['stone'][4]; img[3:4] = OUTL * 1.2
    stones(img, 0, h - 6, w, h, 44, ('stone', 1, 3), 4); img[h - 7] = R['stone'][1]
    return img
def rect_shadow(can, x0, y0, x1, y1, h_tiles, strength=0.66, slope=0.75):
    """cast a lower-right shadow of a solid block onto a floor canvas (no ambient-occlusion inside the footprint)"""
    r0, c0 = apos(x0 - 1, y0 - 1); r1, c1 = apos(x1 + 3, y1 + 3)
    sub = can[r0:r1, c0:c1]
    O.shadows(sub, [O.Box(x0, y0, x1, y1, h_tiles)], x0 - 1, y0 - 1, strength=strength, slope=slope, ao_on=False)
def build_oblique_building(bid, x0, y0, x1, y1, z, south, east, roof_tex, group, door_x, door_style, enter, lights_at=(), sdeco=None, edeco=None):
    """wall layer (south + east faces, 1 tile = one floor of shift) cut into tiles on floor z; roof layer on floor z-1 (opaque
    ground tiles of the roof group). Returns the wall-layer tile images."""
    n = x1 - x0 + 1; rows = y1 - y0 + 1
    ox, oy = x0 - 2, y0 - 3; wt, ht = n + 4, rows + 5
    walls = O.render([O.Box(x0, y0, x1, y1, 1.0, south=south, east=east, name=bid + ' walls', sdeco=sdeco, edeco=edeco)], ox, oy, wt, ht)
    roof = O.render([O.Box(x0, y0, x1, y1, 1.0, top=lambda w, h: roof_tex, name=bid + ' roof')], ox, oy, wt, ht)
    # wall layer -> floor z (footprint ring = solid; elsewhere onTop)
    foot = {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}
    q = quant_rgba_art(walls)
    dtile = (door_x, y1)
    for ty in range(ht):
        for tx in range(wt):
            cell = q[ty * T:(ty + 1) * T, tx * T:(tx + 1) * T]
            if cell[..., 3].max() == 0: continue
            x, y = tx + ox, ty + oy
            im = Image.fromarray(cell.copy(), 'RGBA')
            if (x, y) == dtile:
                arr = np.array(im); cx = T // 2; rr = np.arange(T)[:, None]; cc = np.arange(T)[None, :]
                half = np.where(rr < 20, np.sqrt(np.maximum(0, 17 ** 2 - (20 - rr) ** 2)), 17)
                hole = (np.abs(cc - cx) < half) & (rr >= 4)
                arr[hole] = (OUTL * 1.3).astype(np.uint8).tolist() + [255]
                make_door(bid, x, y, z, Image.fromarray(arr, 'RGBA'), enter, style=door_style); continue
            at = A_(notMoveable=1) if (x, y) in foot else A_(onTop=1, notMoveable=1)
            put(x, y, z, new_item(bid + ' wall', [im], 1, 1, at))
            if (x, y) in foot: put(x, y, z, BLOCK)
    for (lx, lc) in lights_at: head_light(lx, y1, z, 2, lc)
    # roof layer -> floor z-1: tile (dx, dy) displays at (dx, dy) when stored at (dx+1, dy+1)
    rq = quant_rgba_art(roof)
    for ty in range(ht):
        for tx in range(wt):
            cell = rq[ty * T:(ty + 1) * T, tx * T:(tx + 1) * T]
            if cell[..., 3].max() == 0: continue
            x, y = tx + ox + 1, ty + oy + 1
            im = Image.fromarray(np.dstack([cell[..., :3], np.full((T, T), 255, np.uint8)]), 'RGBA')
            put(x, y, z - 1, new_item(bid + ' roof', [im], 1, 1, A_(ground=100, minimapColor=group)), ground=True); put(x, y, z - 1, BLOCK)
    Image.fromarray(rq).save(os.path.join(OUT, 'props', 'roof_layer_%s.png' % bid))
    Image.fromarray(q).save(os.path.join(OUT, 'props', 'wall_layer_%s.png' % bid))
def build_temple():
    x0, x1, y0, y1, z = TB['x0'], TB['x1'], TB['y0'], TB['y1'], TB['z']; dc = TB['door'] - x0
    lit = [(x0 + i, LC['violet']) for i in range(TN) if i % 2 == 0 and abs(i - dc) > 1 and 0 < i < TN - 1]
    build_oblique_building('temple', x0, y0, x1, y1, z, temple_south, temple_east, temple_roof(y1 - y0 + 1), GRP['temple'], TB['door'], 'temple', True, lit,
                             sdeco=O.s_openings(bay=1, hw=4, k0=6, k1=26, kind='lancet', lit=(1, 1), glow=(165, 112, 240), skip=(dc - 1, dc, dc + 1, 0, TN - 1), every=2),
                             edeco=O.e_openings(every=3, hw=3, hgt=18, glow=(165, 112, 240), first=1))
    # back wall (inside face): obsidian ashlar, a dado of bone-white stone
    bw = np.zeros((2 * A, TN * A, 4), np.float32); bw[..., 3] = 255
    bw[..., :3] = obsidian_wall(TN * A, 2 * A, 17) * 0.9; bw[2 * A - 14:2 * A, :, :3] = lerp(R['stone'][2], R['bone'][0], 0.4); bw[2 * A - 14, :, :3] = OUTL
    for i in range(1, TN, 4): lancet(bw[..., :3], i * A + A // 2, 10, 24, glow=True)
    bq = quant_rgba_art(bw)
    for i in range(TN):
        put(x0 + i, y0, z, new_item('temple back wall', [Image.fromarray(bq[:, i * A * 2:(i + 1) * A * 2].copy(), 'RGBA')], 1, 2, A_(**SOLID_W)))
    sw = np.zeros((2 * A, A, 4), np.float32); xa, xb = 0, 10
    sw[:, xa:xb, :3] = lerp(R['violet'][0], R['stone'][1], 0.4); sw[:, xa:xb, 3] = 255
    sw[0:3, xa:xb, :3] *= 1.4; sw[:, xb - 1, :3] = OUTL
    sid = new_item('temple side wall', [Image.fromarray(quant_rgba_art(sw), 'RGBA')], 1, 2, A_(**SOLID_W))
    for y in range(y0 + 1, y1): put(x0, y, z, sid)
    Image.fromarray(quant_art(temple_roof(y1 - y0 + 1))).save(os.path.join(OUT, 'props', 'roof_temple.png'))
    # three spires rising from the back of the roof (items on the roof floor: they fade with the roof)
    for (sx, tw, th) in ((46, 2, 5), (52, 2, 7), (58, 2, 5)):
        im = Image.fromarray(quant_rgba_art(spire_img(tw, th, sx)), 'RGBA')
        iid = new_item('temple spire', [im], tw, th, A_(notWalkable=1, notMoveable=1, blockProjectile=1))
        put(sx + 1, y0 + 5, z - 1, iid)
    # four immense pillars on the porch (canon), always visible
    pim = Image.fromarray(quant_rgba_art(pillar_img(4)), 'RGBA')
    c = Image.new('RGBA', (T, 4 * T)); c.alpha_composite(pim, (T // 2 - pim.width // 2, 0))
    lo_ = new_item('temple pillar', [c.crop((0, 2 * T, T, 4 * T))], 1, 2, A_(notWalkable=1, notMoveable=1, blockProjectile=1))
    hi_ = new_item('temple pillar top', [c.crop((0, 0, T, 2 * T))], 1, 2, A_(notMoveable=1))
    for px in G.PILLARS:
        put(px, 27, z, lo_); put(px + 1, 26, z - 1, hi_)
    world['buildings'].append(dict(id='temple', x0=x0, x1=x1, y0=y0, y1=y1, z=z, group=GRP['temple'], enter=True, side='N'))
def build_depot():
    b = dict(G.DEPOT, roof='slate', wall='stone', side='N', group=GRP['depot'])
    x0, x1, y0, y1, z = b['x0'], b['x1'], b['y0'], b['y1'], b['z']
    _, door_col, win_cols = facade(b)
    build_oblique_building('depot', x0, y0, x1, y1, z, depot_south(b, door_col, win_cols), depot_east,
                           roof(b, y1 - y0 + 1), b['group'], b['door'], 'wood', False,
                           sdeco=O.s_openings(bay=1, hw=5, k0=8, k1=24, kind='rect', lit=(1, 1), glow=(70, 118, 118), skip=set(range(x1 - x0 + 1)) - set(win_cols)),
                           edeco=O.e_openings(every=3, hw=4, hgt=16, glow=(70, 118, 118), first=1))
    for y in range(y0, y1):
        for x in range(x0, x1 + 1): put(x, y, z, BLOCK)
    world['buildings'].append(dict(id='depot', x0=x0, x1=x1, y0=y0, y1=y1, z=z, group=b['group'], enter=False, side='N'))
# ---- gates: open arch (East), closed portcullis (West, North) on the arch face tiles (z6) -----------------------------
def gate_items():
    arch = np.zeros((A, A, 4), np.float32)
    stones(arch[..., :3], 0, 0, A, 15, 3, ('stone', 2, 4), 5); arch[0:15, :, 3] = 255
    arch[0:2, :, :3] = R['stone'][4]; arch[13:15, :, :3] = R['stone'][1]; arch[15, :, :3] = OUTL; arch[15, :, 3] = 255
    for xx in range(4, A, 8): arch[2:13, xx, :3] *= 0.6                                                                    # voussoir joints
    for yy in range(16, 30): arch[yy, :, :3] = OUTL; arch[yy, :, 3] = int(190 * (1 - (yy - 16) / 14) ** 1.3)              # deep shadow under the lintel
    arch[16:A, 0:3, :3] = R['stone'][1]; arch[16:A, A - 3:A, :3] = R['stone'][1]; arch[16:A, 0:3, 3] = 230; arch[16:A, A - 3:A, 3] = 230   # jambs
    arch_id = new_item('gate arch', [Image.fromarray(quant_rgba_art(arch), 'RGBA')], 1, 1, A_(onTop=1, notMoveable=1))
    pc = np.zeros((A, A, 4), np.float32); pc[..., :3] = OUTL * 1.3; pc[..., 3] = 255
    stones(pc[..., :3], 0, 0, A, 8, 4, ('stone', 2, 4), 5); pc[8, :, :3] = OUTL
    for x in range(3, A, 6): pc[9:A, x:x + 2, :3] = R['leather'][1]; pc[9:A, x, :3] = R['leather'][2]
    for y in range(13, A, 7): pc[y:y + 2, :, :3] = R['leather'][1]
    pc[A - 3:A, 3:A:6, :3] = R['stone'][3]
    port_id = new_item('portcullis (closed)', [Image.fromarray(quant_rgba_art(pc), 'RGBA')], 1, 1, A_(**SOLID_W))
    for (x, y) in G.tiles_of(G.ARCHFACE):
        if G.at(G.GATE['E'], x, y) and G.at(G.WALK[6], x, y): put(x, y, 6, arch_id)
        elif G.at(G.GATE['E'], x, y): put(x, y, 6, arch_id); put(x, y, 6, BLOCK)
        else: put(x, y, 6, port_id)
    for k in ('W', 'N'):                                           # the passage behind a closed gate is shut
        for (x, y) in G.tiles_of(G.GATE[k]): put(x, y, 6, BLOCK)

# ======================================================================== floors: paint, dress, cut (one floor in memory at a time)
G.WALK[4] |= G.TEMPLE_IN
def nearest(mask, x, y, r=4):
    best = None
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if G.at(mask, x + dx, y + dy) and (best is None or abs(dx) + abs(dy) < best[0]): best = (abs(dx) + abs(dy), x + dx, y + dy)
    return (best[1], best[2]) if best else None
occupied = set()
def free(x, y, z, m=1):
    for dx in range(-m, m + 1):
        for dy in range(-m, m + 1):
            if (x + dx, y + dy, z) in occupied: return False
    return True
def tree(x, y, z, k):
    occupied.add((x, y, z)); place(k, P[k], *tilec(x, y), z, block=[(x, y)])
def scatter_trees(z, n, kinds, seed, avoid):
    g = np.random.default_rng(seed); cand = G.tiles_of(G.WALK[z] & ~avoid)
    g.shuffle(cand); k = 0
    for (x, y) in cand:
        if k >= n: break
        # keep trees off ramps/roads and out of a 2-tile ring round them so paths stay open
        if not free(x, y, z, 2): continue
        if not all(G.at(G.WALK[z], x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)): continue
        tree(x, y, z, kinds[int(g.integers(len(kinds)))]); k += 1
def plot_mask(z):
    m = G.M()
    for (n, nm, x0, y0, x1, y1) in G.PLOTS: m |= G.rect(x0 - 1, x1 + 1, y0 - 1, y1 + 1)
    return m
def keepout(z):
    k = plot_mask(z) | G.SQUARE
    if z in G.ROADS: k |= G.band(z, 4.6)
    for (x, y, zz) in list(G.RAMPSET) + list(G.TOPSET):
        k |= G.rect(x - 3, x + 3, y - 3, y + 3)
    k |= G.rect(G.DEPOT['x0'] - 1, G.DEPOT['x1'] + 1, G.DEPOT['y0'] - 1, G.DEPOT['y1'] + 2)
    k |= G.rect(104, 117, 36, 56) & G.band(6, 6)
    return k

def floor7():
    can = paint_floor(7); CAN[7] = can; paint_faces(can, 7)
    # the road leaves the shoulder down to the lowland and stops at a field fence (Mist Landing road: Phase 4)
    for y in range(40, 53):
        if G.at(G.G[7], 124, y): place('fence', P['fence_post'], *tilec(124, y), 7, shadow=True); occupied.add((124, y, 7))
    for (x, y, k) in [(119, 41, 'fir'), (122, 50, 'tree_ash'), (125, 44, 'fir'), (126, 49, 'fir'), (118, 52, 'bush'), (121, 40, 'bush_flower')]:
        if G.at(G.G[7], x, y): tree(x, y, 7, k)
    g = np.random.default_rng(77)
    for (x, y) in G.tiles_of(G.G[7] & ~G.HOLLOW & ~G.FACE[7]):
        if g.random() < 0.035 and not G.at(G.WALK[7], x, y) and free(x, y, 7, 1) and not G.at(G.UP[6], x + 1, y + 1):
            k = ['fir', 'fir', 'tree_ash', 'bush', 'tallgrass'][int(g.integers(5))]
            occupied.add((x, y, 7)); place(k, P[k], *tilec(x, y), 7, shadow=True)
    street_lamp(118, 43, 7)
    cut_floor(can, 7, 'ground'); del CAN[7]
def floor6():
    can = paint_floor(6); CAN[6] = can; paint_faces(can, 6); paint_rims(can, 6)
    gate_items()
    for (x, y) in [(6, 45), (14, 45), (20, 50), (21, 44), (90, 39), (98, 42), (104, 43), (113, 43), (113, 49), (49, 54), (54, 58)]:
        t = nearest(G.WALK[6] & G.band(6, 3.01) & ~G.band(6, 2.01), x, y, 3)
        if t: street_lamp(t[0], t[1], 6); occupied.add((t[0], t[1], 6))
    # gate lanterns on the wall faces either side of the East arch, a blue watch torch at the closed West gate
    for (x, y) in [(110, 43), (110, 49)]:
        if G.at(G.FACE[6], x, y): place('gate lantern', P['wall_lantern'], *tilec(x, y, 0, -20), 6, solid=False, light=(3, LC['amber']), anim=True, shadow=False)
    for (x, y) in [(2, 45), (2, 51)]:
        if G.at(G.FACE[6], x, y): place('watch torch', P['torch_blue'], *tilec(x, y, 0, -18), 6, solid=False, light=(2, LC['pale']), anim=True, shadow=False)
    # guard-post stock by the East gate (inside), a cart waiting outside it
    place('crates', P['crates'], *tilec(105, 42), 6); place('barrel', P['barrel'], *tilec(104, 42), 6); occupied.update({(105, 42, 6), (104, 42, 6)})
    place('cart', P['cart'], *tilec(115, 51), 6, block=[(114, 51)]); occupied.update({(115, 51, 6), (114, 51, 6)})
    scatter_trees(6, 38, ['fir', 'fir', 'tree_ash', 'bush', 'bush_flower'], 61, keepout(6) | ~G.INSIDE)
    g = np.random.default_rng(62)
    for (x, y) in G.tiles_of(G.G[6] & ~G.INSIDE & ~G.WALLBAND & ~G.FACE[6]):          # outside the wall: wild, blocked
        if g.random() < 0.06 and free(x, y, 6, 1) and not G.at(G.WALK[6], x, y) and not G.at(G.UP[5], x + 1, y + 1):
            k = ['fir', 'bush', 'tallgrass', 'tree_ash'][int(g.integers(4))]; occupied.add((x, y, 6)); place(k, P[k], *tilec(x, y), 6)
    cut_floor(can, 6, 'ground'); del CAN[6]

# ======================================================================== Death's Square v3: a round enclosed room (oblique rule)
import carlin_oblique as O
CX_, CY_, RA_, RB_, NP_, MOUT = 52.0, 40.0, 11.0, 8.0, 2.4, 1.6          # superellipse = the plan's circle with the corners rounded off
def sq_m(x, y): return (abs(x + 0.5 - CX_) / RA_) ** NP_ + (abs(y + 0.5 - CY_) / RB_) ** NP_
def sq_in(x, y): return sq_m(x, y) <= 1.0
def sq_gap(x, y): return abs(x + 0.5 - CX_) < 3 or abs(y + 0.5 - CY_) < 3
def sq_edge(x, y):                                                    # a ring tile right beside a gate gap: a tall pier
    return abs(abs(x + 0.5 - CX_) - 3.0) < 1.0 and abs(y + 0.5 - CY_) > 5 or abs(abs(y + 0.5 - CY_) - 3.0) < 1.0 and abs(x + 0.5 - CX_) > 8
RING = [(x, y) for y in range(29, 51) for x in range(36, 69) if 1.0 < sq_m(x, y) <= MOUT and not sq_gap(x, y)]
PX0, PX1, PY0, PY1 = 41, 62, 31, 48
ARCH_T = lerp(R['violet'][1], R['stone'][2], 0.7)
def ring_h(x, y):
    s = ((CX_ - (x + 0.5)) / 13.0 + (CY_ - (y + 0.5)) / 10.0) / 2.0     # north-west arc tall (cloisters), south-east arc low (parapets)
    return 1.6 if s > 0.04 else (1.2 if x % 2 == 0 else 0.9)
def ring_boxes():
    boxes = []; seen = {}
    for (x, y) in RING:
        pier = sq_edge(x, y)
        h = 1.65 if pier else ring_h(x, y)
        seen[(x, y)] = (h, pier)
    for y in range(29, 51):
        run = None
        for x in range(36, 70):
            k = seen.get((x, y))
            key = None if k is None else (round(k[0], 2), k[1])
            if run and key == run[0] and k is not None: run[2] = x
            else:
                if run: boxes.append(run)
                run = [key, x, x] if k is not None else None
        if run: boxes.append(run)
    out = []
    for i, (key, xa, xb) in enumerate(boxes):
        (h, pier), y = key, None
    return seen
RING_H = ring_boxes()
def _build_tall():
    boxes = []
    ys = sorted({y for (_, y) in RING_H})
    for y in ys:
        xs = sorted(x for (x, yy) in RING_H if yy == y); run = []
        def flush(run):
            if not run: return
            x0, x1 = run[0], run[-1]; h, pier = RING_H[(x0, y)]; sd = (x0 * 7 + y * 13) % 997
            tall = h >= 1.3 and not pier
            if pier: top, so, ea = O.m_merlons(sd), O.m_ashlar(sd + 1, ('stone', 2, 4), 7, slits=0), O.m_ashlar(sd + 2, ('stone', 2, 4), 7)
            elif tall: top, so, ea = O.m_slate(sd), O.m_ashlar(sd + 1, tint=ARCH_T, tt=0.15), O.m_ashlar(sd + 2, tint=ARCH_T, tt=0.1)
            else: top, so, ea = O.m_merlons(sd), O.m_ashlar(sd + 1, ('stone', 1, 3), 8, tint=ARCH_T, tt=0.4), O.m_ashlar(sd + 2, ('stone', 1, 3), 8, tint=ARCH_T, tt=0.4)
            sd_ = O.s_openings(bay=1, hw=6, k0=6, k1=int(h * A * 0.82), kind='arch', lit=(2, (x0 + y) % 2 + 1), glow=(255, 176, 78)) if tall else None
            ed_ = O.e_openings(every=2, hw=3, hgt=14, base=6, glow=(255, 176, 78), first=0) if tall else None
            boxes.append(O.Box(x0, y, x1, y, h, top=top, south=so, east=ea, name='pier' if pier else 'cloister' if tall else 'parapet', sdeco=sd_, edeco=ed_))
        for x in xs:
            if run and (RING_H[(x, y)] != RING_H[(run[0], y)] or x != run[-1] + 1): flush(run); run = []
            run.append(x)
        flush(run)
    return boxes
WALLS = _build_tall()
def _riser(sd): return O.m_ashlar(sd, ('violet', 1, 3), 8)
def _tread(sd):
    def f(w, h):
        img = np.zeros((h, w, 3), np.float32); stones(img, 0, 0, w, h, sd, ('stone', 3, 5), 12)
        img[:] = lerp(img, R['violet'][4], 0.18); return img
    return f
DAIS = [
    O.Box(48, 36, 55, 43, 0.7, top=_tread(40), south=_riser(41), east=_riser(42), name='dais'),
    O.Box(49, 37, 54, 42, 0.6, base=0.7, top=_tread(43), south=_riser(44), east=_riser(45), name='dais'),
    O.Box(50, 38, 53, 41, 0.5, base=1.3, top=O.m_obsidian(46), south=_riser(47), east=_riser(48), name='dais'),
]
TALL = WALLS + DAIS
DAIS_TOP = 1.8
STATUE_SHADOW = O.Box(51, 40, 52, 41, 5.0, name='statue shadow')
SQ_OX, SQ_OY, SQ_W, SQ_H = 34, 24, 34, 30
def glow_pool(g, fx, fy, rad_tiles, col, s, squash=0.62):
    """paint a soft coloured light pool into a floor canvas (fx, fy in 64 px tile-art coords of the lamp's foot)"""
    cx, cy = fx / 2.0, fy / 2.0 - 2; rad = rad_tiles * A
    x0, x1 = int(max(0, cx - rad)), int(min(g.shape[1], cx + rad + 1)); y0, y1 = int(max(0, cy - rad * squash)), int(min(g.shape[0], cy + rad * squash + 1))
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.hypot((xx - cx) / rad, (yy - cy) / (rad * squash))
    f = np.clip(1.0 - d, 0, 1) ** 1.5 * s
    c = np.array(col, np.float32)
    g[y0:y1, x0:x1] = g[y0:y1, x0:x1] * (1 - f[..., None]) + np.minimum(g[y0:y1, x0:x1] * 0.55 + c * 0.9, 255) * f[..., None]
POOL = dict(violet=((165, 105, 240), 0.5), amber=((255, 188, 96), 0.42), warm=((255, 188, 96), 0.42), pale=((130, 170, 240), 0.32), ember=((255, 130, 60), 0.4))
def plaza_ground(can):
    r0, c0 = apos(PX0 - 3, PY0 - 3); r1, c1 = apos(PX1 + 4, PY1 + 4)
    h, w = r1 - r0, c1 - c0
    g = np.random.default_rng(5150)
    fl = np.zeros((h, w, 3), np.float32)
    cold = lerp(R['stone'][2], R['navy'][1], 0.14); warm = lerp(R['stone'][3], R['bone'][0], 0.18)
    for yy in range(0, h, 16):
        off = int(g.integers(0, 10)) if (yy // 16) % 2 else 0
        xx = -off
        while xx < w:
            step = int(g.choice([12, 16, 16, 20, 24, 28]))
            tone = g.uniform(0.0, 1.0)
            c = lerp(cold, warm, tone) * g.uniform(0.82, 1.1)
            if g.random() < 0.07: c = c * g.uniform(0.62, 0.74)                 # a sunken, dirty slab
            elif g.random() < 0.03: c = lerp(c, R['bone'][1], 0.3)             # a replaced pale slab
            elif g.random() < 0.04: c = lerp(c, R['violet'][2], 0.45)           # a violet-veined slab
            xa, xb = max(0, xx), min(w, xx + step)
            if xb > xa:
                fl[yy:yy + 16, xa:xb] = c
                grad = np.linspace(1.08, 0.92, 16)[:, None, None]; fl[yy:yy + 16, xa:xb] *= grad       # each slab slopes a little
                fl[yy:yy + 1, xa:xb] = np.minimum(c * 1.22, 255)
                fl[yy + 15:yy + 16, xa:xb] = OUTL * 1.5
                if xx >= 0: fl[yy:yy + 16, xx] = OUTL * 1.5
                if g.random() < 0.18:                                                                  # hairline crack
                    cx0 = int(g.integers(xa, xb)); ln = int(g.integers(5, 14))
                    for k in range(ln):
                        yk = yy + 1 + k; xk = cx0 + int(g.integers(-1, 2)) + (k // 4)
                        if yk < yy + 15 and 0 <= xk < w: fl[yk, xk] *= 0.55
                if g.random() < 0.08:                                                                  # chipped corner
                    fl[yy + 1:yy + 4, xb - 4:xb - 1] *= 0.7
            xx += step
    fl *= (0.92 + 0.14 * vnoise(h, w, 6, 77, 2)[..., None])
    fl[vnoise(h, w, 3, 78) > 0.86] *= 0.74
    yy, xx = np.mgrid[0:h, 0:w]
    tx, ty = xx / A + PX0 - 3, yy / A + PY0 - 3
    mm = (np.abs(tx - CX_) / RA_) ** NP_ + (np.abs(ty - CY_) / RB_) ** NP_
    ring = (mm < 0.78) & (mm > 0.38)
    lanes = ((tx > 49.6) & (tx < 54.4)) | ((ty > 37.6) & (ty < 42.4))
    worn = (ring | lanes) & (vnoise(h, w, 5, 79) > 0.3)
    fl[worn] = np.minimum(fl[worn] * 1.1 + 5, 255)
    inside = mm <= 1.0
    # runes round the dais: eight violet glyph slabs (offerings are made here)
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8; gx, gy = CX_ + 6.3 * math.cos(a), CY_ + 5.0 * math.sin(a)
        rr, cc = int((gy - (PY0 - 3)) * A) - 3, int((gx - (PX0 - 3)) * A) - 3
        fl[rr:rr + 7, cc:cc + 7] = lerp(fl[rr:rr + 7, cc:cc + 7], R['violet'][3], 0.55); fl[rr + 1:rr + 6, cc + 3] = R['violet'][4]; fl[rr + 3, cc + 1:cc + 6] = R['violet'][4]
    near = np.zeros((h, w), np.uint8)
    for b in WALLS:
        bx0, by0 = int((b.X0 - (PX0 - 3)) * A), int((b.Y0 - (PY0 - 3)) * A); bx1, by1 = int((b.X1 - (PX0 - 3)) * A), int((b.Y1 - (PY0 - 3)) * A)
        cv2.rectangle(near, (bx0, by0), (bx1 - 1, by1 - 1), 1, -1)
    dist = cv2.distanceTransform((1 - near).astype(np.uint8), cv2.DIST_L2, 3)
    fl[(dist < 24) & (vnoise(h, w, 4, 81, 2) > 0.42)] *= 0.84
    moss = (dist < 14) & (vnoise(h, w, 3, 82, 2) > 0.6); fl[moss] = lerp(fl[moss], R['moss'][1], 0.55)
    sub = can[r0:r1, c0:c1]
    sub[inside] = fl[inside]
    O.shadows(sub, WALLS + DAIS[:1] + [STATUE_SHADOW], PX0 - 3, PY0 - 3)
    # pools of light: violet at the dais, cool moonlight spilling through the roof gaps
    gp = lambda tx_, ty_: ((tx_ - XMIN) * T + T // 2, (ty_ - YMIN + 1) * T)
    glow_pool(sub, (CX_ - (PX0 - 3)) * T, (CY_ + 0.4 - (PY0 - 3) + 0.5) * T, 7.0, (150, 95, 230), 0.34, 0.8)
    for (mx, my, rad) in [(46.0, 35.5, 4.6), (58.5, 44.5, 4.6), (52.0, 46.0, 4.0), (45.0, 44.0, 3.4)]:
        glow_pool(sub, (mx - (PX0 - 3)) * T, (my - (PY0 - 3)) * T, rad, (120, 160, 235), 0.16, 0.75)
def sq_foot():
    foot = set()
    for b in TALL:
        if b.solid:
            for x in range(int(b.X0), int(b.X1)):
                for y in range(int(b.Y0), int(b.Y1)): foot.add((x, y))
    return foot
def cut_pieces(lay, ox, oy, wt, ht, z, foot, name, solid_skip=()):
    """cut an oblique layer (art-res RGBA) into per-tile items: onTop where the tile is walkable, normal + BLOCK on the footprint"""
    q = quant_rgba_art(lay); n = 0
    for ty in range(ht):
        for tx in range(wt):
            cell = q[ty * T:(ty + 1) * T, tx * T:(tx + 1) * T]
            if cell[..., 3].max() == 0: continue
            x, y = tx + ox, ty + oy
            im = Image.fromarray(cell.copy(), 'RGBA')
            at = A_(notMoveable=1) if (x, y) in foot else A_(onTop=1, notMoveable=1)
            put(x, y, z, new_item(name, [im], 1, 1, at))
            if (x, y) in foot and (x, y) not in solid_skip: put(x, y, z, BLOCK)
            n += 1
    return q
def plaza_build(can):
    lay = O.render(TALL, SQ_OX, SQ_OY, SQ_W, SQ_H)
    st = P['statue_big']
    top_k = DAIS_TOP + 0.06
    fx = (52.0 - top_k - SQ_OX) * A; fy = (40.85 - top_k - SQ_OY) * A
    small = np.array(st.resize((int(st.width * 0.72), int(st.height * 0.72)), Image.LANCZOS)).astype(np.float32)
    sw, sh = small.shape[1], small.shape[0]
    x0, y0 = int(fx - sw / 2), int(fy - sh)
    m = small[..., 3] > 0
    ys, xs = np.nonzero(m)
    ok = (ys + y0 >= 0) & (xs + x0 >= 0) & (ys + y0 < lay.shape[0]) & (xs + x0 < lay.shape[1])
    lay[ys[ok] + y0, xs[ok] + x0, :3] = small[ys[ok], xs[ok], :3]; lay[ys[ok] + y0, xs[ok] + x0, 3] = 255
    foot = sq_foot()
    q = cut_pieces(lay, SQ_OX, SQ_OY, SQ_W, SQ_H, 5, foot, 'square piece')
    Image.fromarray(q).save(os.path.join(OUT, 'props', 'square_tall_layer.png'))
    occupied.update((x, y, 5) for (x, y) in foot)
    for (x, y) in [(47, 35), (56, 35), (47, 44), (56, 44)]:
        place('violet brazier', P['brazier'], *tilec(x, y), 5, light=(3, LC['violet']), anim=True); occupied.add((x, y, 5))
    # wall lanterns on the tall cloister arc (warm pools on the flags below)
    for (x, y) in [(43, 34), (47, 32), (57, 32), (61, 34), (42, 40)]:
        if sq_in(x, y) and (x, y, 5) not in occupied:
            place('wall lantern', P['wall_lantern'], *tilec(x, y, 0, -4), 5, solid=False, light=(2, LC['amber']), anim=True, shadow=False); occupied.add((x, y, 5))
    for (x, y) in [(60, 36), (60, 44)]:
        if sq_in(x, y): street_lamp(x, y, 5); occupied.add((x, y, 5))
    for (x, y) in [(45, 33), (59, 33)]:
        if sq_in(x, y): place('banner', P['banner'], *tilec(x, y), 5); occupied.add((x, y, 5))
    for (x, y, k) in [(50, 45, 'candles'), (53, 45, 'candles'), (46, 39, 'incense'), (57, 41, 'incense'), (51, 34, 'candles')]:
        place(k, P[k], *tilec(x, y), 5, light=(2, LC['amber']) if k == 'candles' else None, anim=(k == 'candles')); occupied.add((x, y, 5))
    for bx in (44, 60):
        if sq_in(bx, 35): place('bench', P['bench'], (bx - XMIN + 1) * T, (35 - YMIN + 1) * T - 6, 5, block=[(bx - 1, 35)]); occupied.update({(bx, 35, 5), (bx - 1, 35, 5)})
    for (x, y, k, blk) in [(46, 46, 'cart', [(45, 46)]), (58, 46, 'crates', []), (59, 46, 'barrel', []), (48, 46, 'sack', []), (57, 46, 'basin', []), (43, 44, 'rain_barrel', [])]:
        if sq_in(x, y): place(k, P[k], *tilec(x, y), 5, block=blk); occupied.add((x, y, 5)); occupied.update((bx, by, 5) for bx, by in blk)
def monument():
    """stepped obsidian base (3 tiers) with the generated Lord Death statue standing on it (RGBA PIL, foot = base front)"""
    st = P['statue_big']
    W_, tiers = 4 * T, [(4 * T, 40), (3 * T + 8, 34), (2 * T + 20, 30)]
    base_h = sum(t[1] for t in tiers) + 18
    Hh = base_h + st.height - 22
    im = np.zeros((Hh // 2, W_ // 2, 4), np.float32)
    y = Hh // 2
    for k, (tw, th) in enumerate(tiers):
        aw, ah = tw // 2, th // 2; x0 = (W_ // 2 - aw) // 2
        top = 10                                                          # tread depth (top surface)
        im[y - ah:y, x0:x0 + aw, :3] = lerp(R['violet'][0], R['stone'][0], 0.4) * 1.0; im[y - ah:y, x0:x0 + aw, 3] = 255   # riser
        im[y - ah:y - ah + 1, x0:x0 + aw, :3] = OUTL
        im[y - ah - top:y - ah, x0:x0 + aw, :3] = lerp(R['violet'][3], R['stone'][3], 0.55); im[y - ah - top:y - ah, x0:x0 + aw, 3] = 255  # tread
        im[y - ah - top, x0:x0 + aw, :3] = np.minimum(lerp(R['violet'][3], R['stone'][3], 0.5) * 1.2, 255)
        im[y - ah - top:y, x0, :3] = OUTL; im[y - ah - top:y, x0 + aw - 1, :3] = OUTL
        for xx in range(x0 + 6, x0 + aw - 3, 9): im[y - ah + 2:y - 1, xx, :3] *= 0.7       # block joints
        if k == 0:
            for xx in range(x0 + 10, x0 + aw - 6, 24):                                     # bone skull reliefs on the lowest step
                im[y - ah + 4:y - ah + 9, xx:xx + 6, :3] = R['bone'][1]; im[y - ah + 5:y - ah + 7, xx + 1, :3] = OUTL; im[y - ah + 5:y - ah + 7, xx + 4, :3] = OUTL
        y = y - ah - top + 3
    base = Image.fromarray(quant_rgba_art(im), 'RGBA')
    c = Image.new('RGBA', base.size); c.alpha_composite(base)
    c.alpha_composite(st, (c.width // 2 - st.width // 2, max(0, (y - 2) * 2 - st.height + 10)))
    return c
def planter_item():
    """a low stone planter box with a clipped hedge: the ring wall of the square (1 tile, solid, waist-high)"""
    a = np.zeros((A, A, 4), np.float32)
    a[14:30, 0:32, :3] = lerp(R['stone'][2], R['stone'][3], 0.5); a[14:30, 0:32, 3] = 255
    stones(a[..., :3], 0, 18, 32, 30, 7, ('stone', 2, 4), 6); a[29:31, 0:32, :3] = OUTL; a[29:31, 0:32, 3] = 255
    a[14:18, 0:32, :3] = lerp(R['stone'][3], R['stone'][4], 0.6)
    hed = vnoise(16, 32, 3, 12)[..., None]
    a[2:16, 0:32, :3] = lerp(R['moss'][0], R['moss'][2], hed[:14] * 0.9); a[2:16, 0:32, 3] = 255
    a[2, 0:32, 3] = 0; a[3, 0:32, :3] = R['moss'][0]
    for k in range(4, 28, 7): a[5:8, k:k + 2, :3] = lerp(R['violet'][3], R['violet'][4], 0.5)    # nightshade flowers
    return new_item('square planter', [Image.fromarray(quant_rgba_art(a), 'RGBA')], 1, 1, A_(notWalkable=1, notMoveable=1, blockProjectile=0) if False else A_(notWalkable=1, notMoveable=1))
def floor5():
    can = paint_floor(5); CAN[5] = can; paint_faces(can, 5); paint_rims(can, 5); paint_wall_tops(can, 5)
    plaza_build(can)
    for (x, y) in [(28, 37), (36, 42), (68, 37), (76, 42), (21, 37)]:                     # Gate Road lamps on the terrace
        t = nearest(G.WALK[5] & G.band(5, 3.01) & ~G.band(5, 2.01) & ~G.SQUARE, x, y, 3)
        if t: street_lamp(t[0], t[1], 5); occupied.add((t[0], t[1], 5))
    # the square's south edge drops to the Pilgrim Stair: a low hedge of flowers either side
    for (x, y) in [(45, 51), (58, 51)]:
        place('bush', P['bush_flower'], *tilec(x, y), 5); occupied.add((x, y, 5))
    scatter_trees(5, 22, ['fir', 'tree_ash', 'bush', 'bush_flower'], 51, keepout(5))
    rect_shadow(can, G.DEPOT['x0'], G.DEPOT['y0'], G.DEPOT['x1'], G.DEPOT['y1'], 1.0)
    cut_floor(can, 5, 'ground'); del CAN[5]
def floor4():
    can = paint_floor(4); CAN[4] = can; paint_faces(can, 4); paint_rims(can, 4); paint_wall_tops(can, 4)
    # temple interior: polished floor, a violet runner from the door to the altar
    ti = tile_mask_art(G.rect(G.TEMPLE['x0'], G.TEMPLE['x1'], G.TEMPLE['y0'], G.TEMPLE['y1']))
    fl = dark_stone_tex(AH, AW, 46) * 1.18; can[ti] = fl[ti]
    r0, c0 = apos(51, 10); r1, c1 = apos(54, 26)
    can[r0:r1, c0 + 6:c1 - 6] = lerp(R['violet'][2], R['violet'][3], 0.35); can[r0:r1, c0 + 6:c0 + 9] = R['bone'][1] * 0.8; can[r0:r1, c1 - 9:c1 - 6] = R['bone'][1] * 0.8
    for yy in range(r0 + 8, r1, 24): can[yy:yy + 3, c0 + 12:c1 - 12] = R['violet'][1]
    # crypt stair (Later): dark opening in the floor behind an iron grate, back-right corner
    rr, cc = apos(60, 10); can[rr + 4:rr + A, cc + 2:cc + A - 2] = OUTL * 1.2
    for k in range(4): can[rr + 6 + k * 6:rr + 8 + k * 6, cc + 4:cc + A - 4] = R['stone'][1] * (0.9 - 0.15 * k)
    rect_shadow(can, TB['x0'], TB['y0'], TB['x1'], TB['y1'], 1.0)
    build_temple()
    pim2 = Image.fromarray(quant_rgba_art(pillar_img(2)), 'RGBA'); c2 = Image.new('RGBA', (T, 2 * T)); c2.alpha_composite(pim2, (T // 2 - pim2.width // 2, 0))
    lo_col = new_item('nave column', [c2], 1, 2, A_(notWalkable=1, notMoveable=1, blockProjectile=1))
    # interior: healing cots in two rows, violet braziers, altar with candles, banners, incense, basins
    for y in (12, 15, 18, 21):
        place('healing cot', P['cot'], (45 - XMIN) * T + T, (y - YMIN + 1) * T - 6, 4, block=[(44, y), (45, y)])
        place('healing cot', P['cot'], (59 - XMIN) * T + T, (y - YMIN + 1) * T - 6, 4, block=[(59, y), (60, y)])
    for y in (14, 22):                                                                  # nave columns
        for x in (49, 55): put(x, y, 4, lo_col)
    for (x, y) in [(48, 11), (56, 11), (48, 19), (56, 19)]:
        place('violet brazier', P['brazier'], *tilec(x, y), 4, light=(3, LC['violet']), anim=True)
    place('altar', P['altar'], (52 - XMIN) * T + T // 2, (10 - YMIN + 1) * T - 6, 4, block=[(51, 10), (52, 10), (53, 10)], light=(2, LC['amber']))
    for (x, y) in [(50, 10), (54, 10)]: place('incense', P['incense'], *tilec(x, y), 4)
    for (x, y) in [(46, 9), (58, 9), (50, 9), (54, 9)]: place('banner', P['banner'], *tilec(x, y, 0, -20), 4, solid=False, shadow=False)
    for (x, y) in [(43, 24), (61, 24)]: place('basin', P['basin'], *tilec(x, y), 4)
    for (x, y) in [(43, 10), (61, 14), (43, 16)]: place('candles', P['candles'], *tilec(x, y), 4, light=(2, LC['amber']), anim=True)
    grate = np.zeros((A, A, 4), np.float32)
    for k in range(3, A, 6): grate[2:A - 2, k:k + 2, :3] = R['leather'][1]; grate[2:A - 2, k:k + 2, 3] = 255
    grate[2:4, :, :3] = R['leather'][2]; grate[2:4, :, 3] = 255
    put(60, 10, 4, new_item('crypt grate (locked)', [Image.fromarray(quant_rgba_art(grate), 'RGBA')], 1, 1, A_(**SOLID_W)))
    for (x, y) in [(52, 14), (52, 20), (46, 16), (58, 16), (52, 24)]: room_light(x, y, 4, 4, LC['warm'])
    # porch: braziers flanking the door, the doorman's bell, firs on the precinct
    for (x, y) in [(50, 27), (54, 27)]:
        place('violet brazier', P['brazier'], *tilec(x, y), 4, light=(3, LC['violet']), anim=True)
    place('bell', P['bell'], *tilec(58, 28), 4, block=[(58, 28), (57, 28)])
    for (x, y, k) in [(36, 14, 'fir'), (67, 14, 'fir'), (38, 22, 'fir'), (66, 22, 'fir'), (40, 9, 'bush'), (64, 9, 'bush')]:
        if G.at(G.WALK[4], x, y): tree(x, y, 4, k)
    for (x, y) in [(41, 27), (63, 27)]:
        if G.at(G.WALK[4], x, y): street_lamp(x, y, 4, 'violet')
    cut_floor(can, 4, 'ground'); del CAN[4]
floor7(); floor6(); floor5(); build_depot(); floor4()

# ======================================================================== creatures: Strider (v4 sheets) + the monk
def shift_cells(img, n_rows, n_cols, dx):
    out = Image.new('RGBA', img.size)
    for r in range(n_rows):
        for c in range(n_cols):
            cell = img.crop((c * 128, r * 128, c * 128 + 128, r * 128 + 128)); o = Image.new('RGBA', (128, 128))
            if dx >= 0: o.alpha_composite(cell, (dx, 0))
            out.paste(o, (c * 128, r * 128))
    return out
def outfit_from_sheet(path, dx=32):
    sh = shift_cells(Image.open(path).convert('RGBA'), 4, 8, dx)
    t = F.Thing(w=2, h=2, phases=9, px=4, attrs={})
    for d in range(4):
        t.set(sh.crop((1 * 128, d * 128, 2 * 128, d * 128 + 128)), phase=0, x=d)
        for f in range(8): t.set(sh.crop((f * 128, d * 128, f * 128 + 128, d * 128 + 128)), phase=f + 1, x=d)
    return t
outfits = [outfit_from_sheet(os.path.join(STRIDER, 'strider_walk.png'))]
for nm in ('hammer', 'sword', 'staff'): outfits.append(outfit_from_sheet(os.path.join(STRIDER, 'strider_back_%s.png' % nm)))
monk_t = F.Thing(w=2, h=2, phases=1, px=4, attrs={})
for d, idx in ((0, 3), (1, 2), (2, 0), (3, 1)):                  # N=back, E=faces right, S=front, W=faces left
    im = monk[idx]; c = Image.new('RGBA', (128, 128)); c.alpha_composite(im, (96 - im.width // 2, 124 - im.height)); monk_t.set(c, x=d)
outfits.append(monk_t)
world['npcs'] = [dict(x=50, y=17, z=4, outfit=5, name='Brother Ossian, healer', dir=1), dict(x=55, y=28, z=4, outfit=5, name='Brother Tobin, doorman', dir=2),
                 dict(x=51, y=45, z=5, outfit=5, name='Pilgrim', dir=0), dict(x=45, y=40, z=5, outfit=5, name='Pilgrim', dir=1)]
world['spawn'] = dict(x=52, y=27, z=4)
world['outfits'] = dict(body=1, hammer=2, sword=3, staff=4)
world['ramps'] = [dict(x=x, y=y, z=z, dir=d) for (x, y, z), d in G.RAMPSET.items()]
world['dir'] = 'ao_carlin'; world['map'] = 'carlin'; world['name'] = 'Carlin Phase 1'

# ======================================================================== tour + presets (paths found with the same floorchange rules as the Lua walk)
from collections import deque
DOORS = {(d['x'], d['y'], d['z']): d for d in world['doors']}
def walkable(x, y, z):
    st = tiles.get((x, y, z))
    if not st or not st[0]: return False
    if (x, y, z) in DOORS: return DOORS[(x, y, z)]['enter']
    return not any(items[i - 100].attrs.get('notWalkable') for i in st[1:])
DV = dict(north=(0, -1), east=(1, 0), south=(0, 1), west=(-1, 0))
def resolve(nx, ny, z):
    if (nx, ny, z) in G.RAMPSET:
        v = DV[G.RAMPSET[(nx, ny, z)]]; t = (nx + v[0], ny + v[1], z - 1); return t if walkable(*t) else None
    if (nx, ny, z + 1) in G.RAMPSET:
        v = DV[G.RAMPSET[(nx, ny, z + 1)]]; t = (nx - v[0], ny - v[1], z + 1); return t if walkable(*t) else None
    return (nx, ny, z) if walkable(nx, ny, z) else None
NPC_AT = {(n['x'], n['y'], n['z']) for n in world['npcs']}
def path(a, b):
    prev = {a: None}; q = deque([a])
    while q:
        c = q.popleft()
        if c == b: break
        for dn, (dx, dy) in (('N', (0, -1)), ('E', (1, 0)), ('S', (0, 1)), ('W', (-1, 0))):
            t = resolve(c[0] + dx, c[1] + dy, c[2])
            if t and t not in prev and t not in NPC_AT: prev[t] = (c, dn); q.append(t)
    if b not in prev: raise SystemExit('no path %s -> %s' % (a, b))
    out = []; c = b
    while prev[c]: c0, dn = prev[c]; out.append((dn, c)); c = c0
    return out[::-1]
tour = [['wait', 1400]]; cur = (115, 46, 6)
def go(to, slow=False):
    global cur
    for dn, c in path(cur, to):
        if c in DOORS: tour.extend([['walk', dn], ['wait', 450]])
        tour.append(['walk', dn])
    cur = to
tour.append(['face', 'W']); go((112, 46, 6)); tour.append(['wait', 900])
go((86, 40, 6)); go((62, 40, 5)); go((52, 45, 5)); tour += [['face', 'N'], ['wait', 1800]]
go((45, 39, 5)); go((52, 34, 5)); go((52, 27, 4)); tour += [['face', 'N'], ['wait', 600]]
go((52, 19, 4)); tour += [['face', 'W'], ['wait', 1600], ['face', 'N'], ['wait', 900]]
go((52, 27, 4)); tour += [['face', 'S'], ['phase', 0.5], ['wait', 1600]]
go((52, 34, 5)); tour += [['phase', 1], ['wait', 1200]]; go((52, 45, 5)); tour += [['face', 'N'], ['wait', 2600]]
world['tour'] = tour
world['presets'] = [[114, 46, 6, 'W'], [52, 46, 5, 'N'], [52, 28, 4, 'N'], [52, 20, 4, 'N'], [6, 48, 6, 'W'], [52, 57, 6, 'N'], [80, 40, 5, 'W'], [121, 46, 7, 'W']]
print('tour steps', sum(1 for s in tour if s[0] == 'walk'))
# reachability report: every walkable tile on the main floors reachable from the temple steps?
seen = {(52, 27, 4)}; q = deque(seen)
while q:
    c = q.popleft()
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        t = resolve(c[0] + dx, c[1] + dy, c[2])
        if t and t not in seen: seen.add(t); q.append(t)
allw = {(x, y, z) for (x, y, z) in tiles if walkable(x, y, z)}
unreach = allw - seen
real_un = sorted(t for t in unreach if t not in G.RAMPSET and t not in G.TOPSET)
print('walkable', len(allw), 'reachable from temple', len(seen & allw), 'unreachable (not ramps)', len(real_un), real_un[:40])
world['reach'] = dict(walkable=len(allw), reachable=len(seen & allw))

# ======================================================================== write client data
bank = F.SpriteBank()
D = os.path.join(OUT, 'things'); os.makedirs(D, exist_ok=True)
F.write_dat(os.path.join(D, 'Ao.dat'), items, outfits, bank)
bank.write_cwm(os.path.join(D, 'Ao.cwm'))
F.write_otb(os.path.join(D, 'items.otb'), len(items), groups, attrs=[t.attrs for t in items])
with open(os.path.join(D, 'items.xml'), 'w') as f:                # names + TFS floorchange so editors / servers follow the ramps
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<items>\n')
    for sid in sorted(names):
        nm = names[sid].replace('"', "'")
        if sid in FLOORCHANGE: f.write('\t<item id="%d" name="%s">\n\t\t<attribute key="floorchange" value="%s" />\n\t</item>\n' % (sid, nm, FLOORCHANGE[sid]))
        else: f.write('\t<item id="%d" name="%s" />\n' % (sid, nm))
    f.write('</items>\n')
absd = {(G.X0 + x, G.Y0 + y, z): st for (x, y, z), st in tiles.items()}
F.write_otbm(os.path.join(D, 'carlin.otbm'), G.X0 + G.XMAX + 8, G.Y0 + G.YMAX + 8, absd, desc='Ao: Shades of Death - Carlin Phase 1')
world.update(items=len(items), sprites=len(bank.pngs), lights=len(lights_dbg), tiles=len(tiles))
json.dump(world, open(os.path.join(D, 'world.json'), 'w'), indent=1)
json.dump({k: list(v) for k, v in sizes.items()}, open(os.path.join(OUT, 'prop_sizes.json'), 'w'), indent=1)
print('items', len(items), 'sprites', len(bank.pngs), 'tiles', len(tiles), 'lights', len(lights_dbg))
def lua(v):
    if isinstance(v, dict): return '{' + ', '.join('%s = %s' % (k, lua(x)) for k, x in v.items()) + '}'
    if isinstance(v, (list, tuple)): return '{' + ', '.join(lua(x) for x in v) + '}'
    if isinstance(v, bool): return 'true' if v else 'false'
    if isinstance(v, str): return '"%s"' % v
    return str(v)
with open(os.path.join(D, 'aoworld_carlin.lua'), 'w') as f:
    f.write('-- generated by tools/ao/carlin1/ao_carlin_p1.py - do not edit\nAO_CARLIN = ' + lua(world) + '\n')
import pickle
pickle.dump(dict(tiles=tiles, walk_items={sid: bool(items[sid - 100].attrs.get('notWalkable')) for sid in range(100, 100 + len(items))},
                 ground={sid: ('ground' in items[sid - 100].attrs) for sid in range(100, 100 + len(items))}), open(os.path.join(OUT, 'tiles.pkl'), 'wb'))

# ======================================================================== flat preview: engine draw order, camera floor cz, hide groups
def preview(cz, x0, y0, w, h, path, hide=(), scale=1.0):
    can = Image.new('RGBA', (w * T, h * T), (0, 0, 0, 255))
    for z in range(7, -1, -1):
        if z < 3: break
        off = (cz - z) * T                      # floors above the camera draw up-left, below draw down-right
        for y in range(y0 - 8, y0 + h + 8):
            for x in range(x0 - 8, x0 + w + 8):
                st = tiles.get((x, y, z))
                if not st: continue
                if z < cz and st[0] and items[st[0] - 100].attrs.get('minimapColor') in hide: continue
                ids = ([st[0]] if st[0] else []) + st[1:]
                ids.sort(key=lambda i: 0 if 'ground' in items[i - 100].attrs else 1 if items[i - 100].attrs.get('onBottom') else 3 if items[i - 100].attrs.get('onTop') else 2)
                for iid in ids:
                    t = items[iid - 100]; im = t.images[(0, 0, 0, 0, 0)]
                    px, py = (x - x0 + 1) * T - im.width - off, (y - y0 + 1) * T - im.height - off
                    if px > w * T or py > h * T or px + im.width < 0 or py + im.height < 0: continue
                    can.alpha_composite(im, (max(0, px), max(0, py)), (max(0, -px), max(0, -py)))
    if scale != 1.0: can = can.resize((int(can.width * scale), int(can.height * scale)), Image.LANCZOS)
    can.convert('RGB').save(os.path.join(OUT, path))
preview(5, 41, 33, 22, 14, 'pv_square.png')
preview(5, 37, 26, 30, 25, 'pv_square_wide.png', scale=0.6)
preview(4, 40, 17, 25, 14, 'pv_temple.png')
preview(5, 36, 2, 32, 34, 'pv_crown.png', scale=0.5)
preview(4, 40, 8, 25, 22, 'pv_temple_open.png', hide=(GRP['temple'],))
preview(6, 98, 38, 22, 14, 'pv_eastgate.png')
preview(6, -4, 40, 30, 14, 'pv_west.png')
preview(6, -18, -10, 146, 96, 'pv_all.png', scale=0.125)
