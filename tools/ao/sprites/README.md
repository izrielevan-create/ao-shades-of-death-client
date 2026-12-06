# tools/ao/sprites: AI video to pixel-art sprite sheets

`ao_sprites.py` turns image-to-video clips (Grok Imagine, Kling, anything that keeps a locked camera on a flat
magenta background) into game sprite sheets. Pure local (numpy, Pillow, OpenCV, ffmpeg). No network, no credits.

    keyprep   still.jpg out.png      flatten a master still's background to exact #FF00FF (video-model input)
    palette   --stills S N E --out   ONE fixed palette per hero (k-means in Lab + pinned accents)
    build     --clips DIR --out DIR  key -> loop search -> register -> supersample -> palette vote-down -> 1px outline -> sheet
    preview   --sheet --out          walk-on-the-starter-map MP4/GIF + 4-facing GIF
    fakeclips --stills DIR --out DIR crude test clips from the stills (to test the script without a video model)

Defaults: 64x64 cell, figure 58 px tall, 8 frames per loop, about 37 colors, rows in OTClient direction order
(N, E, S, W). W is E flipped. Clips are named `<hero>_<S|N|E>_<cycle>.mp4`.

The recipe (draw angles, animate, loop, pixelate, mirror) follows Scenario's public "Iso Cycles" write-up and
its MIT skill (scenario-labs/skills). This code is our own.
