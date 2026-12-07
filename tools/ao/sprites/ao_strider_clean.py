"""Clean procedural Strider (40px tall, 64px cell, 4 dirs x 8 frames), locked palette.
Flat 3-tone shading, hard alpha, 1px outline. Output: strider_walk.png (512x256) rows N,E,S,W."""
import sys, math, os, json
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'palette'))
from ao_palette import RAMPS, OUTLINE
R = RAMPS
CELL = 64
def col(ramp, i): return tuple(R[ramp][i]) + (255,)

class Cv:
    def __init__(s, w=CELL, h=None): s.W = w; s.H = h or w; s.im = Image.new('RGBA', (s.W, s.H), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im)
    def px(s, x, y, c):
        if 0 <= x < s.W and 0 <= y < s.H: s.im.putpixel((x, y), c)
    def rect(s, x0, y0, x1, y1, ramp, mid=1, hi=True, sh=True):
        """filled rect (inclusive) with flat 3-tone: highlight left+top, shadow right+bottom"""
        if x1 < x0 or y1 < y0: return
        s.d.rectangle([x0, y0, x1, y1], fill=col(ramp, mid))
        n = len(R[ramp])
        if hi and x1 - x0 >= 2:
            s.d.line([x0, y0, x0, y1], fill=col(ramp, min(mid + 1, n - 1)))
        if hi and y1 - y0 >= 3:
            s.d.line([x0, y0, x1, y0], fill=col(ramp, min(mid + 1, n - 1)))
        if sh and x1 - x0 >= 2:
            s.d.line([x1, y0, x1, y1], fill=col(ramp, max(mid - 1, 0)))
        if sh and y1 - y0 >= 4:
            s.d.line([x0, y1, x1, y1], fill=col(ramp, max(mid - 1, 0)))
    def flat(s, x0, y0, x1, y1, c):
        if x1 >= x0 and y1 >= y0: s.d.rectangle([x0, y0, x1, y1], fill=c)

def outline(im):
    w, h = im.size; src = im.load(); out = im.copy(); o = out.load(); oc = tuple(OUTLINE) + (255,)
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 0:
                        o[x, y] = oc; break
    return out

def hammer(c, hx, top, rune=True):
    # haft
    c.rect(hx, top + 5, hx + 1, top + 24, 'wood', 2, hi=False)
    c.flat(hx, top + 5, hx, top + 24, col('wood', 3))
    # head block
    c.rect(hx - 4, top, hx + 5, top + 7, 'stone', 2)
    c.rect(hx - 4, top, hx - 3, top + 7, 'gold', 2, hi=False, sh=False)
    c.rect(hx + 4, top, hx + 5, top + 7, 'gold', 2, hi=False, sh=False)
    if rune:
        c.flat(hx - 1, top + 2, hx + 2, top + 5, col('rune', 1))
        c.flat(hx, top + 3, hx + 1, top + 4, col('rune', 2))
        c.px(hx, top + 3, col('rune', 3))

def face_front(c, hy):
    c.rect(26, hy, 37, hy + 8, 'stone', 3)                 # helm
    c.flat(26, hy + 2, 37, hy + 2, col('gold', 3))         # brow trim
    c.flat(28, hy + 3, 35, hy + 7, col('skin', 1))         # face
    c.flat(28, hy + 3, 28, hy + 7, col('skin', 2))
    c.flat(34, hy + 3, 35, hy + 7, col('skin', 0))
    c.flat(29, hy + 4, 30, hy + 4, col('hair', 0)); c.flat(33, hy + 4, 34, hy + 4, col('hair', 0))
    c.px(29, hy + 4, col('rune', 3)); c.px(34, hy + 4, col('rune', 3))   # eyes glow slightly
    c.flat(28, hy + 6, 35, hy + 8, col('hair', 1))        # beard
    c.px(31, hy - 1, col('gold', 3)); c.flat(31, hy - 1, 32, hy - 1, col('gold', 3))  # crest

def frame_dir(dirn, t):
    c = Cv(); s = math.sin(2 * math.pi * t); co = math.cos(2 * math.pi * t)
    bob = -1 if abs(s) < 0.45 else 0
    k = int(round(2 * s)); k2 = int(round(3 * s))
    top = 19
    if dirn in ('S', 'N'):
        back = dirn == 'N'
        # legs
        for side, kk in ((0, k), (1, -k)):
            x0 = 27 if side == 0 else 33
            lift = -1 if kk < 0 else 0
            yb = 56 + kk // 1 if kk > 0 else 56 + kk
            c.rect(x0, 46, x0 + 4, 53 + max(kk, 0) - (1 if kk < 0 else 0), 'stone', 2, hi=False)
            fb = 58 + (max(kk, 0)) - (2 if kk < 0 else 0)
            c.rect(x0 - 1, fb - 4, x0 + 5, fb, 'leather', 1)
        # cape (back view only visible fully) else behind
        sway = int(round(co))
        if back:
            c.rect(25, 28 + bob, 38, 50 + bob, 'teal', 1)
            c.flat(25, 49 + bob, 38, 50 + bob, col('teal', 0))
            c.flat(28, 30 + bob, 28, 48 + bob, col('teal', 2))
            c.flat(25 + sway, 51 + bob, 38 + sway, 51 + bob, col('gold', 2))
        else:
            c.rect(24, 30 + bob, 39, 46 + bob, 'teal', 0, hi=False)   # cape edges peek
            # tabard
            c.rect(27 + sway, 38 + bob, 36 + sway, 50 + bob, 'navy', 1)
            c.flat(27 + sway, 49 + bob, 36 + sway, 50 + bob, col('gold', 2))
            c.flat(31 + sway, 40 + bob, 32 + sway, 47 + bob, col('gold', 3))
        # torso
        c.rect(23, 27 + bob, 40, 39 + bob, 'stone', 3) if not back else c.rect(23, 27 + bob, 40, 39 + bob, 'stone', 2)
        if not back:
            c.flat(27, 28 + bob, 36, 29 + bob, col('stone', 4))
            c.flat(31, 31 + bob, 32, 36 + bob, col('stone', 2))
            c.flat(24, 38 + bob, 39, 39 + bob, col('gold', 2))
            c.px(31, 38 + bob, col('gold', 4)); c.px(32, 38 + bob, col('gold', 4))
        else:
            c.flat(24, 38 + bob, 39, 39 + bob, col('gold', 1))
        # pauldrons
        for x0 in (19, 38):
            c.rect(x0, 25 + bob, x0 + 5, 31 + bob, 'stone', 3)
            c.flat(x0, 25 + bob, x0 + 5, 25 + bob, col('gold', 3))
        # arms
        al = int(round(-2 * s)); ar = int(round(2 * s))
        c.rect(20, 32 + bob, 23, 40 + bob + max(al, 0) // 2, 'stone', 2, hi=False)
        c.rect(40, 32 + bob, 43, 40 + bob, 'stone', 2, hi=False)
        c.rect(20, 41 + bob, 23, 43 + bob, 'skin', 1, hi=False)
        c.rect(40, 41 + bob, 43, 43 + bob, 'skin', 1, hi=False)
        # head
        if back:
            c.rect(26, top + bob, 37, top + 8 + bob, 'stone', 2)
            c.flat(27, top + 5 + bob, 36, top + 8 + bob, col('hair', 1))
            c.flat(31, top - 1 + bob, 32, top - 1 + bob, col('gold', 3))
        else:
            face_front(c, top + bob)
        hammer(c, 46, 22 + bob, rune=True)
        c.rect(44, 40 + bob, 47, 43 + bob, 'skin', 1, hi=False)
    else:
        # side view facing right (E); W mirrors
        # far arm + far leg first
        fa = int(round(-3 * s))
        c.rect(30 + fa, 31 + bob, 33 + fa, 41 + bob, 'stone', 1, hi=False)
        # legs (scissor)
        for kk, shade in ((-k2, 1), (k2, 2)):
            xx = 29 + kk // 2
            c.rect(29, 46, 34, 51, 'stone', shade, hi=False)
            c.rect(29 + kk, 51, 34 + kk, 54, 'stone', shade, hi=False)
            c.rect(28 + kk, 54, 36 + kk, 58, 'leather', 1 if shade == 2 else 0)
        # cape trailing behind
        sw = int(round(-s))
        c.rect(24 + sw, 29 + bob, 28 + sw, 47 + bob, 'teal', 1)
        c.flat(24 + sw, 46 + bob, 28 + sw, 47 + bob, col('gold', 2))
        # tabard front/back panel
        c.rect(30, 38 + bob, 37 + sw, 50 + bob, 'navy', 1)
        c.flat(30, 49 + bob, 37 + sw, 50 + bob, col('gold', 2))
        # torso
        c.rect(26, 27 + bob, 37, 39 + bob, 'stone', 3)
        c.flat(26, 38 + bob, 37, 39 + bob, col('gold', 2))
        c.flat(33, 29 + bob, 36, 30 + bob, col('stone', 4))
        # pauldron
        c.rect(27, 25 + bob, 34, 31 + bob, 'stone', 3)
        c.flat(27, 25 + bob, 34, 25 + bob, col('gold', 3))
        # head
        c.rect(27, top + bob, 36, top + 8 + bob, 'stone', 3)
        c.flat(27, top + 2 + bob, 36, top + 2 + bob, col('gold', 3))
        c.flat(33, top + 3 + bob, 36, top + 7 + bob, col('skin', 1))
        c.flat(33, top + 3 + bob, 33, top + 7 + bob, col('skin', 2))
        c.flat(34, top + 4 + bob, 35, top + 4 + bob, col('hair', 0)); c.px(35, top + 4 + bob, col('rune', 3))
        c.flat(32, top + 6 + bob, 36, top + 8 + bob, col('hair', 1))
        c.flat(27, top + 3 + bob, 32, top + 8 + bob, col('stone', 2))
        c.flat(31, top - 1 + bob, 32, top - 1 + bob, col('gold', 3))
        # near arm + hammer
        na = int(round(3 * s))
        hx = 33 + na
        c.rect(30 + na, 31 + bob, 33 + na, 40 + bob, 'stone', 2, hi=False)
        hammer(c, hx + 3, 22 + bob, rune=True)
        c.rect(hx - 1, 40 + bob, hx + 3, 43 + bob, 'skin', 1, hi=False)
    im = outline(c.im)
    if dirn == 'W': pass
    return im

def build(out):
    os.makedirs(out, exist_ok=True)
    sheet = Image.new('RGBA', (CELL * 8, CELL * 4), (0, 0, 0, 0))
    gifs = {}
    for r, dn in enumerate(['N', 'E', 'S', 'W']):
        src = 'E' if dn == 'W' else dn
        frs = []
        for i in range(8):
            f = frame_dir(src, i / 8)
            if dn == 'W': f = f.transpose(Image.FLIP_LEFT_RIGHT)
            sheet.paste(f, (i * CELL, r * CELL)); frs.append(f)
        gifs[dn] = frs
    sheet.save(os.path.join(out, 'strider_walk.png'))
    sheet.resize((CELL * 8 * 4, CELL * 4 * 4), Image.NEAREST).save(os.path.join(out, 'strider_walk_x4.png'))
    # height / width stats
    bb = sheet.crop((0, 2 * CELL, CELL, 3 * CELL)).getbbox()
    json.dump({'cell': [CELL, CELL], 'frames': 8, 'rows': ['N', 'E', 'S', 'W'], 'bbox_S0': bb, 'height': bb[3] - bb[1], 'width': bb[2] - bb[0]}, open(os.path.join(out, 'meta.json'), 'w'))
    return bb

if __name__ == '__main__':
    print(build(sys.argv[1] if len(sys.argv) > 1 else 'out_strider'))
