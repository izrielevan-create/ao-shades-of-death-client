# Upstream

This client is a fork of **OTClient - Redemption** (mehah/otclient), MIT licensed.

- Upstream repo: https://github.com/mehah/otclient
- Forked from commit: `0ddb025a37749a23ac635169f8651d74ad289e68` (2026-12-02)
- Original project: https://github.com/edubart/otclient
- License: see `LICENSE` (MIT, unchanged). Upstream authors: see `AUTHORS`.
- The upstream README is kept as `README-UPSTREAM-OTCLIENT.md`.

Why mehah/otclient and not OTClientV8: both are MIT, but mehah/otclient was pushed to on
2026-12-02 and is actively maintained (Linux/Windows/macOS/Android/browser builds, Canary
support), while OTCv8/otclientv8's last push was 2023-02-26.

To pull upstream fixes later (plain version: "grab their newest code and merge it into ours"):

    git remote add upstream https://github.com/mehah/otclient.git
    git fetch upstream
    git merge upstream/main   # expect to resolve a few conflicts in init.lua / modules/client
