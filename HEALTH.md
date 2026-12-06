# Foundation health check — 2026-12-06

Server repo and full findings: [ao-shades-of-death-server/HEALTH.md](https://github.com/izrielevan-create/ao-shades-of-death-server/blob/main/HEALTH.md).

| Check | Result |
|---|---|
| Compile (vcpkg + CMake, `linux-release`) | **Pass** on Debian 13 x86-64. |
| Runs | **Yes** (Xvfb + Mesa llvmpipe). Ao start screen, server select, options, character select, quit all work. |
| Upstream drift | Fork equals mehah/otclient `0ddb025` (2026-12-02). 0 commits behind. |
| Connect to local Ao server | TCP connect + login packet reach the server on `127.0.0.1:7171`; server closes because the client has no game-asset set for the protocol yet. Expected until Ao has its own assets. |

## Risks in the client

1. **Login RSA is the public OpenTibia key** (`OTSERV_RSA` in `modules/gamelib/const.lua`). Pair it
   with our own server key before any public server.
2. **"Remember password"** stores the account/password XOR'd with the machine UUID and base64'd
   (`g_crypt.encrypt`). That's obfuscation, not encryption. Consider removing "stay logged in" or
   moving to session tokens.
3. **Tibia asset auto-download** (`Services.clientAssets`) is OFF in `init.lua`. Keep it off.
4. Upstream GitHub Actions workflows are in the tree; Actions are disabled on this repo.

## Dependencies (vcpkg baseline 9eec002, 2026-10-16; compared with vcpkg master 2026-12-05)

Behind latest port: cpp-httplib 0.59.0 (latest 0.69.0), ixwebsocket 12.0.1 (13.0.0), asio 1.32.0
(1.38.2), libpng 1.6.58 (1.6.59), freetype 2.14.3 (2.15.0), liblzma 5.8.4 (5.8.5), luajit
2026-10-14 (2026-11-19). Others current (openssl 3.6.5, abseil, fmt, spdlog, pugixml, protobuf
6.33.4 pinned by upstream). Recommendation: take these when upstream bumps its baseline. Re-check
cpp-httplib first, since it's the network-facing one.
