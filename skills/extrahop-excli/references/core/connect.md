# Connecting to RevealX through excli

Read this before the first evidence call of a session. It answers four questions: what you are talking to, which build of the CLI, what it can and cannot do, and whether the data you are about to read is current. Per-operation detail is in three reference files, listed at the end; load them when the work reaches them, not up front.

---

## 1. The one interface you have

This app gives you exactly one route to ExtraHop: **`./excli-interface TOOL -json '{…}'`**, a broker around the official `excli` CLI. The broker holds the credentials; they never enter your shell, and there is no way for you to obtain them. Consequences:

- **There is no MCP server and no direct REST access.** `excli` and the ExtraHop MCP server (`exmcp`) are one implementation with the same operation names, so any upstream guidance written for an exmcp tool applies to the excli tool of the same name — but nothing written for a REST endpoint (`GET /…`, `POST /api/v1/…`) can be run from here. Do not try to reach the appliance any other way.
- **Writes go through the governed write path.** Write-class tools are refused on `./excli-interface`; you propose them with `./propose-action` and a person approves them (the system prompt's *Making changes* section, and `../../SKILL.md`). The one REST-backed read the app adds is `./tuning-interface` — the tuning (hiding) rules in force, read-only.
- **Inventory first, plan against it.** `./excli-interface -listtools` lists what this build exposes; `./excli-interface TOOL -help` prints one tool's schema, and **the help text wins** over anything in these references when they disagree. Never ask for a tool to be installed, and do not start a workflow whose essential step is not on the list.

## 2. Which excli build

The tool set and response shapes changed between builds. **This app pins excli 0.0.161**, and the shapes in `../../SKILL.md` (*Response shapes and limits*) were verified against it. Upstream ExtraHop guidance is now written against **exmcp 0.0.208**, which differs from the pinned build in ways that matter:

| On 0.0.208 (upstream) | On the pinned 0.0.161 |
|---|---|
| `get_investigation`, `search_investigations`, `update_investigation`, `delete_investigation` exist | Check `-listtools` before naming any of them; if absent, an investigation can be created (if `create_investigation` is listed, via `./propose-action`) but not read back or searched from here |
| `search_detectionlogs` defaults to a six-hour window bounded by `active_from` / `active_until`, returns `total` only with `include_count`, and has no `has_more` / `next_offset` | `search_detectionlogs` returns `.results` with `total`, `has_more`, `next_offset`, `clamped_limit` (`../../SKILL.md`). Read `search_detectionlogs -help` for the window parameter names before relying on either description |

If `-listtools` ever shows `search_detectionactivity` and no `search_detectionlogs`, the CLI is an older build (≤ 0.0.120): participants then come straight from `get_detection`, there is no EQL, and the response envelopes are `{detections|devices, has_more, next_offset}` rather than `.body`. Say which build you found and adapt; do not mix the two sets of shapes.

## 3. What is out of reach — say so once, up front

Several things upstream ExtraHop guidance does over REST have no excli tool and no broker here. When the task needs one, **state the limit once at the outset, name what it costs the analysis, and re-scope** — rather than discovering each limit separately or reaching for a workaround that will fail:

- **The sensor map and deployment inventory** (`GET /networks`, `GET /appliances`, `GET /extrahop/edition`): no per-sensor names, no `licensed_features` (so a headless or IDS sensor's missing telemetry cannot be told apart from a coverage gap by lookup), no store pairings, no appliance status. Multi-sensor device, device-group and application metric queries still work — `execute_metric_query` returns one entry per sensor in `sensors[]`.
- **Device history and fingerprints**: `GET /devices/{id}/activity`, `/software`, `/ipaddrs`, `/dnsnames`. The metric-path substitute for *what a device speaks* is in `../interfaces/known-defects.md` (*`get_device` carries an `activity` key that is always null*).
- **EQL over records and devices**, the record-type catalogue (`GET /records/formats`), and record cursor paging. Records are reachable only through the filter form of `search_records` (`../querying/eql.md`).
- **Tuning-rule removal**, the IDS signature catalogue, network-locality definitions, threat-collection status, `GET /auditlog`, alerts, triggers, dashboards and bundles. (Tuning-rule *listing* is available: `./tuning-interface list`.)
- **A detection's `participants` and `properties` from `get_detection`.** `search_detectionlogs` recovers the participants per observation (`../interfaces/known-defects.md`).

A CLI-only session still does a real L1 triage, device and device-group workflow: detection and device search, per-object reads, metrics across sensors, record search, packet download, EQL over detection logs, and — through `./propose-action` — the write operations the CLI exposes.

## 4. Orient

Run once per session and cache the answers. All are read-only.

| Question | How | Reads |
|---|---|---|
| Platform, firmware, hostname | `./excli-interface get_appliance_metadata -json '{}'` | `version`, `platform` (`ecm` = a console federating sensors; anything else is a single appliance), `hostname` (a 32-hex appliance UUID on RevealX 360, an FQDN or short name on self-managed Enterprise) |
| Which tools exist | `./excli-interface -listtools` | Plan against this, not against a remembered list |
| Retention | `../interfaces/known-defects.md`, *Retention* | How far back packets, records and metrics really go — probe it |
| Data currency | one small metric query and one record search, below | Whether "now" on each sensor is now, for metrics and for records separately |

**On a console, expect a list per sensor where a sensor returns one answer**, and expect one host to appear as a device on several sensors. A console relays each sensor's values exactly, so do not hedge a figure because it came through a console. Device OIDs decompose as `node_id × 2^32 + local_oid`, and `search_devices` rows carry `node_id`, so you can group results per sensor even without sensor names. Per-sensor detail: `../interfaces/deployment.md`.

**Check that the sensors' data is current — metrics and records separately.** Currency is a property of each data layer, not of the sensor. One sensor's metrics can stop while its records keep arriving, so a stale metric result does not mean its records are stale, and current records do not mean its metrics are current.

- **Metrics.** A relative metric window (`"from": -1800000`) is resolved against the sensor's latest metric data, not against the current time. When a sensor's metrics have stopped, `"from": -120000` returns the last two minutes of metrics it holds, however old, with normal 13-digit timestamps and nothing marking them as old. The echoed `until` stays the same from call to call, and an absolute window covering the last few minutes returns `values: [0]` at `time: 0`.
- **Records.** A relative record window is resolved against the current time: `"from": -3600000` echoes a `from` one hour before now whatever the metrics are doing. So a record search neither reveals stale metrics nor is affected by them.
- **Detections.** Detection-log searches also use the current time. An empty recent window there is ordinary when nothing fired; it does not show whether metrics are current.

So, once per session and before reporting any "recent" figure:

1. **Metrics:** run a cheap relative metric query (for example `net` / `pkts` on one active device over the last five minutes) and compare the echoed `until` in each `sensors[].response` with the current time (`date +%s000`). Within one cycle plus a minute is current. If `until` lags further, or stays fixed across calls, that sensor's metrics are not current.
2. **Records:** run one record search over the last few minutes (`"types": ["~flow"]`, `"from": -600000`, `"limit": 1`) and compare the returned record's `timestamp` with the current time. A record within a few minutes of now means records are current; none at all is inconclusive on a quiet network, so widen the window before calling records stale.
3. For each layer that is not current, say so, name the sensor (its `node_id` if you have no name) and the time that layer's data ends, and query it with absolute epoch-millisecond windows. Report the time span the data actually covers, not the span you asked for. Do not extend one layer's verdict to the other: a sensor whose metrics stopped can still answer a record question about today.
4. **Before reporting that a device's metrics stopped, look for the host on every sensor.** A host has one device record per sensor that discovers it, each with its own OID (`data-model.md`). When its traffic moves to another sensor's feed, the old record's metrics end and a new record's begin. `search_devices` by IP (and by MAC where there is one) across the console returns every record. Check each one's last bucket and report the newest; say which record it is. A device's metrics ending on one sensor shows that sensor stopped seeing it, not that the host went quiet.

```bash
mkdir -p evidence/entities evidence/metrics evidence/records
./excli-interface get_appliance_metadata -json '{}' > evidence/entities/appliance.json
./excli-interface search_records -json '{"types":["~flow"],"from":-600000,"limit":1}' > evidence/records/currency-probe.json
./unwrap evidence/records/currency-probe.json | jq '.records[0]._source.timestamp'
```

## 5. RevealX 360 vs self-managed Enterprise

The `hostname` from `get_appliance_metadata` tells you which you are on. Authentication differs too, but the broker handles it; what changes *your* queries is this:

| | RevealX 360 | Self-managed Enterprise |
|---|---|---|
| `hostname` | 32-hex appliance UUID | an FQDN or short name |
| Record search | Rate-limited: a bucket of about 10 queries refilling at about one per 10 s. A 429 means **wait and retry**, never "no records". Every record path needs Premium Investigation; without it a `403 "The specified path is invalid."` | Not rate-limited in the same way |
| Record paging | `offset` is refused (422) although `search_records` still answers page one with `has_more: true, next_offset: N`. So **at most 1000 records per query** from here: split the window instead of paging | `offset` / `next_offset` pages normally |
| Endpoint coverage | A documented subset; expect 401/403 outside the credential's access | Full surface |

## 6. Failures that look like success

Wrong values usually fail loudly; wrong structure usually returns HTTP 200 with the wrong answer. The costliest cases, each detailed in `../interfaces/operations.md` or `../interfaces/known-defects.md`:

- A filter key at the wrong nesting level, or a misspelled key inside `filter` on `search_detections`, is dropped silently and returns the unfiltered population. If filtered and unfiltered counts match, the filter did not apply.
- `limit` defaults to 10 on searches, and `limit: 0` / `null` also mean 10 (`../../SKILL.md`). Set it deliberately.
- A metric window in epoch **seconds** returns `{"sensors": []}` or `values: [0]` at `time: 0`. The tell is a ten-digit `from` in the response. `date +%s` gives seconds; append `000`.
- The EQL searches cover a short default window unless you set one (`../querying/eql.md`).
- A misnested or misspelled `bpf` on `download_pcap` returns an unfiltered capture.
- A record search on a degraded recordstore returns a zero that looks complete. Run a broad control query on the same type before believing a surprising zero (`querying.md`, *Records*).
- An approved write can be accepted and not persist. Only a **verified** status in `<pending-actions>` confirms it (the system prompt's *Making changes*).

## 7. When an operation is unavailable

1. Do not look for another interface; there is none here, and the MCP server is the same implementation as the CLI.
2. The capability is absent. Say so once, name what it costs the analysis, and re-scope. Do not start a workflow whose essential step you know you cannot reach.
3. Degrade the analysis rather than refusing it. Without record search, check whether the window is inside the packet floor, since packets confirm harder than records. Packets are unavailable when they aged out, the appliance has no packetstore (a `cpc_error`), or the traffic is outside the packetstore's feed (`../architecture/packets-and-packetstore.md`). Only then stay at the detection and device level and say that transaction-level confirmation needs the console. Without detection-type metadata, reason from the detection's own fields. For a write the CLI does not expose, present the recommended action for the operator to make in the console.

## Where the detail lives

| File | Load when |
|---|---|
| `../interfaces/operations.md` | Before calling an operation for the first time in a session, read **that operation's row** — search the file for its name rather than reading all of it. Also when a response is shaped differently than expected, and for request-shape traps and write behaviour |
| `../interfaces/known-defects.md` | When a result looks wrong; before quoting a count from an EQL surface; before proposing a disposition; before probing retention or the packet floor |
| `../interfaces/deployment.md` | When a query spans sensors; for per-sensor attribution, OID decomposition, special-purpose sensors and capture-level metrics on a console |
