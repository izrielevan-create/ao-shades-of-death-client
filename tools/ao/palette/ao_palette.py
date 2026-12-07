"""Ao: Shades of Death - LOCKED palette (2026-12-06, approved look: round 3 variant A, ash and bone + color and light).

One source of truth. Sprites (ao_sprites.py), VFX (ao_vfx.py) and tiles (tools/ao/tiles/ao_tiles.py) all import this.
Rules:
  - Stone is ash grey + bone and covers about 70% of the screen. At night its two darkest steps are blue-tinted.
  - Wood is a warm 5-step brown. Cloth is muted teal / brick / mustard (3 tones each); navy is hero/banner cloth.
  - Lights are hard-edged tint pools (stepped, never soft): rune green, frost blue, lantern amber, forge ember.
  - Rune green glow is RESERVED for magic and equipped items. Nothing mundane is rune green.
  - 1px outline everywhere, hard alpha, no dithering, no noise.
"""
OUTLINE = (12, 9, 16)

RAMPS = {
    # base world: ash grey stone (night: first two steps blue-tinted) + bone for pale trim
    "stone":   [(14, 18, 30), (24, 30, 46), (48, 50, 62), (68, 71, 86), (94, 98, 114), (132, 136, 150)],
    "bone":    [(142, 130, 104), (196, 184, 152), (234, 224, 194)],
    # warm wood, 5 browns
    "wood":    [(36, 22, 14), (62, 38, 22), (96, 60, 30), (138, 90, 44), (182, 128, 64)],
    # cloth, 3 tones each
    "teal":    [(16, 48, 48), (30, 88, 84), (60, 140, 130)],
    "brick":   [(70, 22, 24), (124, 44, 38), (176, 76, 56)],
    "mustard": [(96, 66, 16), (160, 116, 28), (214, 170, 50)],
    "navy":    [(20, 30, 64), (36, 56, 110), (66, 96, 160)],          # hero cloth, banners
    # metal / hero materials (unchanged from the Strider ramps)
    "gold":    [(74, 48, 20), (118, 80, 30), (166, 118, 42), (212, 166, 66), (244, 210, 126)],
    "leather": [(40, 26, 18), (66, 44, 28), (98, 68, 42)],
    "skin":    [(96, 58, 42), (146, 92, 64), (192, 130, 94)],
    "hair":    [(36, 24, 18), (64, 42, 26)],
    "hay":     [(110, 82, 28), (170, 130, 48), (214, 176, 76)],
    # light colors (flame cores and the tint of their pools)
    "rune":    [(18, 72, 32), (42, 144, 52), (98, 232, 82), (196, 255, 156)],       # magic / equipped only
    "frost":   [(26, 40, 72), (44, 78, 130), (78, 128, 186), (138, 186, 226), (208, 234, 250)],
    "ember":   [(58, 14, 16), (112, 26, 20), (172, 54, 24), (222, 104, 34), (255, 170, 70), (255, 232, 160)],
}
# lantern amber = top of the gold ramp
LIGHTS = {
    "green": {"core": RAMPS["rune"][2],  "hi": RAMPS["rune"][3],  "tint": (98, 232, 82)},
    "blue":  {"core": RAMPS["frost"][3], "hi": RAMPS["frost"][4], "tint": (96, 150, 214)},
    "amber": {"core": RAMPS["gold"][4],  "hi": (255, 226, 150),   "tint": (248, 190, 84)},
    "ember": {"core": RAMPS["ember"][4], "hi": RAMPS["ember"][5], "tint": (232, 112, 40)},
}
# pool = 3 hard steps (outer, mid, inner): alpha of the tint over the floor
POOL_ALPHA = (0.17, 0.27, 0.40)
POOL_RADII = (1.0, 0.68, 0.36)        # fractions of the light radius

# Strider vote palette: (name, weight, ramp). Same material set as before + navy cloth.
STRIDER_RAMPS = [
    ("outline", 1.0, [OUTLINE]),
    ("steel", 1.0, [(20, 21, 27), (33, 34, 43), (48, 50, 62), (68, 71, 86), (94, 98, 114), (132, 136, 150)]),
    ("gold", 1.5, RAMPS["gold"]),
    ("leather", 0.8, RAMPS["leather"]),
    ("skin", 1.45, RAMPS["skin"]),
    ("hair", 1.4, RAMPS["hair"]),
    ("bone", 1.3, RAMPS["bone"]),
    ("rune", 1.8, RAMPS["rune"]),
    ("navy", 1.6, RAMPS["navy"]),
]

def all_colors():
    seen, out = set(), []
    for r in RAMPS.values():
        for c in r:
            if c not in seen: seen.add(c); out.append(c)
    if OUTLINE not in seen: out.insert(0, OUTLINE)
    return out

if __name__ == "__main__":
    import json, sys
    from PIL import Image
    out = sys.argv[1] if len(sys.argv) > 1 else "ao_palette.json"
    json.dump({"outline": OUTLINE, "ramps": RAMPS, "lights": LIGHTS, "pool_alpha": POOL_ALPHA, "pool_radii": POOL_RADII}, open(out, "w"), indent=1)
    cols = all_colors(); sw = Image.new("RGB", (16 * len(cols), 16))
    for i, c in enumerate(cols): sw.paste(c, (i * 16, 0, i * 16 + 16, 16))
    sw.save(out.replace(".json", ".png")); print(len(cols), "colors")
