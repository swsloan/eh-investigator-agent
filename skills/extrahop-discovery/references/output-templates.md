# Output Templates

Present discovery findings as Markdown tables with a sentence or two of framing. This skill **maps applications** — it does not grade health, so do not emit a status verdict (that is `extrahop-health-check`'s job). Keep visible prose short; let the tables carry the detail.

Identifiers are plain backticked names and IPs, with the device OID where one exists (this app does not build console deep-links). Never fabricate a server, IP, Host header, SNI, or OID.

---

## Application Inventory (top-level summary)

One row per discovered application. On a console, add **Observed By** so every row carries its provenance — which sensors' feeds the finding came from:

| Application | Entry Point | Protocols | Server Count | Decryption Status | Observed By |
|---|---|---|---|---|---|
| Checkout Service | `10.120.1.100` (VIP) | HTTP, TLS, TCP | 4 backend servers | Decrypted | sensor-a |
| Payment Gateway | `payments.example.com` (SNI) | TLS | 2 servers | Not decrypted | sensor-a, sensor-b |
| … | … | … | … | … | … |

State which sensors the inventory as a whole was built from, and name any that were excluded or contributed nothing. A single-sensor inventory presented without that scope reads as deployment-wide when it is not.

---

## Per-Application Detail (one table per application)

| Server | IP Address | Role | Protocols | Observed By | Notes |
|---|---|---|---|---|---|
| `web-01` (OID 12345) | `10.120.2.10` | http_server | HTTP, TLS | sensor-a | Primary web tier |
| `web-02` (OID 12346) | `10.120.2.11` | http_server | HTTP, TLS | sensor-a | Primary web tier |
| `db-01` (OID 12350) | `10.120.3.5` | db_server | TCP (MySQL) | sensor-b | Database tier |

Where a host was seen by more than one sensor, note it — and if their `role` or traffic totals disagree, report both rather than picking one (`../../extrahop-excli/references/core/data-model.md`). OIDs are per sensor, so give the OID from the sensor named in *Observed By*.

---

## Modeling Recommendations (per application)

| Recommended Group Name | Type | Filter Criteria | Rationale |
|---|---|---|---|
| RETAIL - Checkout - Web - PROD | Dynamic | `ipaddr = 10.120.2.0/24` AND `role = http_server` | Captures all web servers in the checkout subnet |
| RETAIL - Checkout - DB - PROD | Static | Members: db-01 (OID 12350) | Fixed database cluster |

Naming and group types: `modeling-recommendations.md`. Say plainly that these are recommendations; discovery does not create them.

---

## Security Findings (only if any surfaced)

| Finding | Device | Detail | Recommendation |
|---|---|---|---|
| Expired TLS certificate | `web-01` (OID 12345) | Certificate expired 2026-03-15 | Renew certificate |
| Weak TLS version | `legacy-app` (OID 12400) | TLS 1.0 in use | Upgrade to TLS 1.2+ |

Omit this table entirely when discovery surfaces no hygiene issues.

---

## Tagging Summary (tagging mode only)

When tagging mode proposed tags for discovered members, append:

```
TAGGING SUMMARY
- Tag "PCI-Scope" proposed for 6 devices: web-01, web-02, app-01, app-02, db-01, db-02 (awaiting approval)
- Tag "RETAIL-Checkout" not found — skipped (recommend creating it first)
- Errors: none
```

Report what was proposed, its approval status from `<pending-actions>`, what was skipped (missing tags), and any errors. A tag is applied only once its proposal reads **verified**. Never claim to have created a tag that didn't already exist.

---

## Inconclusive segments

When discovery can't resolve part of the environment — undecrypted traffic with no SNI, gateway-aggregated subnets, or insufficient records — say so explicitly and scope the claim to what was observed. For example: "The `10.150.0.0/16` subnet is reached through a single gateway device (L2 aggregation); individual servers there could not be discovered. Recommend enabling L3 Discovery for this subnet." Do not fill the gap with a plausible-looking application.

**Include segments no sensor had a vantage point on.** This is a distinct kind of gap from the ones above: not traffic that resisted analysis, but traffic that never reached any sensor's feed. It is also the easiest to miss, because nothing in the data marks it — an unobserved segment looks identical to an empty one. Where a subnet appears only as a peer in other hosts' conversations, or is known to exist but produced no devices, say that no feed covered it and that extending coverage is what would resolve it. Distinguish this from a sensor that by design contributes no device telemetry (a headless sensor that still produces detections and records), which is not a coverage gap at all.
