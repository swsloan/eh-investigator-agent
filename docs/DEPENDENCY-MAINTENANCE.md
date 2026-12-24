# Dependency and image maintenance

Phase 2 pins primary direct build inputs and locks the application's Node tree,
substantially reducing silent drift. OS packages and transitive dependencies
installed by third-party CLI/Python layers can still change, so clean builds,
scanner output, and SBOMs remain required review evidence. Pins were resolved
from the moving inputs on 2026-07-17 UTC and must be advanced through a reviewed
pull request.

## Reviewed direct inputs

| Input | Pin |
| --- | --- |
| Node base image | `node:26-slim@sha256:715e55e4b84e4bb0ff48e49b398a848f08e55daed8eb6a0ea1839ae53bc57583` |
| npm (overrides the base image's bundled npm) | `npm@11.18.0` — installed in `Dockerfile` |
| Graphiti base image | `zepai/knowledge-graph-mcp:standalone@sha256:460bafb39439d99ff001ea6ef03efbe0bd5d9e6afe2655edf926da4fd9df97c5` |
| FalkorDB image | `falkordb/falkordb:latest@sha256:9042fdc4e53f5390ca5a3993aa71506523970efb40ffb9a98e6a4b1a9a4f8862` |
| Embedding server image | `ghcr.io/ggml-org/llama.cpp:server@sha256:e10504c7f5c5bacece7e7e5957760eee53868642d853fe5ecfe8611065929a24` |
| Pi CLI | `@earendil-works/pi-coding-agent@0.80.10` |
| Pi's private `cross-spawn` (replaces the copy Pi 0.80.10 pins) | `cross-spawn@7.1.2` — swapped in by `Dockerfile` after the Pi install |
| Claude Code CLI | `@anthropic-ai/claude-code@2.1.276` (kept at parity with `@anthropic-ai/claude-agent-sdk`; enforced by `scripts/check-cli-parity.js` in CI) |
| Graphiti Anthropic Python SDK | `anthropic==0.117.0` |
| Graphiti docstring parser | `docstring-parser==0.18.0` |
| Node packages | Exact top-level versions in `package.json`; complete tree in `package-lock.json` |
| WeasyPrint transitive floors | `pillow>=13.0.0`, `brotli>=1.2.1` in `requirements.txt` (pip is not watched by Dependabot) |
| PDF engine (WeasyPrint) | `weasyprint==68.0` in `requirements.txt` — the single source of truth for **both** local dev (`npm run setup:python`) and the Docker image (pip-installed over apt's native Pango/gdk-pixbuf/font stack; see below) |

The image digests are multi-architecture manifest digests supporting the
project's AMD64/ARM64 Docker paths. The package lockfile remains authoritative
for transitive Node dependencies and installations use `npm ci`.

**Why npm is pinned separately (2026-07-21; base bumped to node 26 2026-07-28).**
`node:26-slim` ships npm 11.17.0, whose bundled node-tar 7.5.16 still carries
**CVE-2026-59873** (CRITICAL, gzip-bomb DoS) — enough to fail the
`image-security` CRITICAL merge gate on every PR. (The prior `node:22-slim` base
had the same problem with npm 10.9.8 / tar 7.5.11.) npm 11.18.0 is the earliest
maintained line bundling the patched tar 7.5.19, and it is installed in the
`Dockerfile` before `npm ci` so the build and the shipped image agree. This also
cleared several HIGH findings (7 → 3). **Remove this override** once a
`node:26-slim` shipping fixed npm is published, and re-pin the base digest then.

**Why perl-base is upgraded in-layer (2026-09-15).** The pinned `node:26-slim`
ships `perl-base` 5.40.1-6, carrying three CRITICALs — CVE-2026-13221,
CVE-2026-42496, CVE-2026-8376 — fixed in Debian's 5.40.1-6+deb13u1 security
release. Bumping the base digest does **not** clear them: the current
`node:26-slim` (`sha256:14bf3eac…`) still ships the vulnerable build, verified
2026-09-15. So the `Dockerfile` runs a targeted `apt-get install --only-upgrade
perl-base` in the existing apt layer — named rather than a blanket `apt-get
upgrade`, so the change stays reviewable and the pinning doctrine holds.
Measured on a clean build: CRITICAL 3 → 0, HIGH 57 → 53. **Drop this** once a
`node:26-slim` ships the fixed perl and re-pin the base digest then.

**Why four more CRITICAL workarounds landed (2026-12-11).** A rescan with the
current Trivy database found 11 fixable CRITICALs in the application image that
the 2026-12-03 build did not clear, and the `image-security` gate failed on every
PR since. Each is handled at its source:

- **`libbrotli1` / `python3-brotli`** (CVE-2026-111497): added to a second named
  `apt-get install --only-upgrade` that runs after the main install, so it also
  catches packages the install pulled in. Same doctrine as `perl-base`.
- **Pillow 12.3.0** (five CVEs) and **Brotli 1.2.0** (CVE-2026-111497, the pip
  copy): floors in `requirements.txt`. WeasyPrint leaves both unbounded, and
  Dependabot has no pip entry here, so raise them by hand.
- **`proxy-addr` 2.0.7** (CVE-2026-90711, via Express) and **`cross-spawn`
  7.0.6** (CVE-2026-137199, via the MCP SDK): updated in `package-lock.json`
  within their existing ranges.
- **Pi's own `cross-spawn` 7.0.6**: Pi 0.80.10 pins it exactly, and every 0.x
  release keeps that pin; only Pi 1.x moves to 7.1.2. Rather than take a major
  backend upgrade under a CVE fix, the `Dockerfile` replaces Pi's private copy
  with `cross-spawn@7.1.2` (same three dependencies, same API) via `npm pack`,
  after asserting the copy it replaces is still 7.0.6, and checks `pi --version`.
  **Drop this** when the Pi pin moves to 1.x.

**Why WeasyPrint is pip-installed over apt in the image (2026-07-30).** Debian's
`weasyprint` apt package is stale (62.x); its first-generation CSS Grid
implementation mis-sizes `fr`/`repeat()` tracks and collapses grid-based
investigation reports into tall single-column stacks (a 6–7pp report rendered as
12pp). The `Dockerfile` still apt-installs `weasyprint` for its native runtime
closure (Pango, gdk-pixbuf, fontconfig+fonts, libffi, image libs), then
`pip install -r requirements.txt` overlays the pinned modern WeasyPrint
(`weasyprint==68.0`, Grid mature), which shadows the apt binary on `PATH`
(`/usr/local/bin` before `/usr/bin`) and in `python3 -m weasyprint`. **To bump:**
change the single pin in `requirements.txt` (dev and image both read it) and
rebuild. **Drop the pip overlay** once a Debian base ships WeasyPrint ≥68.
`lib/pdf-render.py` depends on the `URLFetcher` / `URLFetcherResponse` API that
68 introduced and is the mitigation for CVE-2026-49452, so after a bump run its
tests in the rebuilt image:
`docker run --rm --network none -e EH_REQUIRE_WEASYPRINT=1 --entrypoint node <image> --test lib/pdf-export.test.js`.

**Why graphiti's OS packages are upgraded in-layer (2026-07-28).** The pinned
`zepai/knowledge-graph-mcp:standalone` base is a stale Debian 12: Trivy flagged
4 CRITICAL (libgnutls30, libssl3, openssl — TLS libs) plus OS-level HIGHs. Since
we don't control that base, `graphiti/Dockerfile` runs `apt-get upgrade -y`
right after `FROM` to pull the fixed security releases in place — verified to
clear all 4 CRITICAL (HIGH 44 → 21; the residual are Python-venv deps that apt
can't touch, tracked in issue #43). **Drop this layer and re-pin** once upstream
publishes a refreshed `:standalone`.

**Runtime-downloaded input — embedding model (pinned + verified).** The
`embeddings-init` service in `docker-compose.yml` downloads
`nomic-embed-text-v1.5.f16.gguf` (~274 MB) into the `embed_models` volume on
first run. It is pinned to an immutable HuggingFace commit revision (not `main`)
and its sha256 is verified before install; a mismatch fails the container. The
pin lives in that service's environment:

| Field | Value |
| --- | --- |
| `MODEL_REPO` | `nomic-ai/nomic-embed-text-v1.5-GGUF` |
| `MODEL_REVISION` | `0188c9bf409793f810680a5a431e7b899c46104c` |
| `MODEL_SHA256` | `f7af6f66802f4df86eda10fe9bbcfc75c39562bed48ef6ace719a251cf1c2fdb` |

To advance: bump `MODEL_REVISION`, download once, and replace `MODEL_SHA256`
with the new file's `sha256sum` (equals the file's Git-LFS `oid` at that
revision). Replaced the Ollama image (removed 2026-07-20): it was 7.03 GB, of
which 3.5 GB was GPU (CUDA/JetPack) runtimes that cannot execute on this
project's CPU-only Docker paths.

## Automated review

Dependabot checks npm, Docker, the Graphiti Dockerfile, and GitHub Actions each
week. `.github/workflows/security-supply-chain.yml` then:

1. reviews dependency changes on pull requests;
2. verifies every bundled excli artifact checksum;
3. builds both application images;
4. reports fixable HIGH/CRITICAL container findings as JSON without blocking initially;
5. generates SPDX JSON SBOMs for both images and uploads them as artifacts.

Scanner and SBOM tool containers are themselves pinned by manifest digest in
`scripts/security-scan.sh` and `scripts/generate-sbom.sh`. Workflow actions are
pinned to full commit SHAs with their release major noted in comments;
Dependabot proposes reviewed SHA updates.

Trivy reports are stored under `artifacts/security/`; SPDX SBOMs are stored
under `artifacts/sbom/`. Both directories are ignored locally and uploaded by
CI. The Trivy database cache lives under ignored `.runtime/` state and is reused
between image scans.

### Initial report-only baseline

The 2026-07-17 scan reported 17 unique fixable HIGH/CRITICAL findings in the
application image and 32 in the Graphiti image. Application findings are
concentrated in the bundled `excli` Go binary plus two Node runtime findings;
the Debian application layer itself reported none at those severities. Graphiti
findings are inherited from its pinned Debian base, Python environment, and
bundled `uv` binaries. Counts can change as vulnerability databases are revised,
so the JSON artifacts—not these historical numbers—are the review source.

The scan remains non-blocking while those inherited findings are triaged. Do
not enable a blanket blocking threshold until each finding has an upgrade,
documented non-applicability, or time-bounded exception; otherwise every PR
would be blocked by pre-existing upstream debt.

## Updating a pin

1. Resolve the new version/digest from the publisher's registry and record why
   the update is needed.
2. Change one related input group per PR; do not mix unrelated upgrades.
3. Run `npm ci`, `npm run check`, `npm test`, `docker compose config`, and clean
   builds of the affected images.
4. Run `npm run security:scan` and `npm run sbom` after naming the built images
   `eh-investigator-agent:ci` and `eh-graphiti-mcp:ci`.
5. Exercise ExtraHop preflight, both agent backends, Graphiti extraction, and
   report generation when their dependencies changed.
6. Keep the old digest/version in the PR description so rollback is a one-line
   revert.

After the initial vulnerability baseline is triaged, set
`TRIVY_EXIT_CODE=1` in CI for an agreed blocking policy. Exceptions should name
the CVE, affected component, rationale, owner, and expiration date.
