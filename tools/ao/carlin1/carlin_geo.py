"""Carlin Phase 1 geometry: plan v2 coordinates (1 unit = 1 tile) -> per-floor masks.
Floors: z7 = L0 lowland + the Hollow, z6 = L1 town plateau, z5 = L2 terrace (square) + wall walk, z4 = L3 crown + gate towers,
z3 = temple roof. Physical tile = plan tile (the 1-2 tile screen shift of higher floors is accepted)."""
import numpy as np, cv2
XMIN, XMAX, YMIN, YMAX = -22, 128, -12, 86
W, H = XMAX - XMIN, YMAX - YMIN
X0, Y0 = 1000, 1000
YY, XX = np.mgrid[YMIN:YMAX, XMIN:XMAX]
def M(): return np.zeros((H, W), bool)
def rect(x0, x1, y0, y1): return (XX >= x0) & (XX <= x1) & (YY >= y0) & (YY <= y1)
def ell(cx, cy, rx, ry): return ((XX + 0.5 - cx) / rx) ** 2 + ((YY + 0.5 - cy) / ry) ** 2 <= 1
def disk(cx, cy, r): return (XX + 0.5 - cx) ** 2 + (YY + 0.5 - cy) ** 2 <= r * r
def shift(m, dx, dy):
    """out[p] = m[p + (dx, dy)]"""
    o = np.zeros_like(m); h, w = m.shape
    ys, yd = (slice(dy, h), slice(0, h - dy)) if dy >= 0 else (slice(0, h + dy), slice(-dy, h))
    xs, xd = (slice(dx, w), slice(0, w - dx)) if dx >= 0 else (slice(0, w + dx), slice(-dx, w))
    o[yd, xd] = m[ys, xs]; return o
def poly(pts):
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [np.array([(x - XMIN, y - YMIN) for x, y in pts], np.int32)], 1); return m.astype(bool)
def segdist(pts, closed=False):
    """distance (tiles) from each tile centre to a polyline"""
    P = list(pts) + ([pts[0]] if closed else [])
    cx, cy = XX + 0.5, YY + 0.5; d = np.full((H, W), 1e9)
    for (ax, ay), (bx, by) in zip(P, P[1:]):
        vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy or 1e-9
        t = np.clip(((cx - ax) * vx + (cy - ay) * vy) / L2, 0, 1)
        d = np.minimum(d, np.hypot(cx - ax - t * vx, cy - ay - t * vy))
    return d
def at(m, x, y): return bool(m[y - YMIN, x - XMIN]) if (XMIN <= x < XMAX and YMIN <= y < YMAX) else False
def tiles_of(m):
    ys, xs = np.nonzero(m); return list(zip((xs + XMIN).tolist(), (ys + YMIN).tolist()))

WALL = [(2, 52), (0, 36), (6, 20), (18, 8), (34, 0), (52, -4), (70, -2), (86, 4), (100, 16), (108, 32), (110, 46),
        (106, 62), (98, 74), (84, 80), (60, 82), (40, 80), (20, 74), (8, 64)]
INSIDE = poly(WALL)
# ---------------------------------------------------------------- terrain
L1 = ell(54, 26, 66, 44)
S6 = (L1 & (XX >= -3)) | rect(-22, -15, 20, 72)          # plateau + the far (graveyard) bank of the Hollow
S6 |= rect(106, 116, 36, 57)                              # shoulder outside the East gate
S6 &= ~(rect(117, 200, -99, 999))
HOLLOW = rect(-14, -4, YMIN, YMAX)                         # the ravine (z7, dark rock + stream)
S5 = ell(52, 30, 38, 20)
S5 &= ~(rect(19, 29, 44, 99))                             # flat south edge at the west ramp
S5 |= rect(20, 27, 36, 43)                                # west ramp landing
S5 &= ~(rect(85, 99, 35, 44))                             # east edge clipped for the west-facing ramp column x = 84
S5 |= rect(47, 57, 40, 51)                                # Pilgrim Stair landing (south)
S5 |= rect(76, 84, 35, 42)                                # east ramp landing
S4 = (ell(52, 17, 21, 12) | rect(40, 64, 5, 28)) & (YY >= 4)
S4 |= rect(49, 54, 20, 29)                                # temple stair
S5 |= S4
# ---------------------------------------------------------------- walls (wall walk on the floor above the ground)
wd = segdist(WALL, closed=True)
WALLBAND = (wd <= 1.25) & S6 & ~HOLLOW
GATES = dict(W=dict(rows=(46, 50), cols=None, open=False), E=dict(rows=(44, 48), cols=None, open=True),
             N=dict(rows=None, cols=(65, 69), open=False))
def gate_mask(k):
    g = GATES[k]
    if k == 'W': return WALLBAND & rect(-3, 4, *g['rows'])
    if k == 'E': return WALLBAND & rect(106, 113, *g['rows'])
    return WALLBAND & rect(g['cols'][0], g['cols'][1], -8, 2)
GATE = {k: gate_mask(k) for k in GATES}
ARCH = GATE['W'] | GATE['E'] | GATE['N']                   # wall walk over the gap: a roof group that fades under it
W5 = WALLBAND.copy()                                     # wall top floor z5 (incl. arches)
TOWERS = []
for k, (tx, ty) in dict(W1=(1, 42), W2=(2, 53), E1=(109, 40), E2=(109, 51), N1=(63, -3), N2=(71, -2)).items():
    TOWERS.append((k, tx, ty))
W4 = M()
for k, tx, ty in TOWERS: W4 |= rect(tx - 1, tx + 1, ty - 1, ty + 1)
W5 |= W4
UP = {6: S6, 5: S5 | W5, 4: S4 | W4}                      # solid ground on each floor (terrain + wall tops)

# ---------------------------------------------------------------- roads (centre lines; band = road 4 + sidewalks 1 each)
ROADS = {
    6: [[(-3.0, 48.0), (24.0, 48.0), (24.0, 44.0)],                     # West gate -> west ramp foot
        [(84.6, 40.0), (92.0, 41.5), (100.0, 44.5), (106.0, 46.0), (117.0, 46.0)],   # east ramp foot -> East gate -> shoulder
        [(52.0, 52.0), (52.0, 61.5)]],                                    # Pilgrim Stair lower flight
    5: [[(24.0, 43.9), (24.0, 40.0), (84.6, 40.0)],                       # Gate Road on the terrace (through the square)
        [(52.0, 40.0), (52.0, 51.9)], [(52.0, 29.5), (52.0, 40.0)]],
    7: [[(117.0, 46.0), (127.0, 46.0)]],
}
def band(z, half):
    d = np.full((H, W), 1e9)
    for pl in ROADS.get(z, []): d = np.minimum(d, segdist(pl))
    return d <= half
SQUARE = rect(38, 66, 29, 50)        # v2 square: an enclosed room (cloisters N/W, parapets E/S)
SQ_INNER = disk(52, 40, 3.2)
# ---------------------------------------------------------------- ramps: (x, y, z_of_ramp_item, dir)  dir = the way you climb
RAMPS = [(x, 43, 6, 'north') for x in range(22, 26)] + [(84, y, 6, 'west') for y in range(38, 42)] + \
        [(x, 51, 6, 'north') for x in range(50, 54)] + [(x, 29, 5, 'north') for x in range(50, 54)] + \
        [(116, y, 7, 'west') for y in range(44, 48)]
CHEEKS = [(21, 43, 6), (26, 43, 6), (84, 37, 6), (84, 42, 6), (49, 51, 6), (54, 51, 6), (49, 29, 5), (54, 29, 5), (116, 43, 7), (116, 48, 7)]
def ramp_top(x, y, z, d):
    """the tile on the floor above that sends you back down (TFS: floorchange down at the same x, y)"""
    return (x, y, z - 1)
def ramp_dest(x, y, z, d):
    dx, dy = dict(north=(0, -1), south=(0, 1), east=(1, 0), west=(-1, 0))[d]
    return (x + dx, y + dy, z - 1)
# ---------------------------------------------------------------- buildings
TEMPLE = dict(id='temple', x0=42, x1=62, y0=8, y1=26, z=4, door=52, enter=True)
DEPOT = dict(id='depot', x0=25, x1=35, y0=25, y1=33, z=5, door=30, enter=False)   # plan 28-39: moved 3 W so its roof clears the crown
PILLARS = [44, 48, 56, 60]
# empty plots (rope + stakes) - plan v2 footprints, Phase 2+ (number, name, x0, y0, x1, y1)
PLOTS = [(5, 'Smithy', 16, 31, 25, 38), (6, "Akilliz's Potions & Ale", 28, 45, 38, 53), (7, 'Barracks', 7, 48, 16, 56),
         (8, 'Training yard', 18, 48, 26, 55), (9, 'Guard post', 99, 34, 106, 40), (13, 'Market', 56, 50, 66, 56),
         (15, "Cooper's", 78, 47, 85, 53), (16, 'Inn', 94, 48, 103, 55), (17, "Magistrate's", 72, 8, 84, 20),
         (14, 'Butcher', 44, 59, 50, 64), ('M1', 'Terrace house', 64, 44, 70, 49), ('M2', 'Terrace house', 71, 44, 77, 49),
         ('M3', 'Terrace house', 86, 46, 92, 51), ('R1', 'Villa', 29, 6, 40, 17), ('R2', 'Villa', 86, 13, 96, 23),
         ('W1', 'Wallside house', 9, 58, 13, 62), ('W2', 'Wallside house', 15, 63, 19, 67), ('M4', 'Terrace house', 62, 61, 68, 66)]

# ---------------------------------------------------------------- derived per-floor masks
FLOORS = [7, 6, 5, 4]
COVER = {z: M() for z in range(3, 8)}
for z in range(4, 8):
    for zu in range(4, z):
        COVER[z] |= shift(UP[zu] & ~ARCH, z - zu, z - zu)
FACE = {z: (UP[z - 1] & ~COVER[z] & ~ARCH) if (z - 1) in UP else M() for z in range(4, 8)}
ARCHFACE = ARCH & ~shift(UP[5], 1, 1)            # visible inner face of each gate arch (z6): a passage, not a wall
VIEW7 = cv2.dilate(S6.astype(np.uint8), np.ones((25, 25), np.uint8)).astype(bool) & ~S6
G = {7: (VIEW7 | HOLLOW | FACE[7]) & ~COVER[7], 6: S6 & ~COVER[6], 5: UP[5] & ~COVER[5], 4: UP[4] & ~COVER[4]}
RAMPSET = {(x, y, z): d for x, y, z, d in RAMPS}
TOPSET = {(x, y, z - 1): d for x, y, z, d in RAMPS}
def bld_mask(b, solid_only=False):
    return rect(b['x0'], b['x1'], b['y0'], b['y1'])
WALK = {}
WALK[7] = G[7] & rect(117, 123, 41, 51)
WALK[6] = G[6] & ~FACE[6] & ((INSIDE & ~WALLBAND) | (GATE['E'] & band(6, 2.01)))
WALK[6] |= G[6] & ~FACE[6] & rect(106, 116, 36, 57) & ~WALLBAND & ~INSIDE
WALK[5] = G[5] & ~FACE[5] & S5 & ~(S4) & ~bld_mask(DEPOT)
WALK[4] = G[4] & S4 & ~bld_mask(TEMPLE)
for (x, y, z), d in RAMPSET.items():
    WALK[z][y - YMIN, x - XMIN] = True
for (x, y, z) in CHEEKS:
    WALK[z][y - YMIN, x - XMIN] = False
for (x, y, z), d in TOPSET.items():
    WALK[z][y - YMIN, x - XMIN] = True
# temple interior (walkable floor inside the shell), door tile
TEMPLE_IN = rect(TEMPLE['x0'] + 1, TEMPLE['x1'] - 1, TEMPLE['y0'] + 1, TEMPLE['y1'] - 1)
