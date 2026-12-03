# Operations: per-tool behaviour and request-shape traps

Do not read this file end to end. Before calling an operation for the first time in a session, find its row in *The operation table* by name; read the other sections when a response looks thinner, larger or differently shaped than expected. `../core/connect.md` covers orientation. The behaviour described is for firmware 26.4 as recorded upstream; **`./excli-interface TOOL -help` on this build wins** over anything written here, and the excli 0.0.161 response shapes verified for this app are in `../../SKILL.md`, *Response shapes and limits*. Where this file and that section disagree, that section is right for the pinned build.

Every operation below is invoked as `./excli-interface <operation> -json '{…}'`. Rows marked **Write** are refused on `./excli-interface`; propose them with `./propose-action` (`capabilityId` = the operation name) and treat them as done only when `<pending-actions>` reads **verified**.

---

## What the CLI returns

**Devices.** `search_devices` returns the full device object by default and takes a `result_fields` array. So `discovery_id` (the record-pivot key — records carry no device OID, `../core/data-model.md`), `node_id` (sensor attribution, OID decomposition) and `is_l3` (the L2/L3 rules, and whether a packet BPF filters on IP or MAC) are all in hand.

**Name the fields you want.** `result_fields` returns exactly them — `["id","display_name","discovery_id","node_id","is_l3"]` returns those five (with `id`) and nothing else. That is a fraction of the default object across a few hundred devices, and it still carries the pivot keys. ⚠️ `activity` is rejected as a `result_fields` value (`400 "The following result_fields are invalid: {'activity'}"`) although the schema lists it.

**Wrappers are not uniform.** Name each wrapper key explicitly rather than testing for a list:

| Operation | Returns |
|---|---|
| `search_devices`, `search_detections` | `{"body": [...]}` |
| `search_records` | `{records, from, until, has_more, next_offset, clamped_limit}` — no `total`, no completeness flags |
| `search_detectionlogs` | `.results` plus paging keys (see `../../SKILL.md` for the pinned build) |
| `search_devicegroups`, `list_devicetags_for_device` | `{devicegroups, has_more, next_offset}`, `{tags, has_more}` |
| `list_devices_in_devicegroup` | `{devices, has_more, next_offset}`, `clamped_limit` past 5000 |
| `search_metric_catalog` | `{has_more, metrics[]}`, 50 per page by default, `limit` clamped to 1000 |
| `execute_metric_query` | `{sensors: [{sensor_id, response: {stats, cycle, from, until}}]}` |
| `get_device`, `get_detection` | bare object |

**Detections are thinner than on the appliance.** `get_detection` and `search_detections` drop `participants` and `properties` — see `known-defects.md` before planning any workflow that pivots from a detection to a device.

**Defaults under-fetch silently.** `limit` defaults to **10** on `search_devices`, `search_detections`, `search_records`, `search_detectionlogs`, `search_networkusers` and (where present) `search_investigations`, and **`limit: 0` and `limit: null` also mean 10**. Large limits are accepted — `limit: 6000` on `search_devices`, and far more on `search_detections` with `id_only`. `search_records` clamps to **1000** and reports `clamped_limit` rather than erroring. Set `limit` deliberately and read the paging keys (`../../SKILL.md`).

**If nested arguments come back as type errors, suspect the quoting, not the tool.** A rejection such as `has type "string", want one of "null, array"` for `metric_specs` means the argument arrived as a *string*. Write the body to a file and pass it with `"$(cat file.json)"` (`../../SKILL.md`, *Query Pattern*) before concluding the operation is unavailable.

**Bulk data.** Redirect every large result to an `evidence/` file and summarise it locally (`../../SKILL.md`, *Processing output*). Bound a pull by *payload*, not just row count — "under 500 devices" can still be 128 KB.

---

## The operation table

| Operation | Notes |
|---|---|
| `get_appliance_metadata` | Platform, firmware, hostname. `platform: "ecm"` is a console. Run once per session (`../core/connect.md`) |
| `get_extrahop_help_docs_url` | Local convenience; returns the product documentation URL |
| `search_detections` | Filters: `categories`, `types`, `status`, `assignee`, `resolution`, `ticket_id`, `risk_score_min`, `recommended` — **all nested inside `filter`, while `from` / `until` are top-level**. `{"filter": {"from": <1h ago>}}` returns every detection at HTTP 200, exactly as if no window were sent. **`sort` works, and its declared enum is neither complete nor enforced:** `risk_score` sorts correctly though only `creation_time` / `mod_time` are listed, and ⚠️ a bogus sort field is accepted at HTTP 200 in an order that is neither the default nor anything you asked for, identical for `asc` and `desc`. Confirm ordering by comparing `asc` against `desc`. `id_only: true` returns ids only and permits very large limits. **No participant filter and no sensor filter** — a `participants` key inside `filter` is dropped silently. To find a device's detections, query `search_detectionlogs` on `offenderAddr` / `victimAddr` with a window, or pull a window and match client-side on the detection-log participants. Excludes suppressed detections (`../../SKILL.md`, *Suppressed detections*) |
| `get_detection` | Detection IDs are integers here. ⚠️ **Drops `participants` and `properties`** — those two fields *are* the detection; see `known-defects.md`. `include_activity_log` is refused |
| `update_detection` | ⚠️ **Write, destructive.** **`null` clears a field** — `status`, `resolution`, `assignee`, `ticket_id` and `ai_disposition` all reset on `null`. Clearing `resolution` alone leaves `status: "closed"`; send `status` to reopen. An empty string is not a clear: `assignee: ""` → `400 "Invalid field: "`. Unknown keys are rejected before the call leaves the client. See *Writes* below |
| `search_detectionlogs` | ⚠️ **It takes an `eql` string, not a detection id.** The per-observation rows behind one detection are `{"eql": "detectionId = <id>"}`, and one detection commonly has dozens. ⚠️ **Bound the window** (`../querying/eql.md`, *The window*) — upstream builds default to the last six hours, so an older detection otherwise returns no rows and looks like it has no participants. `summarize` works — the only server-side aggregation this CLI has. A default row carries the offender and victim fields `get_detection` drops. `limit` (default 10, max 5000) and `offset` are body parameters; the `limit` *statement* is not supported. Address fields take a CIDR operand and reject `~`. `show_hidden: true` includes suppressed entries |
| `search_networkusers` | Also `eql`-driven, the user-centric surface, with the same window behaviour. ⚠️ **`summarize` and `select` are both rejected** (`400 "The EQL query is invalid."`). Filter and `sort by` only; count client-side |
| `get_eql_syntax`, `get_eql_schema`, `get_eql_fieldvalues` | Self-describing discovery for the two EQL surfaces — every field with type and sortability, the operator list, and enumerable values. `resource` is `detectionlogs` or `networkusers`. `get_eql_fieldvalues` only accepts fields with a `values` source of `api` (on detection logs that is `detectionType` alone); anything else is `400 "There is no defined set of valid values for the <field> field."` |
| `get_detectiontypemetadata` | Detection-type formats: display name, MITRE technique IDs, categories, property definitions. Unfiltered it is large (several hundred formats, ~300 KB) — check `-help` for a per-type form and prefer it when you know the type. There is no search over formats. **Cache it** per session, in `evidence/entities/` |
| `preview_tuningrule` | **Read-only — it creates nothing**: returns the number of entries a candidate rule would hide and leaves the rule set unchanged. Save the preview as evidence before proposing a rule. Entries are detection-log observations, not detection cards — say which you are counting |
| `create_tuningrule` | ⚠️ **Write, destructive.** A tuning rule **hides matching detections retroactively**, for everyone. ⚠️⚠️ **There is no CLI operation to delete one**, and `./tuning-interface` is read-only — so a rule created from here cannot be undone from here. Preview first, present the blast radius, and propose it only on your own analysis (`../../SKILL.md`, *Tuning rules are write-class and destructive*) |
| `create_investigation` | **Write.** Returns `{"id": N}`. **Performance detections cannot be added**: `400 "You cannot add performance detections to an investigation."` |
| `search_investigations`, `get_investigation`, `update_investigation`, `delete_investigation` | **Check `-listtools` — upstream lists these for exmcp 0.0.208, and the pinned build may not have them.** Where present: `search_investigations` returns the 10 most recently created unless you pass `limit`, has no `offset`, and its filters (`creation_time`, `update_time`, `is_user_created`) are **top-level** — nested inside `filter` they are ignored and you get everything. `update_investigation` (**Write, destructive**): only the fields you send change and old values are not kept — read first; **`event_ids` replaces the detection list, it does not append**, and `event_ids: []` leaves `detections: [null]`. `delete_investigation` (**Write, irreversible**): removes the case, assessment and notes, leaves the detections |
| `search_devices` | By name, IP, role, tag, CIDR, activity — always as `filter: {field, operator, operand}`, e.g. `{"filter": {"field": "name", "operator": "=", "operand": "host.example"}, "limit": 50}`. ⚠️ **Unknown top-level keys are accepted silently** and return the unfiltered default page: ten plausible-looking devices. If no returned device carries the name you asked for, the filter did not apply. ⚠️ **The `activity` operand is the *bare* name — `dns_client`, not `extrahop.device.dns_client`**; the dotted form returns `400 "The specified activity type is invalid."` even where tool text uses it as an example. ⚠️ **An `activity` filter with no `active_from` matches devices that *ever* had that activity** — pass `active_from` / `active_until` when the question is what a device is doing *now*. `lldp_name` comes back `""` when unset. Search filters on `is_critical`; the returned object exposes `critical` |
| `get_device` | `id` is the OID. ⚠️ **`last_seen_time` is `null` on some active devices** — establish liveness from a metric query instead. ⚠️ **The `activity` key is always `null`** (`known-defects.md`) |
| `search_devicegroups` | Device groups; also yields capture/sensor-level OIDs on some deployments |
| `list_devices_in_devicegroup` | **10** by default; clamps `limit` to 5000 with `clamped_limit`, and says when it stopped via `has_more`. Record when you read membership — most groups are dynamic |
| `search_devicetags`, `list_devicetags_for_device` | Read-only tag lookups |
| `assign_devicetag_to_devices`, `unassign_devicetag_from_devices` | **Write.** Tag must already exist. The app read-back-verifies both |
| `execute_metric_query` | ⚠️ **Defaults to `bucketing: "total"`** — ask for `timeseries` for a curve. ⚠️ **A bucket's `time` is its end**, whatever the tool text says (`../core/querying.md`, *Metrics*). For `total` / `total_by_object`, `time` is the end of the **last bucket that held data** for that row, so read it as "last seen in this window" and take the window from the response's `from` / `until`; `time: 0` with `values: [0]` means no data in the window. The tool polls the console's async result itself and returns every sensor's result in `sensors[]`. ⚠️ **One offline sensor in the object set fails the whole call** — `400 "… status Offline (-32607)"`. Drop OIDs whose `node_id` (`oid // 2^32`) belongs to the offline sensor and say which you left out. `calc_type` is required on dataset / sampleset stats, and some stats reject every value it accepts (`tcp_detail` `rtt`): treat that as a limit of this CLI and say so, rather than concluding the metric is empty |
| `search_metric_catalog` | When unsure of an exact stat name. Takes **`stat_name`** (not `name` — rejected), `metric_category`, `object_type`, `type`, and **`text`, a free-text substring search**. **Every entry carries `object_type`** — a category is valid only at the scopes listed. **If a "search" comes back huge, the filter did not apply.** ⚠️ **It never returns a trigger's custom metrics** (`custom`, `custom_detail`), so an empty catalog search says nothing about a custom metric |
| `search_records` | See `../core/querying.md`, *Records*. **`detection_log_entry_id` pivots straight from a detection-log entry to its records** — pass the `entryId` from a `search_detectionlogs` row, with no `filter`, `from`, `types` or `until`. ⚠️ **Do not depend on it yet:** it can fail with `500 "Internal Server Error"` or return an empty `records[]`. Treat that as *no answer*, not *no records*, and fall back to filtering on the entry's participants and `startTime` / `endTime`. ⚠️ **On RevealX 360, `offset` is refused** although page one reports `has_more` / `next_offset` — split the window instead. Neither a true zero nor a degraded one is flagged (`known-defects.md`) |
| `download_pcap` | **Works through a console** — it federates to the packetstore and sensors. `limit_bytes` takes a string (`"1MB"`) or an integer, but is only a *hint*; bound a pull by window and BPF. ⚠️ **`bpf` is top-level, and a misnested or misspelled `bpf` is silently ignored — you get a full unfiltered capture.** Verify the capture matches the filter before analysing it. No sensor or packetstore selector exists. Output goes where `../../SKILL.md`, *PCAP Downloads* says. See `../querying/packets.md` and `../architecture/packets-and-packetstore.md` |

Anything an upstream ExtraHop skill does over REST (`GET /…`, `POST /api/v1/…`) — device activity history, software, IP and DNS-name history, the sensor map, EQL over records or devices, alerts, triggers, dashboards, audit log, IDS catalog, localities, threat collections — **has no route from this app.** Say so and re-scope (`../core/connect.md`, sections 3 and 7).

---

## Getting the request shape right

Wrong *values* usually fail loudly. Wrong *structure* usually fails silently. That asymmetry is the single most expensive thing to get wrong here:

| Mistake | Behavior | Example |
|---|---|---|
| Filter key at the **top level** instead of inside `filter` | **Silent.** HTTP 200, full unscoped result set | `search_detections`: `risk_score_min: 80` at the top level returns every detection in the window; nested correctly it returns only those at 80 or above. `search_devices` with `field`/`operator`/`operand` at the top level returns every device |
| Bogus field **inside** a correct `filter` object | ⚠️ **Per-operation.** A bogus field *name* is loud on `search_devices` and `search_records`; a bogus *key* beside a valid `field`/`operator`/`operand` is silent; and `search_detections` is **silent either way** | `search_devices` → `400 "The specified field is invalid."`; `search_records` → `422` with a `failures[]` array. `search_detections`: `filter: {bananaKey: "x"}` returns the same count as no filter |
| Bogus key inside `metric_specs[0]` | **Silent.** Ignored | — |
| Bogus top-level key on a search | **Silent** for `search_devices`, `search_detections`, `search_detectionlogs`, `search_networkusers` and `search_investigations`, which accept unknown keys; every other operation rejects the key before sending it | `search_detectionlogs` ignores a window key it does not know and searches its default window instead, at HTTP 200 |
| **Correct key nested when it should be flat** | **Silent** — the inverse trap | `search_investigations`: `{"filter":{"is_user_created":false}}` returns **every** investigation; the same key flat returns only the recommended ones |
| A missing window on a record search | **Loud.** `400 "You must specify either the detection_log_entry_id or the from field."` | `search_records` without `from` |
| Bogus metric category or spec name | **Loud.** `400 "Provided spec name or category is incorrect"` | — |
| Bogus field inside an EQL string | **Loud.** 400 naming the field | — |

Two working rules follow:

1. **A filter that returns *more* than you expected is the alarm.** Loud failures take care of themselves. The dangerous case always looks like success, so confirm narrowing against a control you know should be broader — if filtered and unfiltered return the same count, the filter did not apply.
2. **Check nesting before checking spelling.** A suspiciously large 200 usually means the key never reached the filter at all. ⚠️ The converse does not hold: on `search_detections` a misspelled filter key is indistinguishable from no filter, so verify narrowing against a broader control on every operation.

**Time formats.** `execute_metric_query` and `search_records` accept both epoch milliseconds and relative strings; an unparseable string is rejected with a 400. ⚠️ **An empty or zero metric answer at HTTP 200 can be epoch *seconds***: a window in seconds is read as milliseconds — an instant in January 1970 — and answered with `"values": [0]` at `"time": 0` (total) or `{"sensors": []}` (timeseries). The tell is a ten-digit `from` echoed beside a thirteen-digit clock. `date +%s` gives seconds; append `000`.

---

## Writes

Every write on this app goes through `./propose-action`, and the app — not you — executes it after a person approves. That changes what you must check, not what the appliance does:

- **Read before you propose.** Save the current values of the fields you intend to change (`get_detection`, or `get_investigation` where present) to `evidence/` — you need them to write a precise `label`, to avoid overwriting a human's value, and to put things back.
- **Accepted is not persisted.** The appliance can accept a write and not apply it; the app's read-back is what turns **executed** into **verified**. Only **verified** confirms a change (system prompt, *Making changes*).
- **Reopening a detection silently clears `resolution`.** Setting `status` to `in_progress` resets a `resolution` to `null`. If you reopen and re-close, propose the resolution again.
- **Closing does not require a resolution.** `{"status": "closed"}` alone succeeds and leaves `resolution: null`, so a close can land half-finished. Propose both in one action.
- **Detection triage state is fully reversible** — close, set a resolution, reopen, set `status: "new"`, then null both, and every key returns to its earlier value. A tuning rule is **not** reversible from here, and a deleted investigation is not reversible at all.
- **A triage write does not move `mod_time`**, and `update_time` advances on its own while a detection is re-evaluated, so neither is evidence that a write landed or did not (`known-defects.md`).
