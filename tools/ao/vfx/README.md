# Ao: Shades of Death - VFX sheets (first pass)

Five effects, all drawn locally and free. No paid tool, credit, key or account. Original art only, no CipSoft/Tibia assets.

## License and credits
- **Pixel VFX Codex** by 888wing, MIT (https://github.com/888wing/pixel-vfx-codex). Licence text: `LICENSE-pixel-vfx-codex.txt`.
  - Effect designs: **00GameDevs** VFX library (https://00gamedevs.com/), MIT, (c) 00GameDevs (@00vchannel).
  - Rendering rules: **pixel-plays** by Amir Mushich (https://github.com/amirmushichge/pixel-plays), MIT.
- Rendered with the **pixelkiln** CLI (MIT, https://github.com/gfargo/pixelkiln) using `--lib codex`, which runs on this machine and sends nothing. Its paid PixelLab path was not used.
- Our own work: the palette remap, frame splitting, direction variants and the game code (`tools/ao/vfx/ao_vfx.py` in the client repo).

## What is here
| Effect | Codex id | Camera | Sheet | Cell (1x) | Frames @ fps |
|---|---|---|---|---|---|
| Fireball in flight (faces E, head at anchor) | fireball | 2D | `fireball_fly_sheet.png` | 53x22 | 6 @ 16 (loop) |
| Fireball impact | fireball | 2D | `fireball_hit_sheet.png` | 53x67 | 16 @ 16 |
| Melee slash (swing 1, arc opens left, hero faces E) | weapon-smear, **caster removed**, size 1.35 | 2D | `slash_sheet.png` | 60x54 | 6 @ 20 |
| Heal (ground sigil + motes) | healing-field | 2D | `heal_sheet.png` | 70x68 | 45 @ 16 |
| Shield (bubble, size 1.5) | aegis-weave | 2D | `shield_sheet.png` | 120x85 | 37 @ 16 |
| Area spell: burning ground | burning-ground | 2D | `burning_ground_sheet.png` | 77x71 | 47 @ 16 |

- `*_sheet.png`: 1x grid, row-major, transparent. `*_sheet_x2.png`: nearest-neighbour 2x (what the client loads). `*.json`: cell size, columns, frame count, fps, anchor (pixel inside the cell where the effect is "planted"). `*.gif`: preview.
- `ao-vfx-testroom-capture.mp4`: the effects cast in the client test room.
- `recipes/`: the pixelkiln `.vfx.json` recipes (render the same pixels again) and the one patch we applied. `raw-codex-renders/`: untouched renders before the Ao palette.

## Camera pick
**2D** (front-on oblique, flat colour bands, hard 1px outlines, 160x100 buffer). The Strider is a flat front/side sprite with a dark outline, not an isometric diamond, so the 2D camera is the match. 2.5D has softer dithered shading and a fixed 30-degree iso angle; it looks richer on its own, but I judged it from render sheets and did not test it in the client next to the Strider.

## Palette
Every pixel is remapped (CIE Lab nearest, lightness weighted) to a per-effect subset of the Strider's 27-colour material palette (steel, gold, leather, bone, rune green) plus two VFX-only extension ramps: **ember** (4 reds/oranges) and **frost** (5 blues). Fire uses gold+ember+leather+bone with steel for smoke; heal uses the rune ramp; shield and slash use steel+frost+bone. Alpha is hard (no soft edges).

## Rebuild
```
cd <work dir>; npm i pixelkiln github:888wing/pixel-vfx-codex
npx pixelkiln vfx --lib codex --effect fireball --camera 2d --out cand/fireball_2d
npx pixelkiln vfx --lib codex --effect healing-field --camera 2d --out cand/healing-field_2d
npx pixelkiln vfx --lib codex --effect aegis-weave --camera 2d --tune size=1.5 --out cand/shield_big
npx pixelkiln vfx --lib codex --effect burning-ground --camera 2d --out cand/burning-ground_2d
# slash: apply recipes/weapon-smear-no-caster.patch first
npx pixelkiln vfx --lib codex --effect weapon-smear --camera 2d --tune size=1.35 --out cand/smear_big
python3 tools/ao/vfx/ao_vfx.py build --src cand --out out
python3 tools/ao/vfx/ao_vfx.py game --out out --images data/images/ao/vfx --lua modules/ao_menu/vfx_data.lua
```
