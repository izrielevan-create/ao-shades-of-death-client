"""Rendered preview with the same layering as the client. python3 ao_v2_preview.py OUT img.png tileX tileY [dir frame lightframe]"""
import sys, os, json
import numpy as np
from PIL import Image
D = sys.argv[1]; m = json.load(open(os.path.join(D, 'map.json'))); T = 64
def rgba(p): return Image.open(p).convert('RGBA')
def render(hx, hy, dirn='S', fr=0, lf=0, vw=1280, vh=720, fogoff=0):
    w = rgba(os.path.join(D, 'base.png'))
    items = []
    for p in m['props']:
        n = p['n']; strip = os.path.join(D, 'props', n + '_strip.png')
        if os.path.exists(strip) and p.get('anim'):
            s = rgba(strip); ww = s.width // 3; k = (lf + int(p['x'] * 3)) % 3; im = s.crop((k * ww, 0, k * ww + ww, s.height))
        else: im = rgba(os.path.join(D, 'props', n + '.png'))
        if p.get('flip'): im = im.transpose(Image.FLIP_LEFT_RIGHT)
        items.append((p['y'], im, int(p['x'] * T - im.width / 2), int(p['y'] * T - im.height + 4)))
    fy = hy * T + 58; fx = (hx + .5) * T
    hs = rgba(os.path.join(D, 'strider', 'strider_walk.png')); row = {'N': 0, 'E': 1, 'S': 2, 'W': 3}[dirn]
    hf = hs.crop((fr * 128, row * 128, fr * 128 + 128, row * 128 + 128))
    wp = rgba(os.path.join(D, 'strider', 'strider_back_hammer.png')).crop((fr * 128, row * 128, fr * 128 + 128, row * 128 + 128))
    under = json.load(open(os.path.join(D, 'strider', 'meta.json')))['back_under'][dirn]
    cell = Image.new('RGBA', (128, 128), (0, 0, 0, 0))
    if under: cell.alpha_composite(wp); cell.alpha_composite(hf)
    else: cell.alpha_composite(hf); cell.alpha_composite(wp)
    hf = cell
    glow = rgba(os.path.join(D, 'light', 'hero_glow.png'))
    w.alpha_composite(glow, (int(fx - 100), int(fy - 95)))
    items.append((fy / T, hf, int(fx - 64), int(fy - 122)))
    for y, im, x, yy in sorted(items, key=lambda t: t[0]): w.alpha_composite(im, (x, yy))
    ov = rgba(os.path.join(D, 'light', 'night_%d.png' % lf)); ov = ov.resize((ov.width * 2, ov.height * 2), Image.NEAREST)
    w.alpha_composite(ov)
    fog = rgba(os.path.join(D, 'light', 'fog.png')).resize((1280, 720), Image.NEAREST)
    cx, cy = int(fx), int(fy - 40)
    x0 = max(0, min(w.width - vw, cx - vw // 2)); y0 = max(0, min(w.height - vh, cy - vh // 2))
    v = w.crop((x0, y0, x0 + vw, y0 + vh)); v.alpha_composite(fog); v.alpha_composite(rgba(os.path.join(D, 'light', 'vignette.png')))
    return v
if __name__ == '__main__':
    hx, hy = float(sys.argv[3]), float(sys.argv[4])
    render(hx, hy, *(sys.argv[5:6] or ['S'])).convert('RGB').save(sys.argv[2])
