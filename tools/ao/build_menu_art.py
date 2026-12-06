#!/usr/bin/env python3
"""Build the in-client menu images from the source art in art-source/.

Swap art: drop a new PNG into art-source/ with the SAME filename
(18b-title-bg-clean.png, 19-char-<class>.png), then run:

    python3 tools/ao/build_menu_art.py

It writes everything the client loads into data/images/ao/:
  - the title background and character renders (copied as-is)
  - a dimmed + desaturated copy of each character (the "not selected" look)
  - a round class icon (lit + dim) cut from each character render
  - the button, glow frame and ring images used by the menus
Needs Python 3 + Pillow.
"""
import os
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "art-source")
OUT = os.path.join(ROOT, "data", "images", "ao")
UI = os.path.join(OUT, "ui")
CLASSES = ["wizard", "sorceress", "strider", "warden"]
GOLD = (232, 176, 74)
os.makedirs(UI, exist_ok=True)


def dim(im):
    im = ImageEnhance.Color(im.convert("RGB")).enhance(0.15)   # desaturate
    im = ImageEnhance.Brightness(im).enhance(0.42)             # darken
    return im


def round_icon(im, size=96):
    w, h = im.size
    side = int(w * 0.62)                       # head + shoulders crop
    left = (w - side) // 2
    top = int(h * 0.04)
    crop = im.convert("RGB").crop((left, top, left + side, top + side)).resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(crop, (0, 0), mask)
    return out


# backgrounds + characters
bg = Image.open(os.path.join(SRC, "18b-title-bg-clean.png")).convert("RGB")
bg.save(os.path.join(OUT, "18b-title-bg-clean.png"))
ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(6))).enhance(0.45).save(os.path.join(OUT, "title-bg-dark.png"))
for c in CLASSES:
    im = Image.open(os.path.join(SRC, f"19-char-{c}.png")).convert("RGB")
    im.save(os.path.join(OUT, f"19-char-{c}.png"))
    dim(im).save(os.path.join(OUT, f"19-char-{c}-dim.png"))
    ic = round_icon(im)
    ic.save(os.path.join(OUT, f"20-icon-{c}.png"))
    d = round_icon(dim(im))
    d.save(os.path.join(OUT, f"20-icon-{c}-dim.png"))


# button: 2 states stacked (normal / hover), 320x56 each
def button_state(fill, edge, glow):
    w, h = 320, 56
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=6, fill=fill, outline=edge, width=2)
    d.line((14, 6, w - 15, 6), fill=glow, width=1)
    return im
btn = Image.new("RGBA", (320, 168), (0, 0, 0, 0))
btn.paste(button_state((14, 10, 16, 205), (150, 112, 52, 255), (255, 210, 130, 40)), (0, 0))
btn.paste(button_state((44, 22, 18, 225), (240, 186, 90, 255), (255, 220, 150, 110)), (0, 56))
btn.paste(button_state((14, 12, 14, 150), (80, 72, 64, 200), (0, 0, 0, 0)), (0, 112))
btn.save(os.path.join(UI, "button.png"))

# glow frame drawn behind the selected card (soft gold/ember halo with a bright rim)
W, H, PAD = 300, 400, 24
g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(g)
d.rounded_rectangle((PAD - 6, PAD - 6, W - PAD + 5, H - PAD + 5), radius=10, fill=GOLD + (255,))
g = g.filter(ImageFilter.GaussianBlur(11))
g = Image.alpha_composite(g, g)                # stronger halo
g = Image.alpha_composite(g, g.filter(ImageFilter.GaussianBlur(4)))
d = ImageDraw.Draw(g)
d.rounded_rectangle((PAD - 3, PAD - 3, W - PAD + 2, H - PAD + 2), radius=6, outline=(255, 226, 160, 255), width=3)
g.save(os.path.join(UI, "glow-frame.png"))

# thin frame for unselected cards
f = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(f).rounded_rectangle((PAD - 2, PAD - 2, W - PAD + 1, H - PAD + 1), radius=6, outline=(70, 64, 60, 255), width=2)
f.save(os.path.join(UI, "card-frame.png"))

# rings for round icons
for name, col, wd in (("ring-lit", (255, 214, 130, 255), 5), ("ring-dim", (70, 66, 62, 255), 3)):
    s = 112
    r = Image.new("RGBA", (s * 4, s * 4), (0, 0, 0, 0))
    ImageDraw.Draw(r).ellipse((wd * 4, wd * 4, s * 4 - wd * 4, s * 4 - wd * 4), outline=col, width=wd * 4)
    r = r.resize((s, s), Image.LANCZOS)
    if name == "ring-lit":
        halo = r.filter(ImageFilter.GaussianBlur(5))
        r = Image.alpha_composite(halo, r)
    r.save(os.path.join(UI, name + ".png"))

# soft dark gradient strip behind text panels
p = Image.new("RGBA", (16, 256), (0, 0, 0, 0))
for y in range(256):
    a = int(215 * min(1, y / 120))
    for x in range(16):
        p.putpixel((x, y), (6, 4, 8, a))
p.save(os.path.join(UI, "shade-bottom.png"))
print("menu art written to", OUT)


# ---- character list / creator UI pieces ----
# translucent panel (9-slice, border 10)
pw, ph = 64, 64
panel = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
ImageDraw.Draw(panel).rounded_rectangle((0, 0, pw - 1, ph - 1), radius=8, fill=(10, 8, 12, 200), outline=(110, 86, 50, 230), width=1)
panel.save(os.path.join(UI, "panel.png"))

# soft gold edge glow drawn along the bottom of a hovered button
eg = Image.new("RGBA", (320, 24), (0, 0, 0, 0))
ImageDraw.Draw(eg).rounded_rectangle((30, 9, 290, 14), radius=3, fill=GOLD + (255,))
eg = eg.filter(ImageFilter.GaussianBlur(4))
eg = Image.alpha_composite(eg, eg)
eg.save(os.path.join(UI, "edge-glow.png"))

# soft full-card hover glow (fainter than the selected glow frame)
hg = Image.new("RGBA", (300, 400), (0, 0, 0, 0))
ImageDraw.Draw(hg).rounded_rectangle((18, 18, 281, 381), radius=10, outline=(255, 214, 140, 255), width=6)
hg = hg.filter(ImageFilter.GaussianBlur(8))
hg.save(os.path.join(UI, "hover-glow.png"))

# character row background: 2 states stacked (normal / selected), 640x68 each
row = Image.new("RGBA", (640, 136), (0, 0, 0, 0))
d = ImageDraw.Draw(row)
d.rounded_rectangle((0, 0, 639, 67), radius=6, fill=(12, 10, 14, 205), outline=(80, 70, 60, 230), width=1)
d.rounded_rectangle((0, 68, 639, 135), radius=6, fill=(38, 24, 14, 225), outline=(240, 190, 100, 255), width=2)
row.save(os.path.join(UI, "row.png"))

# white flash (stretched full screen, tinted in the OTUI)
Image.new("RGBA", (8, 8), (255, 244, 220, 255)).save(os.path.join(UI, "flash.png"))
print("creator UI pieces written")
