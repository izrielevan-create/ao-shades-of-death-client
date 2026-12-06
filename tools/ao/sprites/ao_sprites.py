#!/usr/bin/env python3
"""Ao sprite pipeline: AI video clips -> pixel-art sprite sheets (4 directions, N/E/S + mirrored W).

Recipe idea (draw angles -> animate with a video model -> loop/pixelate/mirror locally) follows the public
Scenario "Iso Cycles" write-up (scenario-labs/skills, MIT). This file is our own code, written for Ao.

Subcommands
  keyprep   still.jpg out.png          flatten the still's background to exact #FF00FF (input for Grok Imagine)
  palette   --stills S N E ...         build ONE fixed palette for the hero from the master stills
  build     --clips DIR --out DIR      key -> loop search -> register -> pixelate -> palette -> outline -> sheet
  preview   --out DIR                  walking-on-the-starter-map MP4/GIF and a 4-facing GIF
  fakeclips --out DIR                  make crude test "videos" from the stills (no video model needed)

Clips are named  <hero>_<dir>_<cycle>.mp4  (dir = S, N or E; W is E mirrored unless <hero>_W_<cycle>.mp4 exists).
Everything runs locally with numpy + Pillow + ffmpeg. No network, no paid credits.
"""
import argparse, json, math, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

CELL = 64                     # sprite cell edge (OTClient 64x64 sprite type)
FRAMES = 8                    # frames per loop
HEIGHT = 58                   # figure height inside the cell (room for 1px outline + 2px margin)
NCOLORS = 38
SS = 4                        # supersample: build the cell at SSx, snap to palette, then vote down to 1x
ACCENT = 0.1                  # how much brighter/saturated palette colors win a block vote (keeps thin gold + rune lines)
SAT, CON, SHARP = 1.05, 1.1, 0.8
FLAT, CLAHE, RIM = 10, 1.0, 1     # texture flattening (mean-shift strength), local contrast (CLAHE clip), rim light (0/1)
OUTLINE = (12, 9, 16)         # near-black, not pure black
# loop-period search windows in SECONDS (video fps varies by model)
PERIOD_S = {"walk": (0.45, 1.5), "run": (0.3, 1.0), "idle": (1.0, 2.8), "attack": (0.5, 2.0)}
# bright identity colors that median-cut tends to lose: always keep them in the palette
PINNED = [(12, 9, 16), (96, 255, 80), (190, 255, 150), (60, 150, 50), (236, 200, 110), (120, 84, 40)]
# Hand-built material ramps for the Strider (dark steel, gold trim, bronze/leather, skin, hair, bone, rune green).
# Hand ramps beat k-means for pixel art: every shade has a job, so shapes read as materials instead of mud.
# (name, weight in the block vote: thin trim and runes get >1 so they survive the downscale, colors dark -> light)
STRIDER_RAMPS = [
    ("outline", 1.0, [(12, 9, 16)]),
    ("steel", 1.0, [(20, 21, 27), (33, 34, 43), (48, 50, 62), (68, 71, 86), (94, 98, 114), (132, 136, 150)]),
    ("gold", 1.5, [(74, 48, 20), (118, 80, 30), (166, 118, 42), (212, 166, 66), (244, 210, 126)]),
    ("leather", 0.8, [(40, 26, 18), (66, 44, 28), (98, 68, 42)]),
    ("skin", 1.45, [(96, 58, 42), (146, 92, 64), (192, 130, 94)]),
    ("hair", 1.4, [(36, 24, 18), (64, 42, 26)]),
    ("bone", 1.3, [(142, 130, 104), (196, 184, 152), (234, 224, 194)]),
    ("rune", 1.8, [(18, 72, 32), (42, 144, 52), (98, 232, 82), (196, 255, 156)]),
]
DIR_OTC = ["N", "E", "S", "W"]    # OTClient xPattern order: North=0, East=1, South=2, West=3


# ---------------------------------------------------------------- video / keying
def read_video(path, max_side=1024):
    """Frames as uint8 RGB (T,H,W,3) scaled so the long side is <= max_side, plus fps."""
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h = int(p[0]), int(p[1]); n, _, d = p[2].partition("/"); fps = float(n) / float(d or 1)
    s = min(1.0, max_side / max(w, h)); ow, oh = int(round(w * s / 2) * 2), int(round(h * s / 2) * 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={ow}:{oh}:flags=lanczos",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, oh, ow, 3), fps


def key_rgba(rgb, bg=None):
    """Magenta-key one RGB frame -> RGBA (hard-ish alpha, despilled). bg = key color, else border median."""
    f = rgb.astype(np.float32)
    if bg is None:
        b = np.concatenate([f[:6].reshape(-1, 3), f[-6:].reshape(-1, 3), f[:, :6].reshape(-1, 3), f[:, -6:].reshape(-1, 3)])
        bg = np.median(b, 0)
    mbg = max(40.0, min(bg[0], bg[2]) - bg[1])                    # how "magenta" the background is
    m = np.minimum(f[..., 0], f[..., 2]) - f[..., 1]              # magentaness: high only for pink/purple/magenta
    a = np.clip((0.62 * mbg - m) / (0.30 * mbg), 0, 1)           # 1 = character, 0 = background (incl. purple ground shadow)
    # despill: pull red and blue down toward green where magenta bleeds into edge pixels
    spill = np.clip(m, 0, None) * (a < 0.999) * 0.9 + np.clip(m, 0, None) * 0.35 * (a >= 0.999) * (m > 20)
    out = f.copy(); out[..., 0] -= np.minimum(spill, out[..., 0]); out[..., 2] -= np.minimum(spill, out[..., 2])
    rgba = np.dstack([np.clip(out, 0, 255), a * 255]).astype(np.uint8)
    return rgba


def clean_alpha(rgba, min_rel=0.02):
    """Drop dust: connected blobs under 2% of the biggest blob (keeps a detached chain ball, kills specks)."""
    import cv2
    a = (rgba[..., 3] > 127).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(a, connectivity=8)
    if n > 2:
        sizes = stats[1:, cv2.CC_STAT_AREA]
        keep = np.zeros(n, bool); keep[1:] = sizes >= sizes.max() * min_rel
        rgba = rgba.copy(); rgba[..., 3] = np.where(keep[lab], rgba[..., 3], 0)
    return rgba


def bbox(rgba, thr=127):
    ys, xs = np.where(rgba[..., 3] > thr)
    if len(ys) == 0:
        return None
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


# ---------------------------------------------------------------- loop search
def signature(rgba_frames, box, side=48):
    x0, y0, x1, y1 = box
    sigs = []
    for fr in rgba_frames:
        im = Image.fromarray(fr[y0:y1, x0:x1]).convert("RGBa").resize((side, side), Image.BOX).convert("RGBA")
        bgc = Image.new("RGBA", im.size, (128, 128, 128, 255)); bgc.alpha_composite(im)
        sigs.append(np.asarray(bgc.convert("L"), np.float32))
    return np.stack(sigs)


def find_loop(sig, fps, cycle, tol=1.12):
    """Best (start, period): smallest seam relative to the motion inside the window.
    Multiples of the true period score just as well, so among candidates within `tol` of the best score we take the
    SHORTEST period (a half gait cycle swaps the legs, so it scores clearly worse and is not in the pool)."""
    lo, hi = PERIOD_S[cycle]; pmin, pmax = max(4, int(lo * fps)), max(5, int(hi * fps))
    step = np.abs(np.diff(sig, axis=0)).mean((1, 2))             # frame-to-frame motion
    cands = []
    skip = int(0.35 * fps)                                       # clips ramp in: the model starts from a standing pose
    ref = float(np.percentile(step, 70))                        # a loop must move like the clip's real walking, not like its ramp-in
    for p in range(pmin, min(pmax, len(sig) - 2 - skip) + 1):
        for s in range(skip, len(sig) - p):
            motion = max(step[s:s + p].mean(), 1e-3)
            if motion < 0.6 * ref:
                continue
            seam = np.abs(sig[s + p] - sig[s]).mean()
            cands.append((seam / motion, s, p, float(seam), float(motion)))
    if not cands:
        raise SystemExit("no loop window with real motion found: the clip may be static or too short")
    best = min(c[0] for c in cands)
    pool = [c for c in cands if c[0] <= best * tol + 0.02]
    return min(pool, key=lambda c: (c[2], c[0]))


# ---------------------------------------------------------------- pixelate
def premult_resize(rgba_img, size, flt=Image.BOX):
    return rgba_img.convert("RGBa").resize(size, flt).convert("RGBA")


def boost(img, sat=SAT, contrast=CON, sharp=SHARP):
    rgb = img.convert("RGB")
    rgb = ImageEnhance.Color(rgb).enhance(sat); rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    if sharp:
        rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.0, percent=int(sharp * 100), threshold=2))
    out = rgb.convert("RGBA"); out.putalpha(img.getchannel("A")); return out


_LAB_CACHE = {}
PAL_W = None
DENOISE = 1                    # 0: drop pixels with no same-colored 4-neighbour; 1: also drop dead-end specks


def to_lab(rgb_u8):
    import cv2
    return cv2.cvtColor(np.ascontiguousarray(rgb_u8.reshape(-1, 1, 3)).astype(np.uint8), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)


def palette_index(rgb, pal):
    key = pal.tobytes()
    if key not in _LAB_CACHE:
        _LAB_CACHE[key] = to_lab(pal)
    d = ((to_lab(rgb)[:, None, :] - _LAB_CACHE[key][None]) ** 2 * np.array([1.0, 0.8, 0.8], np.float32)).sum(-1)
    return d.argmin(1).reshape(rgb.shape[:2])


def vote_down(rgba, pal, k=None, accent=None):
    """Snap at k-times resolution, then each output pixel takes the palette color most of its k*k block voted for
    (accent colors get a bonus so thin gold trim and green runes survive). Crisp, no averaged mud."""
    k = SS if k is None else k; accent = ACCENT if accent is None else accent
    a = np.asarray(rgba); H, W = a.shape[0] // k, a.shape[1] // k; a = a[:H * k, :W * k]
    op = a[..., 3] >= 128; idx = palette_index(a[..., :3], pal); n = len(pal)
    pf = pal.astype(np.float32); w = 1 + accent * ((pf.max(1) - pf.min(1)) / (pf.max(1) + 1)) * (0.4 + pf.mean(1) / 255)
    if PAL_W is not None and len(PAL_W) == len(pal): w = PAL_W
    counts = np.zeros((H, W, n), np.float32)
    for c in range(n):
        counts[..., c] = ((idx == c) & op).reshape(H, k, W, k).sum((1, 3)) * w[c]
    solid = op.reshape(H, k, W, k).mean((1, 3)) >= 0.5
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = pal[counts.argmax(-1)]; out[..., 3] = np.where(solid, 255, 0); out[~solid] = 0
    return Image.fromarray(denoise(out))


def denoise(a):
    """Pixels with no same-colored 4-neighbour are noise: give them the neighbours' majority color."""
    a = a.copy(); h, w = a.shape[:2]
    pad = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge")
    nb = [pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]]
    same = sum((n == a).all(-1).astype(int) for n in nb)
    lone = (a[..., 3] > 0) & (same <= DENOISE)
    for y, x in zip(*np.where(lone)):
        cands = [tuple(n[y, x]) for n in nb if n[y, x, 3] > 0]
        if cands:
            a[y, x] = max(set(cands), key=cands.count)
    return a


def enhance(img, flat=None, clahe=None):
    """Work on the full-resolution crop before it is shrunk: flatten fine armor texture (mean-shift keeps edges, drops the
    crackle that turns into orange speckle) and lift local contrast so dark plates and heads keep their shapes."""
    import cv2
    flat = FLAT if flat is None else flat; clahe = CLAHE if clahe is None else clahe
    a = np.asarray(img).copy()
    rgb = np.ascontiguousarray(a[..., :3]); mask = a[..., 3] >= 128
    if flat:
        bg = rgb.copy(); bg[~mask] = rgb[mask].mean(0).astype(np.uint8) if mask.any() else 0
        rgb = cv2.pyrMeanShiftFiltering(bg, sp=flat, sr=flat * 2.2)
    if clahe:
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        lab[..., 0] = cv2.createCLAHE(clipLimit=clahe, tileGridSize=(6, 6)).apply(lab[..., 0])
        rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
    a[..., :3] = rgb
    return Image.fromarray(a)


def rim_light(img, pal, amount=38):
    """1px highlight on the top/left silhouette edge (light from upper left): re-reads head and shoulders on dark armor."""
    a = np.asarray(img).copy(); op = a[..., 3] > 0
    up = np.zeros_like(op); up[1:] = ~op[:-1]; left = np.zeros_like(op); left[:, 1:] = ~op[:, :-1]
    edge = op & (up | left)
    rgb = a[..., :3].astype(np.int16); lit = np.clip(rgb + np.array([amount, amount * 0.9, amount * 0.6]), 0, 255).astype(np.uint8)
    idx = palette_index(lit, pal); a[edge, :3] = pal[idx][edge]
    return Image.fromarray(a)


def to_cell(frame_rgba, box, scale, cell, height, pal, sat=SAT, con=CON, sharp=SHARP):
    """Crop with the clip's shared box, area-average to SSx the sprite grid, vote down to the sprite grid."""
    x0, y0, x1, y1 = box
    crop = Image.fromarray(frame_rgba).crop((int(x0), int(y0), int(x1), int(y1)))
    size = (max(1, round(crop.width * scale * SS)), max(1, round(crop.height * scale * SS)))
    crop = enhance(crop)
    sm = boost(premult_resize(crop, size), sat, con, sharp)
    big = Image.new("RGBA", (cell * SS, cell * SS), (0, 0, 0, 0))
    big.alpha_composite(sm, ((cell * SS - sm.width) // 2, cell * SS - 2 * SS - sm.height))
    return vote_down(big, pal)


def add_outline(img, color=OUTLINE):
    a = np.asarray(img).copy(); op = a[..., 3] > 0
    grown = op.copy()
    grown[1:] |= op[:-1]; grown[:-1] |= op[1:]; grown[:, 1:] |= op[:, :-1]; grown[:, :-1] |= op[:, 1:]
    ring = grown & ~op
    a[ring] = (*color, 255)
    return Image.fromarray(a)


def despeckle(img):
    """Remove lone single pixels (isolated alpha specks) that the keyer leaves."""
    a = np.asarray(img).copy(); op = a[..., 3] > 0
    n = np.zeros(op.shape, int)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        n += np.roll(np.roll(op, dy, 0), dx, 1)
    a[op & (n == 0)] = 0
    return Image.fromarray(a)


# ---------------------------------------------------------------- palette
def figure_from_still(path, height=HEIGHT, k=None):
    k = SS if k is None else k
    rgb = np.asarray(Image.open(path).convert("RGB"))
    rgba = clean_alpha(key_rgba(rgb)); box = bbox(rgba)
    crop = Image.fromarray(rgba).crop(box)
    scale = height * k / crop.height
    return boost(premult_resize(enhance(crop), (round(crop.width * scale), height * k)))


def build_palette(stills, n=NCOLORS, height=HEIGHT, pinned=PINNED):
    """ONE palette per hero: k-means (Lab) over the master stills at SSx, saturated accents up-weighted,
    plus a few pinned identity colors (outline black, rune greens, gold)."""
    import cv2
    px = []
    for sfile in stills:
        im = np.asarray(figure_from_still(sfile, height)); px.append(im[..., :3][im[..., 3] >= 128])
    px = np.concatenate(px).astype(np.uint8)
    lab = cv2.cvtColor(px[None], cv2.COLOR_RGB2LAB)[0].astype(np.float32)
    chroma = np.hypot(lab[:, 1] - 128, lab[:, 2] - 128)
    dup = np.clip((chroma / 25).astype(int), 1, 4)                    # saturated pixels count up to 4x
    samples = np.repeat(lab, dup, axis=0)
    k = n - len(pinned)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 60, 0.5)
    _, _, centers = cv2.kmeans(samples, k, None, crit, 4, cv2.KMEANS_PP_CENTERS)
    pal = cv2.cvtColor(np.clip(centers, 0, 255).astype(np.uint8)[None], cv2.COLOR_LAB2RGB)[0]
    pal = np.vstack([pal, np.array(pinned, np.uint8)])
    keep = []
    for c in pal:
        if all(np.abs(c.astype(int) - kk.astype(int)).sum() > 14 for kk in keep):
            keep.append(c)
    pal = np.array(keep, np.uint8)
    return pal[np.argsort(pal.astype(int).sum(1))]                      # dark -> light


def load_palette(path):
    global PAL_W
    d = json.loads(Path(path).read_text())
    PAL_W = np.array(d["weights"], np.float32) if "weights" in d else None
    return np.array(d["colors"], np.uint8)


def cmd_ramps(a):
    cols, ws = [], []
    for name, w, ramp in STRIDER_RAMPS:
        for c in ramp:
            cols.append(list(c)); ws.append(w)
    Path(a.out).write_text(json.dumps({"colors": cols, "weights": ws, "outline": list(OUTLINE), "n": len(cols),
                                       "ramps": {n: r for n, _, r in STRIDER_RAMPS}}, indent=1))
    sw = Image.new("RGB", (len(cols) * 16, 16))
    for i, c in enumerate(cols): sw.paste(tuple(c), (i * 16, 0, i * 16 + 16, 16))
    sw.save(Path(a.out).with_suffix(".png")); print(len(cols), "ramp colors ->", a.out)


# ---------------------------------------------------------------- commands
def cmd_keyprep(a):
    rgb = np.asarray(Image.open(a.still).convert("RGB")); rgba = clean_alpha(key_rgba(rgb))
    al = (rgba[..., 3:4] > 127)
    out = np.where(al, rgba[..., :3], np.array([255, 0, 255], np.uint8))
    Image.fromarray(out.astype(np.uint8)).save(a.out)
    Image.fromarray(np.dstack([rgba[..., :3], np.where(al[..., 0], 255, 0).astype(np.uint8)])).save(Path(a.out).with_suffix(".cutout.png"))
    print("wrote", a.out)


def cmd_palette(a):
    global FLAT, CLAHE
    FLAT, CLAHE = a.flat, a.clahe
    pal = build_palette(a.stills, a.colors, a.height)
    Path(a.out).write_text(json.dumps({"colors": pal.tolist(), "outline": list(OUTLINE), "n": len(pal)}, indent=1))
    sw = Image.new("RGB", (len(pal) * 16, 16))
    for i, c in enumerate(pal):
        sw.paste(tuple(int(v) for v in c), (i * 16, 0, i * 16 + 16, 16))
    sw.save(Path(a.out).with_suffix(".png")); print(len(pal), "colors ->", a.out)


def process_clip(path, cycle, pal, a):
    frames, fps = read_video(path)
    rgba = [clean_alpha(key_rgba(f)) for f in frames]
    boxes = [bbox(r) for r in rgba]; ok = [b for b in boxes if b]
    union = (min(b[0] for b in ok), min(b[1] for b in ok), max(b[2] for b in ok), max(b[3] for b in ok))
    sig = signature(rgba, union)
    score, s, p, seam, motion = find_loop(sig, fps, cycle)
    idx = [s + int(k * p / a.frames) for k in range(a.frames)]
    sel = [rgba[i] for i in idx]
    # shared crop for all frames of the clip: feet-anchored, centered on the mean horizontal centroid
    hs = np.array([boxes[i][3] - boxes[i][1] for i in idx]); feet = int(np.median([boxes[i][3] for i in idx]))
    cx = float(np.mean([np.where(r[..., 3] > 127)[1].mean() for r in sel]))
    scale = a.height / float(np.median(hs))
    side = (a.cell - 4) / scale                       # source pixels that fill the cell (minus 2px margins)
    box = (cx - side / 2, feet - side + 2 / scale, cx + side / 2, feet + 2 / scale)
    cells = []
    for fr in sel:
        h, w = fr.shape[:2]
        pad = np.zeros((h + int(side) * 2, w + int(side) * 2, 4), np.uint8); pad[int(side):int(side) + h, int(side):int(side) + w] = fr
        b = tuple(v + int(side) for v in box)
        c = despeckle(to_cell(pad, b, scale, a.cell, a.height, pal, a.sat, a.con, a.sharp))
        if RIM: c = rim_light(c, pal)
        cells.append(add_outline(c))
    # frame 0 doubles as the standing pose: rotate the loop so it starts on the most neutral frame (closest to the mean silhouette)
    al = np.stack([np.asarray(c)[..., 3] > 0 for c in cells]).astype(np.float32)
    k0 = int(np.abs(al - al.mean(0)).sum((1, 2)).argmin())
    cells = cells[k0:] + cells[:k0]; idx = idx[k0:] + idx[:k0]
    info = {"fps_src": fps, "loop_start": s, "loop_len": p, "seam": round(seam, 3), "motion": round(motion, 3),
            "seam_over_motion": round(score, 3), "frames_picked": idx, "scale": round(scale, 4)}
    return cells, info


def cmd_build(a):
    global FLAT, CLAHE, RIM, SS, DENOISE
    FLAT, CLAHE, RIM, SS, DENOISE = a.flat, a.clahe, a.rim, a.ss, a.denoise
    clips = Path(a.clips); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    pal = load_palette(a.palette); meta = {}
    for cycle in a.cycles:
        rows, infos = {}, {}
        for d in ("S", "N", "E", "W"):
            f = clips / f"{a.hero}_{d}_{cycle}.mp4"
            if f.exists():
                rows[d], infos[d] = process_clip(f, cycle, pal, a)
        if "W" not in rows and "E" in rows:
            rows["W"] = [c.transpose(Image.FLIP_LEFT_RIGHT) for c in rows["E"]]; infos["W"] = {"mirror_of": "E"}
        if not rows:
            continue
        sheet = Image.new("RGBA", (a.frames * a.cell, 4 * a.cell), (0, 0, 0, 0))
        for r, d in enumerate(DIR_OTC):
            for k, c in enumerate(rows.get(d, [])):
                sheet.alpha_composite(c, (k * a.cell, r * a.cell))
        sheet.save(out / f"{a.hero}_{cycle}.png")
        sheet.resize((sheet.width * 4, sheet.height * 4), Image.NEAREST).save(out / f"{a.hero}_{cycle}_x4.png")
        meta[cycle] = {"rows": DIR_OTC, "cell": [a.cell, a.cell], "frames": a.frames, "clips": infos}
        for d in rows:
            im = [c.resize((a.cell * 4, a.cell * 4), Image.NEAREST) for c in rows[d]]
            bgim = [Image.new("RGBA", i.size, (46, 48, 58, 255)) for i in im]
            for b, i in zip(bgim, im): b.alpha_composite(i)
            bgim[0].save(out / f"{a.hero}_{cycle}_{d}.gif", save_all=True, append_images=bgim[1:], duration=int(1000 / a.fps), loop=0)
        print(cycle, {d: (infos[d].get("seam_over_motion", "mirror")) for d in infos})
    meta.update({"hero": a.hero, "palette_colors": len(pal), "cell": a.cell, "figure_height": a.height})
    (out / "meta.json").write_text(json.dumps(meta, indent=1, default=float))


# ---------------------------------------------------------------- preview (starter-map tile, walking)
def flagstone_tile(seed=0, size=32):
    """Original 32x32 flagstone tile in our palette (stand-in for the starter map's ground art)."""
    rng = np.random.default_rng(seed)
    base = np.array([74, 72, 82], int); img = np.zeros((size, size, 3), int) + base
    img += rng.integers(-5, 6, (size, size, 1))
    # 2x2 slabs with joints
    img[15:17, :] = [38, 36, 46]; img[:, 15:17] = [38, 36, 46]
    img[0, :] = [96, 94, 106]; img[:, 0] = [96, 94, 106]               # top/left highlight
    img[size - 1, :] = [44, 42, 54]; img[:, size - 1] = [44, 42, 54]
    for _ in range(6):                                                  # cracks / pits
        x, y = rng.integers(2, size - 2, 2); img[y, x] = [52, 50, 62]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")


def cmd_preview(a):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    sheet = Image.open(Path(a.sheet)).convert("RGBA"); fr = a.frames; cell = a.cell
    def spr(d, k):
        r = DIR_OTC.index(d); return sheet.crop((k * cell, r * cell, (k + 1) * cell, (r + 1) * cell))
    TW, TH = 9, 7                                           # view: 9x7 tiles of the 11x11 starter plaza
    Z = a.zoom
    ground = Image.new("RGBA", (TW * 32, TH * 32))
    for ty in range(TH):
        for tx in range(TW):
            ground.alpha_composite(flagstone_tile(seed=(tx * 7 + ty * 13) % 5), (tx * 32, ty * 32))
    temple = (4, 3)                                        # temple tile (1005,1005) is the plaza center
    for t in ((temple), ):
        cx, cy = t[0] * 32 + 16, t[1] * 32 + 16
        for r in range(11, 3, -3):                           # simple rune ring marking the temple
            for ang in range(0, 360, 4):
                x = int(cx + r * math.cos(math.radians(ang))); y = int(cy + r * 0.7 * math.sin(math.radians(ang)))
                if 0 <= x < ground.width and 0 <= y < ground.height: ground.putpixel((x, y), (60, 150, 50, 255) if r > 7 else (40, 100, 40, 255))
    # path: a rectangle around the temple, S then E then N then W (W = mirrored E)
    path = [("S", 2), ("E", 3), ("N", 2), ("W", 3)]
    cycle_s = 1.1                                           # one gait cycle = two steps = two tiles
    mp = Path(a.sheet).with_name("meta.json")
    if mp.exists():
        cl = json.loads(mp.read_text())["walk"]["clips"]
        cycle_s = float(np.mean([cl[d]["loop_len"] / cl[d]["fps_src"] for d in ("S", "N", "E") if d in cl]))
    RF = 30; tile_frames = max(6, round(RF * cycle_s / 2)); start = [3, 2]
    gframe = 0
    frames = []; x, y = start; shadow = Image.new("RGBA", (30, 10), (0, 0, 0, 0))
    for yy in range(10):
        for xx in range(30):
            if ((xx - 15) / 15) ** 2 + ((yy - 5) / 5) ** 2 <= 1: shadow.putpixel((xx, yy), (0, 0, 0, 90))
    for d, n in path:
        dx, dy = {"S": (0, 1), "N": (0, -1), "E": (1, 0), "W": (-1, 0)}[d]
        for step in range(n):
            for i in range(tile_frames):
                t = i / tile_frames; px = (x + dx * t) * 32 + 16; py = (y + dy * t) * 32 + 30
                k = int(gframe / (RF * cycle_s) * fr) % fr; gframe += 1
                f = ground.copy(); f.alpha_composite(shadow, (int(px) - 15, int(py) - 6))
                f.alpha_composite(spr(d, k), (int(round(px)) - cell // 2, int(round(py)) - cell))
                frames.append(f)
            x += dx; y += dy
    big = [f.resize((f.width * Z, f.height * Z), Image.NEAREST).convert("RGB") for f in frames]
    for i, f in enumerate(big):
        f.save(out / f"_f{i:04d}.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-i", str(out / "_f%04d.png"), "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-crf", "14", str(out / "strider_walk_preview.mp4")], check=True)
    big[0].save(out / "strider_walk_preview.gif", save_all=True, append_images=big[1::2], duration=66, loop=0, optimize=False)
    for p in out.glob("_f*.png"): p.unlink()
    # 4 facings side by side, walking in place
    faces = []
    for k in range(fr * 2):
        f = Image.new("RGBA", (8 * 32, 3 * 32))
        for ty in range(3):
            for tx in range(8): f.alpha_composite(flagstone_tile(seed=(tx + ty * 3) % 5), (tx * 32, ty * 32))
        for j, d in enumerate(("S", "W", "N", "E")):
            f.alpha_composite(spr(d, (k // 2) % fr), (j * 64, 92 - cell + 2))
        faces.append(f.resize((f.width * Z, f.height * Z), Image.NEAREST).convert("RGB"))
    faces[0].save(out / "strider_4_directions.gif", save_all=True, append_images=faces[1:], duration=a.dur, loop=0)
    print("preview ->", out)



def cmd_testroom_assets(a):
    """Assets for the in-client test room: sheet and 11x11 plaza (the starter map) pre-scaled 2x, nearest-neighbor."""
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    sheet = Image.open(a.sheet).convert("RGBA")
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(out / "strider_walk_x2.png")
    N = 11
    plaza = Image.new("RGBA", (N * 32, N * 32))
    for ty in range(N):
        for tx in range(N):
            plaza.alpha_composite(flagstone_tile(seed=(tx * 7 + ty * 13) % 5), (tx * 32, ty * 32))
    cx = cy = 5 * 32 + 16                                                   # temple tile = plaza center
    for r in range(11, 3, -3):
        for ang in range(0, 360, 4):
            x = int(cx + r * math.cos(math.radians(ang))); y = int(cy + r * 0.7 * math.sin(math.radians(ang)))
            plaza.putpixel((x, y), (60, 150, 50, 255) if r > 7 else (40, 100, 40, 255))
    for i in range(3):                                                      # worn edge so the plaza reads as an island
        for k in range(plaza.width):
            for (x, y) in ((k, i), (k, plaza.height - 1 - i), (i, k), (plaza.width - 1 - i, k)):
                c = plaza.getpixel((x, y)); plaza.putpixel((x, y), (c[0] * 6 // 10, c[1] * 6 // 10, c[2] * 6 // 10, 255))
    plaza.resize((plaza.width * 2, plaza.height * 2), Image.NEAREST).save(out / "plaza_x2.png")
    sh = Image.new("RGBA", (60, 20), (0, 0, 0, 0))
    for yy in range(20):
        for xx in range(60):
            d = ((xx - 29.5) / 30) ** 2 + ((yy - 9.5) / 10) ** 2
            if d <= 1: sh.putpixel((xx, yy), (0, 0, 0, 120 if d < 0.55 else 70))
    sh.save(out / "shadow_x2.png")
    meta = json.loads((Path(a.sheet).with_name("meta.json")).read_text())["walk"]["clips"]
    cycle_ms = int(1000 * float(np.mean([meta[d]["loop_len"] / meta[d]["fps_src"] for d in ("S", "N", "E")])))
    lua = ("-- generated by tools/ao/sprites/ao_sprites.py testroom-assets; do not edit\n"
           "AO_STRIDER = { cell = %d, frames = %d, cycle_ms = %d, rows = { N = 0, E = 1, S = 2, W = 3 } }\n" % (a.cell * 2, a.frames, cycle_ms))
    Path(a.lua).write_text(lua); print("test room assets ->", out, "cycle_ms", cycle_ms)

# ---------------------------------------------------------------- fake clips for testing (no video model)
def cmd_fakeclips(a):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    fps, T, period = 24, 72, 19
    for d in ("S", "N", "E"):
        src = Image.open(a.stills / f"strider_{d}.jpg").convert("RGB")
        arr = np.asarray(src); rgba = clean_alpha(key_rgba(arr)); box = bbox(rgba)
        fig = Image.fromarray(rgba).crop(box)
        W = 640
        tmp = out / f"_{d}"; tmp.mkdir(exist_ok=True)
        rng = np.random.default_rng(3)
        for t in range(T):
            ph = 2 * math.pi * t / period; ramp = min(1.0, t / 8)
            bob = abs(math.sin(ph)) * 7 * ramp; sway = math.sin(ph) * 3 * ramp
            f = fig.copy()
            if d in ("S", "N"):                               # legs alternate: shear the lower body
                lo = f.crop((0, int(f.height * 0.62), f.width, f.height)); hi = f.crop((0, 0, f.width, int(f.height * 0.62)))
                lo = lo.transform(lo.size, Image.AFFINE, (1, math.sin(ph) * 0.10 * ramp, -math.sin(ph) * 6 * ramp, 0, 1, 0), Image.BICUBIC)
                f = Image.new("RGBA", fig.size); f.alpha_composite(hi, (0, 0)); f.alpha_composite(lo, (0, int(fig.height * 0.62)))
            else:                                              # profile: rock forward/back
                f = f.rotate(math.sin(ph) * 2.2 * ramp, resample=Image.BICUBIC, center=(f.width // 2, f.height))
            frame = Image.new("RGB", (W, W), (214, 1, 122))
            # the video model's "treadmill drift" and some ground shadow spill
            drift = 0.0
            sh = Image.new("RGBA", (W, W), (0, 0, 0, 0))
            for yy in range(-14, 14):
                for xx in range(-110, 110, 2):
                    if (xx / 110) ** 2 + (yy / 14) ** 2 < 1: sh.putpixel((W // 2 + xx, int(W * 0.9) + yy), (150, 0, 90, 70))
            frame.paste(sh, (0, 0), sh)
            scale = (W * 0.72) / f.height
            g = f.resize((round(f.width * scale), round(f.height * scale)), Image.LANCZOS)
            frame.paste(g, (int((W - g.width) / 2 + sway + drift), int(W * 0.9 - g.height - bob)), g)
            n = rng.normal(0, 1.5, (W, W, 3)); frame = Image.fromarray(np.clip(np.asarray(frame) + n, 0, 255).astype(np.uint8))
            frame.save(tmp / f"{t:04d}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(tmp / "%04d.png"), "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-crf", "24", str(out / f"strider_{d}_walk.mp4")], check=True)
        for p in tmp.glob("*.png"): p.unlink()
        tmp.rmdir()
        print("fake clip", d)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("ramps"); r.add_argument("--out", required=True); r.set_defaults(fn=cmd_ramps)
    k = sp.add_parser("keyprep"); k.add_argument("still"); k.add_argument("out"); k.set_defaults(fn=cmd_keyprep)
    p = sp.add_parser("palette"); p.add_argument("--stills", nargs="+", required=True); p.add_argument("--out", required=True)
    p.add_argument("--colors", type=int, default=NCOLORS); p.add_argument("--flat", type=int, default=FLAT); p.add_argument("--clahe", type=float, default=CLAHE); p.add_argument("--height", type=int, default=HEIGHT); p.set_defaults(fn=cmd_palette)
    b = sp.add_parser("build"); b.add_argument("--clips", required=True); b.add_argument("--out", required=True)
    b.add_argument("--palette", required=True); b.add_argument("--hero", default="strider")
    b.add_argument("--cycles", nargs="+", default=["walk"]); b.add_argument("--cell", type=int, default=CELL)
    b.add_argument("--height", type=int, default=HEIGHT); b.add_argument("--frames", type=int, default=FRAMES)
    b.add_argument("--sat", type=float, default=SAT); b.add_argument("--con", type=float, default=CON); b.add_argument("--sharp", type=float, default=SHARP); b.add_argument("--flat", type=int, default=FLAT); b.add_argument("--clahe", type=float, default=CLAHE); b.add_argument("--rim", type=int, default=RIM); b.add_argument("--ss", type=int, default=SS); b.add_argument("--denoise", type=int, default=DENOISE); b.add_argument("--fps", type=int, default=10); b.set_defaults(fn=cmd_build)
    v = sp.add_parser("preview"); v.add_argument("--sheet", required=True); v.add_argument("--out", required=True)
    v.add_argument("--cell", type=int, default=CELL); v.add_argument("--frames", type=int, default=FRAMES)
    v.add_argument("--zoom", type=int, default=3); v.add_argument("--dur", type=int, default=110); v.set_defaults(fn=cmd_preview)
    t = sp.add_parser("testroom-assets"); t.add_argument("--sheet", required=True); t.add_argument("--out", required=True); t.add_argument("--lua", required=True)
    t.add_argument("--cell", type=int, default=CELL); t.add_argument("--frames", type=int, default=FRAMES); t.set_defaults(fn=cmd_testroom_assets)
    f = sp.add_parser("fakeclips"); f.add_argument("--stills", type=Path, required=True); f.add_argument("--out", required=True); f.set_defaults(fn=cmd_fakeclips)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
