# Ao: Shades of Death

![Ao: Shades of Death start screen](screenshots/start-screen.png)

**Ao: Shades of Death** is an old-school, free-to-play MMO that brings the world of Izriel
Bingaman's *Ao* novels to life: one permanent world, four classes (Wizard, Sorceress, Strider,
Warden), real danger, and no pay-to-win (cosmetics/premium only). It is built on the proven
Open Tibia stack: this repo is the game client, a fork of the MIT-licensed
[OTClient - Redemption](https://github.com/mehah/otclient), with every screen re-skinned in
original art. No CipSoft/Tibia sprites, logos or names ship in our screens, and the client's
optional auto-download of official Tibia assets is switched off.

**Status: pre-alpha 0.0.1. The front menus work. There is no game server yet.**

- **Client (this repo):** full OTClient source with upstream git history kept, Ao menus committed on top.
- **Server:** [ao-shades-of-death-server](https://github.com/izrielevan-create/ao-shades-of-death-server), the Canary (GPL-2.0) foundation, starting from an empty world.

| Character select (Sorceress lit) | Character select (Strider lit) |
|---|---|
| ![](screenshots/charselect-sorceress.png) | ![](screenshots/charselect-strider.png) |

## What works now

| Screen | What it does |
|---|---|
| **Start screen** | Full-screen title art with START GAME, SERVER SELECT, OFFLINE MODE, OPTIONS, QUIT. |
| **Server select** | Small list with one entry: `NA - Ao (coming soon)`. Choice is saved. |
| **Offline mode** | Shown but disabled ("Coming later"). See below. |
| **Options** | Opens the stock OTClient options window. |
| **Quit** | Closes the client. |
| **Character select** | Wizard, Sorceress, Strider, Warden. Switch with Left/Right arrows, by clicking a portrait, or the round class icons. The picked class lights up (full color, gold glow frame, lit ring); the others go dark and grey. Shows the class name and one line about it. Confirm says "Server not live yet" (pick is saved); Back returns to the start screen. Esc = Back, Enter = Confirm. |

## Where things are

```
modules/ao_menu/          <- our menus (Lua + OTUI). This is the new code.
  ao_menu.lua             start screen, server list, options, quit
  charselect.lua          character select (class list + light-up logic)
  *.otui                  screen layouts
art-source/               original art, full size (drop-in replace here)
data/images/ao/           images the client actually loads (built from art-source/)
tools/ao/build_menu_art.py rebuilds data/images/ao/ from art-source/
screenshots/              what the screens look like (captured from the real compiled client under Xvfb)
init.lua                  client name, Tibia asset auto-download turned OFF
modules/client/           small edit: start on our screen instead of the stock login
everything else           upstream OTClient (see UPSTREAM.md)
```

## Swapping in new art

1. Drop the new PNG into `art-source/` with the **same file name**
   (`18b-title-bg-clean.png`, `19-char-wizard.png`, `19-char-sorceress.png`,
   `19-char-strider.png`, `19-char-warden.png`).
2. Run `python3 tools/ao/build_menu_art.py` (needs Pillow). It rebuilds the dimmed
   copies and round icons too.
3. Restart the client.

Class names and descriptions live at the top of `modules/ao_menu/charselect.lua`.

## How to build and run (Linux)

Same as upstream OTClient (vcpkg + CMake):

```bash
sudo apt install build-essential cmake ninja-build git curl zip unzip tar pkg-config \
  autoconf autoconf-archive automake libtool libtool-bin libltdl-dev \
  libgl1-mesa-dev libglu1-mesa-dev libx11-dev libxcursor-dev libxi-dev libxinerama-dev libxrandr-dev
git clone https://github.com/microsoft/vcpkg && ./vcpkg/bootstrap-vcpkg.sh
export VCPKG_ROOT=$PWD/vcpkg
cmake --preset linux-release -DOPTIONS_ENABLE_CCACHE=OFF
cmake --build --preset linux-release --target otclient
cp build/linux-release/bin/otclient . 2>/dev/null || cp build/linux-release/otclient .
./otclient
```

Windows: use the `windows-release` preset in Visual Studio exactly as upstream documents
(`README-UPSTREAM-OTCLIENT.md`).

## Offline mode — why it's off, how it could work later

Launch plan is a single online world on an **NA server**, so the client connects there.
Offline mode would need a game server running on the player's own PC. The way to do it later:
bundle a trimmed Canary server build plus a local database (SQLite build or a portable
MariaDB) with the client, have OFFLINE MODE start it on `127.0.0.1:7171`, auto-create a
local account, then log in through the normal flow. That's a real project (packaging, a
separate save, no anti-cheat), so it stays "Coming later".

## Roadmap

1. Stand up the [Ao server](https://github.com/izrielevan-create/ao-shades-of-death-server) (NA) and point `AO_SERVERS` in `modules/ao_menu/ao_menu.lua` at it.
2. Wire START GAME / Confirm into the stock login + character list flow.
3. Replace the remaining stock windows and fonts with Ao-styled ones.
4. Original sprites/items (`.dat/.spr` or assets) — none ship yet; the client never downloads Tibia's.
5. Logo, menu music, window icon.

## License and credit

OTClient is MIT licensed — see `LICENSE` and `AUTHORS`. Built on
[mehah/otclient](https://github.com/mehah/otclient) ("OTClient - Redemption"), itself based on
[edubart/otclient](https://github.com/edubart/otclient). Ao-specific art in `art-source/` and
`data/images/ao/` is original work for Ao: Shades of Death and is not covered by the MIT grant
unless stated otherwise.
