#!/usr/bin/env python3
"""Ao VFX pipeline: pixel-vfx-codex (MIT) renders -> Ao palette -> game sheets.

Step 1 (render, free, local):  npx pixelkiln vfx --lib codex --effect <id> --camera 2d --out <base>
Step 2 (this script):          python3 ao_vfx.py build --src <dir with renders> --out <dir>

Credits: Pixel VFX Codex by 888wing (MIT) <- 00GameDevs VFX library (MIT) + pixel-plays rendering rules (MIT).
"""
import argparse, json
from pathlib import Path
import numpy as np
from PIL import Image

# --- Ao material ramps (the Strider palette) + VFX-only extensions (ember, frost)
OUT = [(12, 9, 16)]
STEEL = [(20, 21, 27), (33, 34, 43), (48, 50, 62), (68, 71, 86), (94, 98, 114), (132, 136, 150)]
GOLD = [(74, 48, 20), (118, 80, 30), (166, 118, 42), (212, 166, 66), (244, 210, 126)]
LEATHER = [(40, 26, 18), (66, 44, 28), (98, 68, 42)]
BONE = [(142, 130, 104), (196, 184, 152), (234, 224, 194)]
RUNE = [(18, 72, 32), (42, 144, 52), (98, 232, 82), (196, 255, 156)]
EMBER = [(58, 14, 16), (112, 26, 20), (172, 54, 24), (222, 104, 34)]          # VFX extension
FROST = [(26, 40, 72), (44, 78, 130), (78, 128, 186), (138, 186, 226), (208, 234, 250)]  # VFX extension
SETS = {
    "fire": OUT + STEEL[:5] + GOLD + LEATHER + EMBER + BONE[1:],
    "heal": OUT + STEEL[:3] + RUNE + BONE[1:],
    "shield": OUT + STEEL[:3] + FROST + BONE[2:],
    "slash": OUT + STEEL + FROST[2:] + BONE[1:],
}

def lab(rgb):
    c = np.asarray(rgb, np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)

def remap(img, pal):
    a = np.asarray(img.convert("RGBA")).copy()
    op = a[..., 3] > 127
    L = lab(a[..., :3].reshape(-1, 3)); P = lab(np.array(pal))
    d = ((L[:, None, :] - P[None, :, :]) ** 2).sum(-1)
    # keep lightness honest: weight L more than chroma so ramps stay ordered
    d = ((L[:, None, 0] - P[None, :, 0]) ** 2) * 2.0 + ((L[:, None, 1:] - P[None, :, 1:]) ** 2).sum(-1)
    idx = d.argmin(1).reshape(a.shape[:2])
    a[..., :3] = np.array(pal, np.uint8)[idx]
    a[..., 3] = np.where(op, 255, 0)
    return Image.fromarray(a)

def load(base):
    j = json.load(open(base + ".json")); im = Image.open(base + ".png").convert("RGBA")
    fr = []
    for f in j["frames"]:
        r = f["frame"]; fr.append(im.crop((r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"])))
    an = j["meta"]["anchor"]; return fr, (an["x"], an["y"])

def union_box(frs):
    bb = [f.getbbox() for f in frs if f.getbbox()]
    return (min(b[0] for b in bb), min(b[1] for b in bb), max(b[2] for b in bb), max(b[3] for b in bb))

def head_center(f):
    a = np.asarray(f)[..., :3].astype(int).sum(-1) * (np.asarray(f)[..., 3] > 0)
    ys, xs = np.nonzero(a > 600)
    return (xs.mean(), ys.mean()) if len(xs) else None

def pack(frames, anchor, name, out, fps, pal, cols=8, loop=True, extra=None):
    frames = [remap(f, pal) for f in frames]
    box = union_box(frames)
    # include the anchor in the box, then pad 1px
    ax, ay = anchor
    box = (min(box[0], ax) - 1, min(box[1], ay) - 1, max(box[2], ax + 1) + 1, max(box[3], ay + 1) + 1)
    cw, ch = box[2] - box[0], box[3] - box[1]
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cw, rows * ch), (0, 0, 0, 0))
    W, H = frames[0].size
    for i, f in enumerate(frames):
        canvas = Image.new("RGBA", (W + 64, H + 64), (0, 0, 0, 0)); canvas.paste(f, (32, 32))
        c = canvas.crop((box[0] + 32, box[1] + 32, box[2] + 32, box[3] + 32))
        sheet.paste(c, ((i % cols) * cw, (i // cols) * ch))
    meta = {"name": name, "cell": [cw, ch], "cols": cols, "frames": len(frames), "fps": fps,
            "anchor": [ax - box[0], ay - box[1]], "loop": loop, "palette_colors": len(pal)}
    if extra: meta.update(extra)
    sheet.save(out / f"{name}_sheet.png")
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(out / f"{name}_sheet_x2.png")
    (out / f"{name}.json").write_text(json.dumps(meta, indent=1))
    return meta, [sheet.crop(((i % cols) * cw, (i // cols) * ch, (i % cols) * cw + cw, (i // cols) * ch + ch)) for i in range(len(frames))]

def gif(frames, anchor, path, fps, scale=3, bg=(52, 50, 60)):
    W = max(f.width for f in frames) * scale + 40; H = max(f.height for f in frames) * scale + 40
    outs = []
    for f in frames:
        im = Image.new("RGB", (W, H), bg); g = f.resize((f.width * scale, f.height * scale), Image.NEAREST)
        im.paste(g, (20, 20), g); outs.append(im)
    outs[0].save(path, save_all=True, append_images=outs[1:], duration=int(1000 / fps), loop=0)

def cmd_build(a):
    src, out = Path(a.src), Path(a.out); out.mkdir(parents=True, exist_ok=True)
    metas = {}
    # fireball: travel (head-centred loop) + impact
    fr, an = load(str(src / "fireball_2d"))
    trav = fr[8:18]
    cs = [head_center(f) for f in trav]
    hx = int(round(np.mean([c[0] for c in cs]))); hy = int(round(np.mean([c[1] for c in cs])))
    shifted = []
    for f, c in zip(trav, cs):
        canvas = Image.new("RGBA", f.size, (0, 0, 0, 0)); canvas.paste(f, (hx - int(round(c[0])), hy - int(round(c[1])))); shifted.append(canvas)
    m, fl = pack(shifted[-6:], (hx, hy), "fireball_fly", out, 16, SETS["fire"], cols=6, extra={"note": "projectile head at anchor, flies to the right (E)"})
    gif(fl, m["anchor"], out / "fireball_fly.gif", 16); metas["fireball_fly"] = m
    bb = fr[19].getbbox(); hit_anchor = ((bb[0] + bb[2]) // 2, (bb[1] + bb[3]) // 2)   # centre of the first full flash
    m, fl = pack(fr[18:], hit_anchor, "fireball_hit", out, 16, SETS["fire"], cols=8, loop=False, extra={"note": "impact, anchor = impact point"})
    gif(fl, m["anchor"], out / "fireball_hit.gif", 16); metas["fireball_hit"] = m
    # slash: swing 1 of weapon-smear (caster patched out), size 1.35
    fr, an = load(str(src / "smear_big"))
    m, fl = pack(fr[5:11], an, "slash", out, 20, SETS["slash"], cols=6, loop=False, extra={"note": "arc opens to the left, hero faces E; anchor = caster feet"})
    gif(fl, m["anchor"], out / "slash.gif", 20); metas["slash"] = m
    fr, an = load(str(src / "healing-field_2d"))
    m, fl = pack(fr[1:46], an, "heal", out, 16, SETS["heal"], cols=9, loop=False, extra={"note": "ground ring, anchor = ring centre (feet)"})
    gif(fl, m["anchor"], out / "heal.gif", 16); metas["heal"] = m
    fr, an = load(str(src / "shield_big"))
    m, fl = pack(fr[1:38], an, "shield", out, 16, SETS["shield"], cols=8, loop=False, extra={"note": "bubble, anchor = feet"})
    gif(fl, m["anchor"], out / "shield.gif", 16); metas["shield"] = m
    fr, an = load(str(src / "burning-ground_2d"))
    m, fl = pack(fr[0:47], an, "burning_ground", out, 16, SETS["fire"], cols=9, loop=False, extra={"note": "area spell, anchor = centre"})
    gif(fl, m["anchor"], out / "burning_ground.gif", 16); metas["burning_ground"] = m
    (out / "vfx_meta.json").write_text(json.dumps(metas, indent=1))
    for k, v in metas.items(): print(k, v["cell"], v["frames"], "frames", v["fps"], "fps anchor", v["anchor"])

def slice_sheet(out, name):
    m = json.load(open(out / f"{name}.json")); sh = Image.open(out / f"{name}_sheet.png").convert("RGBA")
    cw, ch = m["cell"]; cols = m["cols"]
    fr = [sh.crop(((i % cols) * cw, (i // cols) * ch, (i % cols) * cw + cw, (i // cols) * ch + ch)) for i in range(m["frames"])]
    return m, fr

def transform(frs, anchor, d):
    """Effects are drawn facing E. W = mirror, N = rotate 90 CCW, S = rotate 90 CW. Returns frames, anchor."""
    w, h = frs[0].size; x, y = anchor
    if d == "E": return frs, (x, y)
    if d == "W": return [f.transpose(Image.FLIP_LEFT_RIGHT) for f in frs], (w - 1 - x, y)
    if d == "N": return [f.transpose(Image.ROTATE_90) for f in frs], (y, w - 1 - x)
    if d == "S": return [f.transpose(Image.ROTATE_270) for f in frs], (h - 1 - y, x)

def cmd_game(a):
    """x2 sheets (+ direction variants) into the client data dir, and modules/ao_menu/vfx_data.lua."""
    out, img, lua = Path(a.out), Path(a.images), Path(a.lua)
    img.mkdir(parents=True, exist_ok=True)
    DIRECTIONAL = {"fireball_fly", "slash"}
    entries = []
    for name in ["fireball_fly", "fireball_hit", "slash", "heal", "shield", "burning_ground"]:
        m, frs = slice_sheet(out, name)
        for d in (["E", "W", "N", "S"] if name in DIRECTIONAL else ["X"]):
            f2, an = transform(frs, tuple(m["anchor"]), d) if d != "X" else (frs, tuple(m["anchor"]))
            cw, ch = f2[0].size; cols = m["cols"]; rows = (len(f2) + cols - 1) // cols
            sh = Image.new("RGBA", (cols * cw, rows * ch), (0, 0, 0, 0))
            for i, f in enumerate(f2): sh.paste(f, ((i % cols) * cw, (i // cols) * ch))
            key = name if d == "X" else f"{name}_{d}"
            sh.resize((sh.width * 2, sh.height * 2), Image.NEAREST).save(img / f"{key}_x2.png")
            entries.append(f'  {key} = {{ cell = {{ {cw * 2}, {ch * 2} }}, cols = {cols}, frames = {m["frames"]}, '
                           f'fps = {m["fps"]}, anchor = {{ {an[0] * 2 + 1}, {an[1] * 2 + 1} }}, loop = {str(m["loop"]).lower()} }},')
    lua.write_text("-- generated by tools/ao/vfx/ao_vfx.py game; do not edit\n-- Effects: Pixel VFX Codex (MIT) <- 00GameDevs (MIT), pixel-plays (MIT); remapped to the Ao palette\nAO_VFX = {\n" + "\n".join(entries) + "\n}\n")
    print("wrote", len(entries), "sheets ->", img, "and", lua)

if __name__ == "__main__":
    p = argparse.ArgumentParser(); s = p.add_subparsers(dest="c", required=True)
    b = s.add_parser("build"); b.add_argument("--src", required=True); b.add_argument("--out", required=True); b.set_defaults(f=cmd_build)
    g = s.add_parser("game"); g.add_argument("--out", required=True); g.add_argument("--images", required=True); g.add_argument("--lua", required=True); g.set_defaults(f=cmd_game)
    a = p.parse_args(); a.f(a)
