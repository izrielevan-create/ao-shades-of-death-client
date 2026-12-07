"""Writers for the Ao client data formats used by the v4 street (all plain, documented, RME-compatible containers):
  Ao.dat  - Tibia 8.60 thing-type layout (u16 sprite ids, patternZ present, no frame durations)
  Ao.cwm  - OTClient 'CWM' HD sprite container (64x64 PNG per sprite id; needs sprite-size: 64 in setup.otml)
  items.otb / items.xml - item-type table, server id == client id (contiguous from 100)
  *.otbm  - OpenTibia binary map, version 2, standard nodes (map data -> tile areas -> tiles -> items)."""
import struct, io
from PIL import Image

# ---------------------------------------------------------------- thing types
ATTR = dict(ground=0, onBottom=2, onTop=3, notWalkable=12, notMoveable=13, blockProjectile=14, light=21, dontHide=22,
            displacement=24, animateAlways=27, minimapColor=28)

class Thing:
    """one dat entry. frames[phase][pz][py][px][layer] -> PIL image of size (w*64, h*64)."""
    def __init__(self, w=1, h=1, phases=1, px=1, py=1, pz=1, layers=1, attrs=None, exact=None):
        self.w, self.h, self.phases, self.px, self.py, self.pz, self.layers = w, h, phases, px, py, pz, layers
        self.attrs = attrs or {}
        self.exact = exact or max(w, h) * 64
        self.images = {}            # (phase, z, y, x, layer) -> PIL RGBA (w*64 x h*64)
    def set(self, img, phase=0, x=0, y=0, z=0, layer=0):
        assert img.size == (self.w * 64, self.h * 64), (img.size, self.w, self.h)
        self.images[(phase, z, y, x, layer)] = img

class SpriteBank:
    def __init__(self):
        self.pngs = []; self.index = {}
    def add(self, tile):            # tile: 64x64 RGBA; returns sprite id (0 = fully transparent)
        if tile.getchannel('A').getbbox() is None: return 0
        raw = tile.tobytes()
        if raw in self.index: return self.index[raw]
        b = io.BytesIO(); tile.save(b, 'PNG', optimize=True)
        self.pngs.append(b.getvalue()); sid = len(self.pngs); self.index[raw] = sid; return sid
    def write_cwm(self, path):
        meta = io.BytesIO(); off = 0
        for i, p in enumerate(self.pngs, 1):
            name = str(i).encode()
            meta.write(struct.pack('<II', off, len(p))); meta.write(struct.pack('<H', len(name)) + name); off += len(p)
        with open(path, 'wb') as f:
            f.write(struct.pack('<BHI', 1, len(self.pngs), len(self.pngs)))
            f.write(meta.getvalue())
            for p in self.pngs: f.write(p)

def thing_bytes(t, bank):
    out = io.BytesIO()
    for k, v in t.attrs.items():
        code = ATTR[k]; out.write(struct.pack('<B', code))
        if k in ('ground', 'minimapColor'): out.write(struct.pack('<H', v))
        elif k == 'light': out.write(struct.pack('<HH', *v))
        elif k == 'displacement': out.write(struct.pack('<HH', *v))
    out.write(b'\xff')
    out.write(struct.pack('<BB', t.w, t.h))
    if t.w > 1 or t.h > 1: out.write(struct.pack('<B', min(255, t.exact)))
    out.write(struct.pack('<BBBBB', t.layers, t.px, t.py, t.pz, t.phases))
    blank = Image.new('RGBA', (t.w * 64, t.h * 64))
    for ph in range(t.phases):
        for z in range(t.pz):
            for y in range(t.py):
                for x in range(t.px):
                    for l in range(t.layers):
                        img = t.images.get((ph, z, y, x, l), blank)
                        for hh in range(t.h):
                            for ww in range(t.w):
                                cx, cy = t.w - 1 - ww, t.h - 1 - hh       # ww=0,hh=0 is the bottom-right cell
                                out.write(struct.pack('<H', bank.add(img.crop((cx * 64, cy * 64, cx * 64 + 64, cy * 64 + 64)))))
    return out.getvalue()

def write_dat(path, items, outfits, bank, signature=0x4A10A0A0):
    """items: list of Thing, ids 100.. ; outfits: list of Thing, ids 1.."""
    body = b''.join(thing_bytes(t, bank) for t in items) + b''.join(thing_bytes(t, bank) for t in outfits)
    with open(path, 'wb') as f:
        f.write(struct.pack('<IHHHH', signature, 99 + len(items), len(outfits), 0, 0)); f.write(body)

# ---------------------------------------------------------------- OT binary tree helpers
def esc(b):
    o = bytearray()
    for c in b:
        if c in (0xFD, 0xFE, 0xFF): o.append(0xFD)
        o.append(c)
    return bytes(o)
class Node:
    def __init__(self, type_, data=b''):
        self.type, self.data, self.children = type_, data, []
    def add(self, n): self.children.append(n); return n
    def bytes(self):
        o = bytearray(b'\xfe'); o += esc(bytes([self.type]) + self.data)
        for c in self.children: o += c.bytes()
        o += b'\xff'; return bytes(o)

OTB_FLAGS = dict(notWalkable=1 | 4, blockProjectile=2)      # BLOCK_SOLID|BLOCK_PATHFIND, BLOCK_PROJECTILE
def write_otb(path, n_items, groups=None, names=None, major=3, minor=20, build=1, attrs=None):
    """attrs: optional list of dat attr dicts (index = sid - 100): sets OTB flags, ALWAYSONTOP + topOrder and light"""
    groups = groups or {}; attrs = attrs or []
    desc = b'Ao: Shades of Death items (server id == client id)'.ljust(128, b'\0')
    root = Node(0, struct.pack('<I', 0) + struct.pack('<BH', 1, 140) + struct.pack('<III', major, minor, build) + desc)
    for i in range(n_items):
        sid = 100 + i      # group: 0 none, 1 ground, 2 container, ... (OTB item group)
        at = attrs[i] if i < len(attrs) else {}
        flags = 0; extra = b''
        for k, f in OTB_FLAGS.items():
            if at.get(k): flags |= f
        if not at.get('notMoveable') and 'ground' not in at and at: flags |= 64          # MOVEABLE
        top = 2 if at.get('onBottom') else (3 if at.get('onTop') else 0)
        if top: flags |= 1 << 13; extra += struct.pack('<BHB', 0x2B, 1, top)              # ALWAYSONTOP + TOPORDER
        if at.get('light'): extra += struct.pack('<BHHH', 0x2A, 4, *at['light'])          # LIGHT2 level, colour
        if 'ground' in at: extra += struct.pack('<BHH', 0x14, 2, at['ground'])           # SPEED
        root.add(Node(groups.get(sid, 0), struct.pack('<I', flags) + struct.pack('<BHH', 0x10, 2, sid) + struct.pack('<BHH', 0x11, 2, sid) + extra))
    with open(path, 'wb') as f:
        f.write(struct.pack('<I', 0)); f.write(root.bytes())

def write_items_xml(path, names):
    with open(path, 'w') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<items>\n')
        for sid in sorted(names):
            f.write('\t<item id="%d" name="%s" />\n' % (sid, names[sid].replace('"', "'")))
        f.write('</items>\n')

def write_otbm(path, width, height, tiles, desc='Ao: Shades of Death - v5 street', otb_major=3, otb_minor=20):
    """tiles: dict (x, y, z) -> [ground_id or None, item ids...] (absolute positions)."""
    root = Node(0, struct.pack('<IHHII', 2, width, height, otb_major, otb_minor))
    md = root.add(Node(2, struct.pack('<B', 1) + struct.pack('<H', len(desc)) + desc.encode()))
    areas = {}
    for (x, y, z), stack in tiles.items():
        areas.setdefault((x & ~0xFF, y & ~0xFF, z), []).append((x, y, stack))
    for (ax, ay, az), lst in sorted(areas.items()):
        area = md.add(Node(4, struct.pack('<HHB', ax, ay, az)))
        for x, y, stack in sorted(lst, key=lambda t: (t[1], t[0])):
            g = stack[0]
            data = struct.pack('<BB', x - ax, y - ay)
            if g: data += struct.pack('<BH', 9, g)
            tn = area.add(Node(5, data))
            for it in stack[1:]: tn.add(Node(6, struct.pack('<H', it)))
    with open(path, 'wb') as f:
        f.write(b'OTBM'); f.write(root.bytes())
