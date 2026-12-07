"""3-frame flicker strips by palette-ramp cycling on fire pixels (crisp, no geometry change)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'palette'))
from ao_palette import RAMPS
OUT = sys.argv[1]
def strip(name, ramp, selector, deltas):
    im = np.array(Image.open(os.path.join(OUT, 'props', name + '.png')).convert('RGBA'))
    h, w, _ = im.shape
    r = np.array(RAMPS[ramp], np.int32)
    px = im[..., :3].astype(np.int32)
    d = ((px[:, :, None, :] - r[None, None]) ** 2).sum(-1); idx = d.argmin(-1); dist = d.min(-1)
    mask = selector(im, dist) & (im[..., 3] > 0)
    frames = []
    ys = np.arange(h)[:, None] * np.ones((1, w), int)
    for k in range(3):
        o = im.copy()
        shift = deltas(ys, k)
        ni = np.clip(idx + shift, 0, len(r) - 1)
        o[mask] = np.concatenate([r[ni][mask], im[..., 3:][mask]], axis=-1).astype(np.uint8)
        frames.append(Image.fromarray(o, 'RGBA'))
    s = Image.new('RGBA', (w * 3, h)); [s.paste(f, (i * w, 0)) for i, f in enumerate(frames)]
    s.save(os.path.join(OUT, 'props', name + '_strip.png')); return (w, h)
def ripple(ys, k):
    return np.where(k == 1, (ys % 4 < 2).astype(int), np.where(k == 2, -(ys % 4 >= 2).astype(int), 0))
sz = {}
top = lambda im, dist: np.arange(im.shape[0])[:, None] < im.shape[0] * 0.5
sz['torch_green'] = strip('torch_green', 'rune', lambda im, dist: (dist < 6000) & top(im, dist) & (im[..., 1] > im[..., 0] + 25), ripple)
sz['torch_blue'] = strip('torch_blue', 'frost', lambda im, dist: (dist < 6000) & top(im, dist) & (im[..., 2] > im[..., 0] + 50), ripple)
# lantern glass (orange pixels)
def amber(im, dist): return (im[..., 0] > 170) & (im[..., 1] > 90) & (im[..., 2] < 130)
sz['lantern'] = strip('lantern', 'ember', amber, ripple)
# forge fire
def fire(im, dist):
    ys = np.arange(im.shape[0])[:, None]
    return (im[..., 0] > 150) & (im[..., 2] < 110) & (im[..., 0] > im[..., 1] + 30) & (ys > im.shape[0] * 0.5)
sz['forge'] = strip('forge', 'ember', fire, ripple)
print(sz)
