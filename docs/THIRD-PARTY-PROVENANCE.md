# Third-party provenance and redistribution decisions

## ExtraHop CLI (excli) — fetched, not redistributed

**Redistribution rights: none granted.** The upstream repo
[ExtraHop/agent-cli](https://github.com/ExtraHop/agent-cli) is published with no
license — GitHub detects none, there is no `LICENSE`/`NOTICE`, and the
README/CHANGELOG carry no redistribution grant (a sibling repo, `agent-skills`,
*is* MIT, so the gap is deliberate). Under default copyright that is
all-rights-reserved, so this repository does **not** commit or redistribute the
binaries.

- **Official source:** `ExtraHop/agent-cli`, `dist/`, pinned to an immutable
  commit in `vendor/excli/source.env` (`EXCLI_REPO` / `EXCLI_COMMIT` /
  `EXCLI_VERSION`).
- **Retrieval:** `scripts/fetch-excli.sh` downloads the arch-matched archive
  from the pinned commit at build/install time and verifies it against the
  committed `excli_<version>_checksums.txt` (the sha256 trust anchor). The Docker
  build, the container entrypoint self-heal, and `scripts/bootstrap.sh` all use
  it; offline installs can supply the binary via `EXCLI_PATH`/`EXCLI_ARCHIVE`/a
  `vendor/` drop-in, or `EXCLI_URL` for an internal mirror.
- **Integrity check:** `npm run verify:vendor` fetches every release archive from
  the pinned source and confirms it matches the committed checksums, so a bad pin
  or a tampered anchor fails CI. This detects change/corruption but does not
  independently authenticate the publisher (the checksums come from the same
  source), which is an accepted limitation absent an upstream signature.

Not established by repository evidence (and not required for the fetch model,
but noted): an independent signature/attestation, and a formal redistribution
license. If ExtraHop later publishes a license or signed releases, record the
grant and trusted source here.

## Other bundled material

- Source Sans 3 retains the license stored beside the font files.
- **sigma.js** and **graphology** (both MIT) render the network topology map. They
  are exact-pinned npm dependencies served same-origin from `node_modules` via
  `express.static` aliases (`/vendor/sigma.min.js`, `/vendor/graphology.umd.min.js`)
  — the same pattern as marked/DOMPurify/highlight.js, and deliberately *not*
  committed blobs: npm dependencies stay covered by the lockfile, Dependabot,
  `dependency-review`, and the SPDX SBOM, whereas a checked-in bundle would bypass
  all four. `graphology-layout-forceatlas2` (MIT) is a server-only dependency —
  layout runs in Node and never ships to the browser.
- **`skills/agentic-attack-investigation/`** is adapted from ExtraHop's
  `extrahop-agentic-attack-investigation` skill (MIT, Copyright (c) 2026 ExtraHop
  Networks; the license is kept beside it as `LICENSE`). `command_channel.py`,
  `host_activity.py` and `pcap_http.py` are the upstream scripts with the REST
  `extract` mode removed and envelope-aware loading added; on the bundled samples
  their `load`/`analyze` output is identical to upstream's. Not carried over: the
  REST client `eh_api.py` and its credential setup, `api-queries.md` (restated for
  excli as `references/excli-queries.md`), and the standalone report renderer
  (`render_report.py`, `report-schema.md`, `report-template.html`), replaced by
  `investigation-reporting`.
- Vendor integration logos remain vendor trademarks and are used only for
  identification.
- Package and container component inventories are generated as SPDX SBOMs; see
  `docs/DEPENDENCY-MAINTENANCE.md`.
