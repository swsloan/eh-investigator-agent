# Known defects and capability gaps

These entries come from upstream ExtraHop testing of the convenience interfaces (exmcp/excli 0.0.161 and later on firmware 26.4). The MCP server and the CLI are one implementation, so every defect below affects `./excli-interface` equally. Where an entry depends on a build difference, it says so; `../core/connect.md`, section 2, has the pinned-build notes.

Load the entry you need when a result looks wrong, before quoting a count from an EQL surface, before proposing a write to a detection, or before probing retention.

### The CLI drops `participants` and `properties` from a detection

`get_detection` returns two fewer keys than the appliance holds for the same detection; the appliance's own spec lists the pair as stripped from agent tool output. The two missing keys are `participants` — offender and victim with `object_id`, `object_type`, `object_value`, `hostname`, `username`, `external` and `network_localities` — and `properties`, the observed detail the detection fired on (URIs, file names, query strings, whatever that type carries).

**These are not enrichment; they are the detection.** Without `participants` there is nothing to pivot to a device, no offender to scope a tuning rule to, and no way to tell an internal victim from an external one. Recover them this way:

- `search_detectionlogs` with `{"eql": "detectionId = <id>"}`, **windowed back to the detection's `start_time`**, reliably carries the **participant** half — per observation rather than aggregated. A default row already holds `offenderAddr`, `offenderId`, `offenderType`, `offenderHostname`, `offenderExternal` and the matching `victim*` fields; add `| select …` to trim the row or pull type-specific fields, or `| summarize count() by offenderAddr, victimAddr` to collapse it — the two cannot be combined in one query. ⚠️ **Set the window.** Without it an older detection returns no rows and looks like it has no participants (`../querying/eql.md`, *The window*).
  ⚠️ **It does not reliably recover `properties`.** The type-specific fields exist in the EQL schema but are populated per detection type: an `ids_*` row carries `sid`, while other types can return null for every property field selected (`c2Host`, `sni`, `uri`, `l7Proto`, …). Where they are null the detection's own `description` may name the substance, and records are the fallback. Do not promise the properties half of this gap is closed.
  ⚠️ **`offenderId` is not a device id when `offenderType` is `ipaddr`.** On an L2 sensor every external peer collapses onto the internal gateway, so several external addresses report the same `offenderId`, and resolving it names the gateway — the wrong machine, and a plausible one. Check `offenderType` before treating an id as a participant, and attribute external offenders by address.
- The REST routes upstream names for the full participant and property set (`GET /detections/{id}`, or a bulk search with `include_activity_log`) are not available from this app.

### The EQL searches cover a short default window unless you set one

`search_detectionlogs` and `search_networkusers` search **a default window** (six hours, upstream) when the request names none. **Read the time range echoed in the response before reporting any count**, because nothing else in the reply hints that older entries exist. The window rules — a predicate cannot widen it, an end bound alone searches all history, an unknown window key is silently ignored, and the window matches entries *active* during it — are in `../querying/eql.md`, *The window*.

**Counting.** Where the build returns `total` only on request (`include_count: true` upstream), a convenience `limit: 0` still means 10 rows — pass `limit: 1` and read `total`. **A count over a large table is not free**: an all-history count over millions of entries can take minutes. Bound the window first, then count.

**Paging.** A page of exactly your `limit` means more may exist; page with `offset` (or `next_offset`, where the pinned build returns it) until a short page proves the end.

⚠️ **Two nearby mistakes return 400s:** the field is **`eql`**, not `query`, and the `limit` **statement** is unsupported inside the query string — use the `limit` body parameter, which tops out at 5000.

**The five fields `select` rejects are the filter aliases** — `application`, `device`, `hostname`, `ip`, `username` — flagged `is_filter_alias: true` by `get_eql_schema`. They filter but do not project.

### `get_device` carries an `activity` key that is always null

`get_device` returns an `activity` key that is **always `null`**, including on devices that are plainly active. It looks exactly like the field that would answer "what is this device doing", and it is not. **Never read "no activity" from it.**

**There is a metric-path substitute, and it is a good one.** `execute_metric_query` with `metric_category: "app"` on `object_type: "device"`, asking for **`bytes_in` / `bytes_out`** (there is no `app:bytes` at device scope — that spelling is capture-only), returns a top-N keyed by **L7 protocol name**, so one call gives the protocol inventory with byte and packet volumes — keys like `SSL:443`, `DNS`, `HTTP`, `FTP`, `ICMP`, and raw `tcp:<port>` for anything undecoded. Pair it with the `<proto>_client` / `<proto>_server` categories to establish role: all-zero server-side counters across every protocol is how you say "pure client" from wire data.

⚠️ **Call it with no `key1` at all, and never with a bare regex.** A key filter has to be an exact string or a regex **wrapped in slashes**; a bare regex is taken as a literal and matches nothing, returning an empty top-N at **HTTP 200**. No `key1` and `key1: "/.*/"` return the same keys; `key1: ".*"` returns none.

⚠️ **An `app` key is a classification, not a decode.** The `app` category can report megabytes tagged `FTP` while `ftp_client` `req` and `rsp` are both zero — port-level classification with no FTP transactions parsed. `tcp:445`, `tcp:548` and `tcp:3389` behave the same way, with `cifs_*` and `rdp_*` at zero. **Report "traffic on the FTP port", not "the device speaks FTP"**, unless the protocol's own counters are non-zero.

What stays out of reach is *when* each activity started and stopped (the appliance's per-device activity history is REST-only) — the metric path tells you what a device is speaking in a window and how much.

### `ai_disposition` is invisible until something writes one

The field reads correctly on `search_detections` and `get_detection`. What causes confusion is that **absence means two different things**, and neither of them is "this surface cannot carry the field":

⚠️ **The key is omitted when the value is unset — it is not returned as null.** In a bulk pull, most rows usually omit it entirely. **A missing key means *unset*, not *unavailable*.** Do not conclude the field does not exist without checking a detection you know has a disposition set.

⚠️ **On a deployment where nothing has ever written one, it is invisible in every response.** Only the `update_detection` schema declares it, with its enum (read it with `./excli-interface update_detection -help`). It exists only on detections something has written it to.

**So a disposition pre-check across a population is one bulk `search_detections` with an explicit `limit`, not a fan-out: every row carrying a non-null `ai_disposition` is already classified.** Never propose one where you could not first read the current value — you cannot confirm you are not overwriting a human's verdict. The ExtraHop `ai_disposition` enum is the platform's vocabulary; the verdict you write to `evidence/verdict.json` uses the `evidence-ladder` skill's five dispositions. Map between them explicitly in the proposal `label`.

### A triage write does not update `mod_time`

A triage write leaves `mod_time` **unchanged** — for `status`, `resolution`, `assignee`, `ticket_id` and `ai_disposition`. Since `search_detections` sorts and filters on `mod_time`, **a "recently modified detections" query will not surface triage edits at all.**

⚠️ **`update_time` is worse than useless here, because it does move — just never for your write.** It advances on its own while the detection is re-evaluated, and does not move for a triage write. A diff against it will report churn you did not cause and miss every change you did.

**Finding what automation touched needs the appliance audit log, which is not reachable from here.** The app's own record of proposals and their verified outcomes is the trail for writes made through `./propose-action`.

### Retention is a deployment property — probe it, never assume

Metrics reach back weeks to months, records days to weeks, packets hours to days. The exact numbers depend on hardware, ingest rate, and configuration, and they change as traffic changes. Before concluding that data does not exist:

- Establish the real floor once per session — query progressively older windows until results stop, or ask the operator.
  ⚠️ **That probe is itself a heavy query, and `limit: 1` does not make it cheap.** The cost is in the window, not the row count: a multi-year record window with `limit: 1` can take a minute or more and saturate the recordstore (see *A record search can return a zero that looks complete*, below). Walk *back* in coarse steps from a window you know is populated rather than opening on the whole retention range, and do not run anything else against records while it is in flight.
- Treat an empty window older than that floor as *aged out*, and say so. "No records" for a three-month-old event means the transactions expired, not that nothing happened.
- Packets are the shortest and are FIFO — a busy link can drop the packet floor to a day or less.

**The packet floor has a metric.** `execute_metric_query` with `object_type: "system"`, `metric_category: "cpc"`, `metric_specs: [{"name": "est_lookback_sec"}]`, and `object_ids` set to whatever holds the packets — a packetstore, or a sensor with a built-in packetstore. The value is seconds of packets held. Identifying that id needs the appliance inventory, which is REST-only here; if you cannot name the right id, skip straight to the empirical probe in `../architecture/packets-and-packetstore.md`. Wrong ids fail in ways worth recognising:

- **A console or recordstore id on its own** is `400 "invalid stat name 'extrahop.system.cpc' (-32602)"` — an id that has no packets, not a bad stat name.
- **A console id mixed into a set** fails the whole call with `500 "gzip: invalid header"`, which names nothing (*A keyed `system` metric fails…*, below).
- **A sensor without packet storage** returns zeros or an empty `stats[]`.

⚠️ **The right id asked in epoch seconds gives the same answer as the wrong id**: `"values": [0]` at `"time": 0`. Check the `from` echoed in the response before trying another id.

The value is an estimate that moves with traffic volume and packetstore filtering, so read the latest bucket; if the floor it implies (bucket time minus the value) holds still between readings, the store has not filled and is not yet evicting. Confirm the floor with one packet search just inside it, using a window of an hour or more or an `ip1` filter — a narrow unfiltered window over older packets can come back empty while the packets are there, so never let one set the floor.

### A record search can return a zero that looks complete

A long-running record search over a multi-year range can saturate the query path. While the recordstore is in that state, record searches return a **zero that looks complete** for windows that certainly contain data, rather than erroring, and recover a few minutes later. Through `search_records` it looks like `{"records": [], "has_more": false}` — the envelope has no `total` and no completeness flags, so nothing distinguishes it from a healthy empty result.

**It is intermittent, so "is anything heavy running?" is not a usable test** — the same heavy scan usually leaves later searches unaffected; the degraded state goes with a heavy scan that fails to return at all. Keep record searches bounded and run them one at a time. The check for a surprising zero is the control query in `../core/querying.md`, *Records*.

### A keyed `system` metric fails if the object set includes the console

`execute_metric_query` fails outright with **`500 {"error_message": "gzip: invalid header"}`** when `object_type: "system"` and `object_ids` include the console's own id alongside a sensor. A recordstore in the set returns `400 "invalid stat name 'extrahop.system.capture' (-32602)"` instead; a packetstore returns zeros. This applies to `metric_category: "capture"`, `record_count` and `record_count_detail` alike, and to `cpc` / `est_lookback_sec`, on Enterprise and RevealX 360.

**Pass only packet-sensor ids.** Generalise it — when a federated multi-object query returns a transport-level decode error, suspect one object in the set rather than the query, and bisect the object list.
