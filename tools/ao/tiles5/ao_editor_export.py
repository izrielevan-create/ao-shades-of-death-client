"""Export the Ao client (Ao.dat + 64px Ao.cwm) as a standard 8.60 Tibia.dat / Tibia.spr pair that map and object
editors read (OTS Creator, Remere's Map Editor, ObjectBuilder). Sprites are downscaled 64->32 for editor preview only;
sprite ids, item ids and the thing layout are identical, so a map saved by the editor loads unchanged in the Ao client
(which keeps drawing the 64px art).
usage: ao_editor_export.py <dir with Ao.dat, Ao.cwm, items.otb, items.xml> <out dir>"""
import struct, sys, io, os, shutil
from PIL import Image

DAT_860, SPR_860 = 0x4C2C7993, 0x4C220594

def read_cwm(path):
    d = open(path, 'rb').read()
    ver, n, n2 = struct.unpack_from('<BHI', d, 0); off = 7; meta = []
    for _ in range(n):
        o, ln = struct.unpack_from('<II', d, off); off += 8
        nl, = struct.unpack_from('<H', d, off); off += 2
        name = d[off:off + nl].decode(); off += nl
        meta.append((int(name), o, ln))
    base = off
    return {sid: d[base + o: base + o + ln] for sid, o, ln in meta}

def spr_bytes(img):
    """8.60 sprite: magenta key + RLE (transparent run, coloured run of RGB)."""
    px = img.load(); out = bytearray(); i = 0; total = 32 * 32
    def opaque(k): return px[k % 32, k // 32][3] >= 128
    while i < total:
        t = 0
        while i < total and not opaque(i): t += 1; i += 1
        if i >= total: break
        c = bytearray()
        while i < total and opaque(i):
            r, g, b, a = px[i % 32, i // 32]; c += bytes((r, g, b)); i += 1
        out += struct.pack('<HH', t, len(c) // 3) + c
    return b'\xff\x00\xff' + struct.pack('<H', len(out)) + bytes(out)

def main(src, dst):
    os.makedirs(dst, exist_ok=True)
    pngs = read_cwm(os.path.join(src, 'Ao.cwm'))
    n = max(pngs)
    blobs = []
    for sid in range(1, n + 1):
        im = Image.open(io.BytesIO(pngs[sid])).convert('RGBA')
        # premultiplied box downscale keeps edges clean
        im = im.resize((32, 32), Image.Resampling.BOX)
        blobs.append(spr_bytes(im) if im.getchannel('A').getbbox() else None)
    hdr = 6 + 4 * n; offs = []; body = bytearray(); cur = hdr
    for b in blobs:
        if b is None: offs.append(0); continue
        offs.append(cur); body += b; cur += len(b)
    with open(os.path.join(dst, 'Tibia.spr'), 'wb') as f:
        f.write(struct.pack('<IH', SPR_860, n)); f.write(struct.pack('<%dI' % n, *offs)); f.write(body)
    dat = bytearray(open(os.path.join(src, 'Ao.dat'), 'rb').read())
    dat[0:4] = struct.pack('<I', DAT_860)
    open(os.path.join(dst, 'Tibia.dat'), 'wb').write(dat)
    for f in ('items.otb', 'items.xml'):
        shutil.copy(os.path.join(src, f), os.path.join(dst, f))
    print('sprites', n, 'spr bytes', cur)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
