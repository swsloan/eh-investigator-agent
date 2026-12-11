FROM node:26-slim@sha256:715e55e4b84e4bb0ff48e49b398a848f08e55daed8eb6a0ea1839ae53bc57583

# node:26-slim ships npm 11.17.0, whose bundled node-tar (7.5.16) still carries
# CVE-2026-59873 (CRITICAL, gzip-bomb DoS) — this trips the image-security merge
# gate. npm 11.18.0 is the earliest maintained line bundling the patched tar
# 7.5.19; it is applied before `npm ci` so the build and the shipped image use
# the same npm (npm 11 needs Node >= 22.9, satisfied by the base). Revisit when a
# node:26-slim carrying fixed npm is published — see docs/DEPENDENCY-MAINTENANCE.md.
RUN npm install -g npm@11.18.0 && npm --version

ENV NODE_ENV=production \
    HOST=0.0.0.0 \
    PORT=3100 \
    # Claude Code backend: the app drives Claude Code in bypassPermissions mode,
    # which Claude Code refuses to run as root unless IS_SANDBOX=1 signals a
    # contained environment (verified: clears the root guard). CLAUDE_CONFIG_DIR
    # consolidates all Claude state (config + OAuth credentials + sessions) into
    # one directory so a single mounted volume persists the login.
    IS_SANDBOX=1 \
    CLAUDE_CONFIG_DIR=/root/.claude

# Non-root agent worker (#97). The control plane runs as root and, in the hardened
# profile, drops to this UID when it spawns the agent (Claude/Pi CLI) as a child
# process — so a worker shell cannot read the root control plane's /proc/1/environ
# or the root-owned /app/data/secrets.json. The Pi/Claude auth volumes are re-homed
# under /home/worker (see docker-compose.hardened.yml) and chowned to `worker` by
# the entrypoint on first hardened start. Harmless in the default local profile:
# the control plane stays root and never lowers a child, so the user is unused.
RUN groupadd --gid 10001 worker \
    && useradd --uid 10001 --gid 10001 --home-dir /home/worker --create-home --shell /usr/sbin/nologin worker \
    && mkdir -p /home/worker/.claude /home/worker/.pi \
    && chown -R worker:worker /home/worker

WORKDIR /app

# tshark: recommended for parsing PCAPs downloaded from ExtraHop (not used for
# live capture, so no setuid/cap_net_raw grant is needed).
# ca-certificates/curl/tar: HTTPS + archive handling.
# weasyprint (apt) is installed for its NATIVE runtime closure only — Pango,
# gdk-pixbuf, fontconfig+fonts, libffi, image libs — which the current WeasyPrint
# reuses. The apt package itself is stale (Debian ships 62.x, whose first-gen CSS
# Grid mis-sizes fr/repeat() tracks and collapses grid-based reports to tall
# single-column stacks). The pip step below overlays the pinned modern WeasyPrint
# (requirements.txt) so grid-heavy reports render correctly; pdf-export.js finds it
# on PATH (`/usr/local/bin` precedes `/usr/bin`). See docs/DEPENDENCY-MAINTENANCE.md.
# NOTE: the Wireshark GUI is intentionally omitted — the "Open in Wireshark"
# feature launches a desktop app and is meaningless in a headless container;
# its preflight check is optional and will simply report unavailable.
# perl-base is upgraded explicitly: the pinned node:26-slim ships 5.40.1-6, which
# carries three CRITICALs (CVE-2026-13221, CVE-2026-42496, CVE-2026-8376) fixed in
# 5.40.1-6+deb13u1. Bumping the base digest does NOT help — the current
# node:26-slim still ships the vulnerable build — so the security release has to
# be pulled in here, the same approach graphiti/Dockerfile already takes for its
# stale base. Named rather than a blanket `apt-get upgrade` so the change stays
# reviewable and the pin doctrine holds. Drop this once a node:26-slim ships the
# fix; see docs/DEPENDENCY-MAINTENANCE.md.
# libbrotli1 / python3-brotli are named for the same reason: the build that the
# weasyprint closure pulls in (1.1.0-2+b7) carries CVE-2026-111497 (CRITICAL,
# out-of-bounds write in the decoder), fixed in 1.1.0-2+deb13u1. The second
# --only-upgrade runs after the install so it also catches packages the install
# step itself brought in, not just ones already in the base.
RUN echo "wireshark-common wireshark-common/install-setuid boolean false" | debconf-set-selections \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade perl-base \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       ca-certificates curl tar tshark weasyprint python3-pip jq \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade \
       libbrotli1 python3-brotli \
    && rm -rf /var/lib/apt/lists/*

# Overlay the pinned current WeasyPrint over apt's native stack so CSS Grid renders
# (Debian's 62.x Grid is broken). requirements.txt is the single source of truth for
# both this image and local dev (`npm run setup:python`), so they cannot drift.
# --break-system-packages is required on Debian (PEP 668); --ignore-installed avoids
# trying to uninstall apt's dpkg-managed weasyprint (which has no pip RECORD) — the
# pip build lands in /usr/local, which precedes apt's dist-packages on both PATH and
# sys.path, so `weasyprint` and `python3 -m weasyprint` both resolve to 68.0. Deps
# ship as manylinux wheels (no compiler needed).
COPY requirements.txt ./
RUN pip3 install --break-system-packages --ignore-installed --no-cache-dir -r requirements.txt \
    && weasyprint --version \
    && python3 -m weasyprint --version

# Both backends are installed so either can be selected in Settings:
#   - Pi           (@earendil-works/pi-coding-agent, provides the `pi` CLI)
#   - Claude Code  (@anthropic-ai/claude-code, provides the `claude` CLI; the
#                   app runs it via @anthropic-ai/claude-agent-sdk from deps)
# Provider auth for each is per-user and NOT baked into the image — it lives in
# the mounted volumes (~/.pi and ~/.claude). Log in once per backend you use:
#   docker compose run --rm -it eh-investigator pi        (then /login)
#   docker compose run --rm -it eh-investigator claude    (then /login)
# Node 22.19+ is required for current Pi releases.
# Pi installs cleanly with --ignore-scripts. Claude Code must run its
# postinstall to fetch its platform-native binary, so install it separately
# without --ignore-scripts.
# Pi 0.80.10 pins cross-spawn to exactly 7.0.6 (CVE-2026-137199, CRITICAL), and
# every 0.x release keeps that pin; only Pi 1.x moves to 7.1.2, which is a major
# backend upgrade of its own. Until then, swap Pi's private copy for 7.1.2: same
# dependency set (which, path-key, shebang-command), same API, fetched with
# `npm pack` so the registry integrity is checked. `pi --version` proves the CLI
# still loads. Drop this when the Pi pin moves to 1.x; see
# docs/DEPENDENCY-MAINTENANCE.md.
RUN npm install -g --ignore-scripts @earendil-works/pi-coding-agent@0.80.10 \
    && PI_MODULES="$(npm root -g)/@earendil-works/pi-coding-agent/node_modules" \
    && test "$(node -p "require('$PI_MODULES/cross-spawn/package.json').version")" = 7.0.6 \
    && npm pack --silent --pack-destination /tmp cross-spawn@7.1.2 \
    && rm -rf "$PI_MODULES/cross-spawn" && mkdir "$PI_MODULES/cross-spawn" \
    && tar -xzf /tmp/cross-spawn-7.1.2.tgz -C "$PI_MODULES/cross-spawn" --strip-components=1 \
    && rm /tmp/cross-spawn-7.1.2.tgz \
    && pi --version \
    && npm install -g @anthropic-ai/claude-code@2.1.276 \
    && claude --version

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY . .

# Fail the build early if the Claude Agent SDK's arch-native CLI binary did not
# install (e.g. optional deps were dropped). This validates the BUILD arch; the
# entrypoint re-checks the RUN arch to catch a build-arch != run-arch mismatch.
RUN node scripts/check-claude-native.js --build

# excli is NOT redistributed in this repo (ExtraHop/agent-cli grants no
# redistribution rights). Fetch the arch-matched release from the pinned upstream
# source and verify it against the committed checksums at build time — see
# vendor/excli/source.env and scripts/fetch-excli.sh. Needs network + curl.
RUN set -eux; \
    chmod +x excli-interface start.sh scripts/*.sh; \
    bash scripts/fetch-excli.sh bin/excli; \
    ./bin/excli -version >/dev/null 2>&1 || ./bin/excli -help >/dev/null

EXPOSE 3100

ENTRYPOINT ["./scripts/docker-entrypoint.sh"]
CMD ["node", "server.js"]
