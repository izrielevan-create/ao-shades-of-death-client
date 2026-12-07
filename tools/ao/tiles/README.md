# tools/ao/tiles: plaza tile + prop library (procedural, flat pixel art)

Everything is drawn in code with the locked palette (`tools/ao/palette/ao_palette.py`, rules in
`mmo-notes/art-direction/AO_PALETTE.md`): flat 2-3 tone shading, no noise, hard alpha, 1px outline.
32 px logical tiles, shown at 2x (64 px) in the client. Strider is `tools/ao/sprites/ao_strider_clean.py`
(40 px tall figure, 64 px cell).

    python3 ao_tiles.py OUT        floor/wall tiles, props, tavern + forge, base map, stepped light pools, night layer, map json
    python3 ../sprites/ao_strider_clean.py OUT   Strider walk sheet (N,E,S,W x 8 frames)
    python3 ao_export.py OUT       x2 PNGs into data/images/ao/plaza + generated modules/ao_menu/plaza_data.lua
    python3 ao_preview.py OUT img.png [hx hy]    rendered preview with the same layering the client uses

Layering in the client (testroom.lua): base map, strong colour pools, props + Strider (y-sorted), night layer (dark
with stepped holes at every light), weak colour pools on top. Test room keys: arrows/WASD walk, P autopilot tour.
