# Discovery Methodology

Run every approach below per sensor, then merge and reconcile as `../SKILL.md` *Establish environment context* says.

Operations below are `./excli-interface` tools (`search_devices`, `search_records`, `execute_metric_query`, …). Run `./excli-interface TOOL -help` before a tool's first use; tool help wins over this file if they conflict.

---

## Prerequisites — establish environment context first

Run these before discovering specific applications. They prevent false conclusions from incomplete data.

### Phase 1: Infrastructure baseline

Infrastructure baseline and existing groups: `../SKILL.md` *Establish environment context*. Inspect a group's membership with `list_devices_in_devicegroup`. Administrator-defined *Application objects* are not exposed through `./excli-interface`, so this app cannot list them; ask the user whether the application is already modeled as one before recommending it.

### Phase 2: Discovery mode awareness (L2 vs L3)

Gateway aggregation and the L3 / Remote Discovery recommendation: `../SKILL.md` *Establish environment context*, and `../../extrahop-excli/references/architecture/device-discovery.md`.

### Phase 3: Decryption verification

The `ssl_server:connected` vs `http_server:req` check is in `../SKILL.md` *Establish environment context*; run it before Approach 2 or 3. When recommending the fix, name the route: the **ExtraHop Session Key Forwarder** on the servers, or **F5 LTM / Citrix ADC session-key forwarding** where a load balancer terminates TLS. Fall back to TLS SNI (Approach 3) — cleartext even in TLS 1.3 unless Encrypted Client Hello is deployed, rare in enterprise — and behavioral analysis (Approach 4).

---

## Approach 1: VIP / Load Balancer mapping (high-fidelity)

The highest-confidence approach where services are load-balanced. It finds the public-facing entry points and maps each to its backend pool.

**Step 1 — Identify load-balancer candidates.** Do not rely on `role=load_balancer` alone; the heuristic classification misses software LBs (NGINX, HAProxy, Envoy), which often appear as `http_server` or generic Linux devices. Look for **high fan-out both directions** — a device acting as a server to many clients *and* a client to many backends:

- `search_devices` with role `load_balancer` (catches hardware LBs: F5, Citrix, A10).
- `search_devices` with role `http_server`, then check whether those devices also carry `http_client` metrics (they forward to backends).
- The terminate-and-initiate metric signature in `../SKILL.md` *Query patterns*.

**Step 2 — Extract application identities from the VIP.** For each confirmed LB, query `host_http_server_detail` (stat `req`, string key; read `../../extrahop-excli/references/keyed-metrics.md` before flattening it) for the top **Host** headers — each distinct Host typically maps to a separate application or microservice behind the VIP. For TLS-terminated services, collect distinct `host` (the SNI) from `~ssl_open` records, and use `ssl_server:version` / `:cipher` topn for the TLS posture.

**Step 3 — Correlate front-end to back-end.** The record pivot (`~http` from the LB with the Host header; `~flow` from the LB when undecrypted) is in `../SKILL.md` *Correlate front-end to back-end*. Also look for `X-Forwarded-For` in `~http` records — it traces the original client through the proxy chain and confirms the LB→backend relationship.

**Step 4 — Resolve and report.** Resolve backend IPs to devices with `search_devices` (`ipaddr` filter) → `get_device`. Report per application: VIP/entry point, Host or SNI, backend members (name, IP, OID), protocols, request/response volumes, and decryption status.

---

## Approach 2: HTTP Host/URI microservice clustering

When the entry point isn't a load balancer (direct-to-server or container platforms), cluster HTTP traffic into applications. **Prerequisite:** HTTP decryption active for the targets (Phase 3) — else fall back to Approach 3 or 4.

**Step 1 — Collect distinct Host headers.** `search_records` on `~http` for the target subnet or environment; extract distinct `host` values. Each unique Host typically represents a separate application, microservice, or API endpoint. (`host_http_server_detail` gives the same breakdown at the metric level per server.)

**Step 2 — Sub-group by URI path prefix.** A single Host (e.g. `api.retail.com`) may serve different backends by path: `/v1/payments` and `/v1/catalog` may be entirely different container sets. Group first by `host`, then sub-group by the first one or two URI segments (everything under `/api/v1/checkout/` is the checkout service). This granularity is essential in Kubernetes, where IP-based grouping is meaningless due to pod ephemerality.

**Step 3 — Identify serving devices per group.** Collect distinct `serverAddr` from the `~http` records of each Host+URI group; resolve via `search_devices` (`ipaddr`). In containerized environments IPs may be ephemeral — report IP ranges and naming patterns rather than individual ephemeral devices.

**Step 4 — Snapshot volume and mix.** Query `http_server:status_code` (topn) for the serving devices to see the response-code distribution per group. This validates the grouping and gives an initial picture; for an actual health verdict, switch to the `extrahop-health-check` skill.

---

## Approach 3: TLS SNI-based service discovery

For environments where the payload is encrypted but TLS metadata is visible. SNI is sent in cleartext during the handshake (even TLS 1.3, unless Encrypted Client Hello — rare in enterprise).

1. `search_records` on `~ssl_open` to collect distinct `host` — the SNI. Each unique SNI typically maps to a distinct service endpoint.
2. Group by SNI; for each, collect the `serverAddr` IPs/devices serving it.
3. Where flows are decrypted, enrich with `~http` records (URI patterns, response characteristics).
4. At the metric level, use `ssl_server:version` and `ssl_server:cipher` (topn) on candidate devices for the TLS-version and cipher-suite distributions.
5. Flag security-relevant findings as you go, using the security-hygiene table in `modeling-recommendations.md`.

---

## Approach 4: Behavioral peer grouping (protocol activity scan)

When L7 metadata is unavailable — proprietary protocols, undecrypted traffic, non-HTTP/ TLS services — infer application boundaries from communication patterns. This is the default when no approach is named.

1. **Find active servers by role.** `search_devices` filtered on the key roles (`http_server`, `db_server`, `file_server`, `dns_server`, `domain_controller`, `mail_server`).
2. **Profile protocol activity per server.** For each device, query aggregate metrics across `net`, `tcp`, and whichever protocol categories apply (`http_server`, `dns_server`, `ssl_server`, `cifs_server`, …) to build a protocol fingerprint — which protocols it speaks and in what volume.
3. **Identify peer clusters.** Devices with similar fingerprints that also talk to a common set of backends (databases, message queues) likely share an application tier. Use `~flow` records to find connection patterns — three servers all connecting to the same database on 3306 are likely one application's web/app tier.
4. **Use the `activity` filter.** `search_devices` supports filtering by protocol activity (`{"field":"activity","operator":"=","operand":"extrahop.device.http_server"}`) to find every device speaking a given protocol.
5. **Map lateral dependencies.** For each server, note atypical connections — a web server with SMB to an unexpected share, or SSH/RDP into another zone. These are both application dependencies and security-hygiene signals; if one looks like an active threat, switch to the `extrahop-triage` skill.

---

## Discovery command parameters

The analyst may append parameters after the discovery request:

- **Approach keyword** — `vip`, `http`, `tls`, `scan` — selects the primary approach (Approaches 1–4 respectively; `scan` adds opportunistic checks from 1–3).
- **Target scope** — a CIDR (`10.120.0.0/16`), a role ("web servers"), a device group, or a device name — limits discovery to that scope.
- **Vertical hint** — `retail`, `financial`, `healthcare`, `government` — applies the matching playbook in `vertical-playbooks.md`.
- **Free-text guidance** — anything else (e.g. "focus on the payment chain," "find what's behind the F5") is incorporated.
