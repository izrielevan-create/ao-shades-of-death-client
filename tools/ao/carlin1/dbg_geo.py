import numpy as np, sys
from PIL import Image
import carlin_geo as G
S = 6
cam = int(sys.argv[1]) if len(sys.argv) > 1 else 6
img = np.zeros((G.H * S, G.W * S, 3), np.uint8)
COL = {7: (40, 70, 40), 6: (70, 120, 60), 5: (120, 160, 90), 4: (170, 190, 140)}
rb = {z: G.band(z, 2.01) for z in (5, 6, 7)}; sw = {z: G.band(z, 3.01) for z in (5, 6, 7)}
for z in (7, 6, 5, 4):
    off = z - cam            # lower floors draw shifted down-right
    for (x, y) in G.tiles_of(G.G[z]):
        c = COL[z]
        if z == 7 and G.at(G.HOLLOW, x, y): c = (35, 28, 30)
        if z in sw and G.at(sw[z], x, y): c = (170, 160, 140)
        if z in rb and G.at(rb[z], x, y): c = (200, 190, 170)
        if z == 5 and G.at(G.SQUARE, x, y): c = (225, 205, 160)
        if G.at(G.FACE[z], x, y): c = (90, 85, 90)
        if z == 5 and G.at(G.W5, x, y) and not G.at(G.S5, x, y): c = (150, 140, 135)
        if z == 4 and G.at(G.W4, x, y): c = (110, 100, 100)
        if G.at(G.ARCH, x, y) and z == 5: c = (160, 110, 80)
        if (x, y, z) in G.RAMPSET: c = (220, 60, 50)
        if (x, y, z) in G.TOPSET: c = (240, 140, 60)
        if z == 4 and G.at(G.bld_mask(G.TEMPLE), x, y): c = (45, 35, 60)
        if z == 5 and G.at(G.bld_mask(G.DEPOT), x, y): c = (120, 90, 60)
        X, Y = (x - G.XMIN + off) * S, (y - G.YMIN + off) * S
        if 0 <= X < G.W * S - S and 0 <= Y < G.H * S - S:
            img[Y:Y + S, X:X + S] = c
            if G.WALK[z][y - G.YMIN, x - G.XMIN]: img[Y + 2:Y + 4, X + 2:X + 4] = (255, 255, 255)
Image.fromarray(img).save('/workspace/mmo-notes/tiles/carlin1/dbg/geo_cam%d.png' % cam)
print({z: int(G.G[z].sum()) for z in G.G}, {z: int(G.WALK[z].sum()) for z in G.WALK})
