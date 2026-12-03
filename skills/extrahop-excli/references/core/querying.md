# Querying

Platform query mechanics, as they apply to `./excli-interface`. For what each interface can reach, see `connect.md` and `../interfaces/operations.md`; for what the data *means*, see `data-model.md`. Tool invocation, response envelopes, the `limit` default, paired record types and `./unwrap` are in `../../SKILL.md` and are not repeated here.

---

## Time

- Windows are `from` → `until` in **epoch milliseconds**. `0` means now; negative numbers are relative offsets (`-3600000` = one hour ago).
- Duration strings (`"-2h"`) are also parsed on metrics and records, but prefer epoch milliseconds when the window must be reproducible. Behaviour near retention limits can also differ between the two forms.
- `from: 0` with `until: 0` means the whole retention range. Do not send it by accident; on records it is a whole-retention scan.
- For stable pagination, reuse the **absolute** `from` / `until` echoed back in the first response rather than relative offsets, which shift between calls.
- ⚠️ **A record window includes both ends.** Records stamped exactly at `until` are counted in `[from, until]` *and* in `[until, until + 1]`. So when you split a window into slices, end each slice 1 ms before the next one starts (`until = next_from − 1`) or adjacent slices double-count their shared boundary. A zero-width window (`from == until`) is a 400 on RevealX 360.
- ⚠️ **The window is not applied to the record's own `timestamp`.** It selects on a per-second time encoded in each record's `_id` (`…_1793120699`), and `_source.timestamp` can run tens of seconds ahead of it, so records can come back stamped after `until`. So when exact boundaries matter ("between 17:00 and 17:05"), re-filter on `timestamp` client-side and say which reading you counted; and when one sensor's records look shifted, compare `timestamp` against the `_id` second per `appliance` before suspecting the traffic.

**A relative metric window is relative to the sensor's latest metric data, not to now** — check that the metrics are current first (`connect.md`, section 4). A relative **record** window is relative to now: `"from": -3600000` echoes a `from` one hour before the current time even on a sensor whose metrics stopped weeks ago. Detection-log windows are relative to now as well.

**A relative window plus a row limit is not a window.** `{"from": -86400000, "limit": 1000}` returns the most recent 1000 rows — so the last 15 minutes, 2 hours and 24 hours come back holding the same recent sample and look identical. Comparing periods requires explicit `from` / `until` bounds per window.

---

## Metrics

A metric query selects **(object_type, object_ids, metric_category, metric_specs)** over a window and chooses how to bucket the result. The suggested sequence (catalog → real object IDs → `total_by_object` → `timeseries`) is in `../../SKILL.md`, *Metrics Workflow*.

**Object.** `object_type` is `device`, `device_group`, `application`, `capture`, `vlan` or `system`; `object_ids` are numeric OIDs. Device group queries pass group OIDs. The appliance aggregates across members only with `total` bucketing; with `timeseries` it returns one series per **member device**, keyed by the device's OID rather than the group's, so the cell count is members × buckets. Size `limit` for that, or run `total` once per window, and check `limit_truncation` — an undersized `limit` drops whole sensors without an error.

**Metric.** `metric_category` plus one or more `metric_specs`, each naming a `stat`.

- **Device-level protocol categories need a `_server` / `_client` suffix** — `http_server`, `dns_client`, `ssl_server`, `db_server`, `cifs_server`. Note `cifs_`, not `smb_`. Bare protocol names work only for `application` and `capture` objects. `net` / `tcp` / `udp` work bare everywhere. `vlan` collects only `net`, `app` and `net_device_detail`. **The same holds for the `_detail` variants.** On a device the keyed breakdown is `<protocol>_server_detail` / `<protocol>_client_detail`. The `<protocol>_client_addr_detail` and `<protocol>_detail` families are **application-scoped**, and asking for one at device scope returns `400 "Provided spec name or category is incorrect"` — the same message a misspelled stat produces, so a scope error reads as a typo. **Every `search_metric_catalog` entry carries an `object_type`**, and that is the field that tells you. Read it before choosing a category, rather than inferring scope from the name.
- **That rule is about categories, not stats.** A bare category does not imply a bare stat: on a device, `net` carries `bytes` / `bytes_in` / `bytes_out`, but **`tcp` has only the directional `bytes_in` / `bytes_out`, and `udp` has no `bytes` stat at all**. Asking for `tcp:bytes` returns the same `400`, which reads as a category problem and sends you to debug the wrong half. **One catalog lookup settles which half is wrong**; the error message will not.
- **Characterising L2-only traffic** — a device whose L7 metrics are empty but whose frames are not — uses two `net` families. `frame_type_*` is **directional** (`frame_type_arp_in` / `_out`, and the same for `ipv4`, `ipv6`, `stp`, `lacp`, `mpls`, `ipx`, `ieee8021x`, `other`). `frame_cast_*` is **not** (`frame_cast_broadcast_pkts` / `_bytes`, likewise `unicast` and `multicast`). Because the two families are scoped differently, **they do not reconcile against each other or against `pkts`**. Report from one family, and say which.
- Search the metric catalog when you do not know exact names; it returns valid combinations and each stat's type.

**Stat types and valid calculations.** `count` sums over the window; `count_rate` is per second; `snap` is the latest value; `max` the maximum; `distinct` a cardinality. `dataset` / `sampleset` are **distributions** and require a `calc_type` of `mean`, or `percentiles` with a percentile list. `time` is an epoch-**seconds** timestamp (SSL certificate validity only) — multiply by 1000 to compare against millisecond windows. Reading keyed and distribution values: `../keyed-metrics.md`.

**Bucketing — the most consequential choice.** `execute_metric_query` takes a `bucketing` argument, and getting it wrong is silent:

| What you want | `bucketing` | Returns |
|---|---|---|
| One number over the window | `total` — **the tool's default** | One number across all objects; object id comes back as `-1` |
| One number per object | `total_by_object` | One number per object — for comparing and ranking |
| The curve | `timeseries` | Per-bucket values |

A chart or trend built from the default comes out with a single data point. Ask for `timeseries` explicitly.

`timeseries` returns the most data and is **bucket-capped**: over very long windows, or with an oversized explicit `cycle`, it can come back empty. Over long windows prefer `total` / `total_by_object`. **A grain the appliance does not keep for a metric family empties the result the same way** — a 1-second cycle can return `{"sensors": []}` where `30sec` returns full buckets, with no error either time. Read the echoed `cycle`, and treat an empty fine-grained series as an answer about availability rather than a zero.

**Cycle.** Send `"cycle": "auto"` unless you need a specific grain — the appliance rejects a metric request without one with `Invalid value provided for 'cycle'`, which names a field you never sent. Valid explicit sizes are `1sec`, `30sec`, `5min`, `1hr`, `24hr` and nothing else (`30min` and `1day` are rejected). ⚠️ `24hr` at device scope over a multi-day window can return **zero buckets** where `1hr` returns hundreds; use `1hr` for multi-day windows. The response echoes the cycle actually used.

**Detail categories** end in `_detail` and break a base metric down by an inner key, returning a list of `{key, value}` entries. IP-typed keys carry `addr` / `host`; string-typed keys carry a string. Without a key filter you get the **top-N** keys — exactly what "top talkers / top URIs / top errors" wants. Filter with `key1` (and `key2`): an exact match (`"GET"`, `"8.8.8.8"`) or a **regex wrapped in slashes** (`"/GET|POST/"`, `"/^10\\./"`). A bare regex is taken as a literal and matches nothing at HTTP 200. CIDR is not accepted in a key filter — use a regex.

**Response shape.** `{sensors: [{sensor_id, response: {stats, cycle, from, until}}]}` — one entry per sensor. Each stat carries `time`, `duration`, `oid`, and `values` parallel to your `metric_specs`. ⚠️ **`time` labels the *end* of the bucket, not its start** — a 5-minute bucket stamped 17:10 holds 17:05–17:10. **If the tool's help text says a timeseries bucket's `time` is its start, the help text is wrong** (the exmcp 0.0.208 description says so); follow this file. In a `total` or `total_by_object` row, `time` is the end of the last bucket that held data for that row, so a quiet object carries an earlier `time` than a busy one; take the window from the echoed `from` / `until`. So line timeseries metrics up with records one bucket earlier than the label says, and **a window that contains no bucket label returns empty `stats[]`** — an hour-long incident queried at `cycle: "1hr"` between two hour marks comes back empty, which looks like aged-out data and is only alignment. Widen the window past a label before concluding anything. `limit` caps total cells returned, where cells ≈ sensors × buckets × objects × inner keys.

**Topn/detail limits.** `execute_metric_query` returns **100 cells by default** — sensors × buckets × objects × inner keys, not 100 keys. On a `total` query that is 100 keys, cut **silently**; on a timeseries it can drop whole sensors and buckets, reported only in a `limit_truncation` object. Pass an explicit top-level `limit` (the CLI accepts values past 1000 and returns a complete key set). Two rules that follow:

1. Any ranking or sum built from a topn set covers only the returned keys — **a result of exactly your `limit` (or exactly 1000) keys is a ceiling, not a count**. Say so when the key space could exceed it ("top 1000 conversations", not "all traffic"), or re-run with a larger `limit`.
2. **An empty topn beside a nonzero scalar sibling is a truncated or malformed query, not absence** (`ssl:passthru` against `decrypted_total`; an empty `_detail` against its base stat). Compare them, and retry with an explicit `limit` before concluding. A zero scalar means genuinely nothing (e.g., decryption not configured).

**One offline sensor in the object set fails the whole call** — `400 "… status Offline (-32607)"`, no partial result. Drop OIDs whose `node_id` (`oid // 2^32`) belongs to the offline sensor and say which sensors you left out.

**Dataset metrics are frequency distributions, not numbers.** A dataset stat returns `[{"value": 10.7, "freq": 2}, …]`. Printing the first few entries shows the low tail and looks like a believable median. Compute weighted percentiles across the whole distribution (`../keyed-metrics.md`).

⚠️ **A byte counter is not a measure of data moved. Never quote a volume, transfer or exfiltration figure from bytes alone** — pull the packet counter for the same object, key and interval, and divide. A byte total accumulated across many small transactions is protocol overhead, not payload: hundreds of megabytes of `bytes_out` at under 200 bytes per packet is polling, not exfiltration. **Read `../architecture/metrics.md` before publishing any such figure** — it carries the ratio bands, the transaction-count and largest-request cross-checks, and the purpose-built bulk-transfer counter.

---

## Records

A `search_records` call selects **types**, a **filter**, a **window**, and optional sort and pagination. The envelope is `{records, has_more, next_offset, clamped_limit, …}`; `limit` is clamped to 1000 per call (`../../SKILL.md`).

⚠️ **On RevealX 360, record search is rate-limited, and the limit is tighter than its message suggests.** It behaves as a bucket of **about 10 queries that refills at about one per 10 seconds**, then `429 "You have reached the maximum number of record queries. …"`. Pace anything past the first few at one query per 10 s. Treat a 429 as "wait 10 s and retry", never as an empty result: a census that records it as zero silently drops a type. **`offset` is refused on 360**, although page one still reports `has_more: true` with a `next_offset` — so from here you get **at most 1000 records per query on 360: split the window instead of paging.** Every record path needs Premium Investigation on 360; without it each one is a `403 "The specified path is invalid."`.

- **`types`** — name one or two specific types. `_all` is expensive and rarely wanted. For protocols split across request and response types, query the pair when the question turns on the answer (`../../SKILL.md`, *Paired record types*).
- **Filter operators.** Strings: `=`, `!=`, `~` (contains), `!~`, `startswith`, `exists`, `not_exists`. Numbers: `=`, `!=`, `>`, `<`, `>=`, `<=` — with the operand still a **string**, e.g. `"400"`. IP fields: `=` / `!=`, and CIDR on newer firmware. Booleans: `=` with `"true"` / `"false"`. Combine with compound `and` / `or` / `not` and a `rules` array, up to two levels deep.
- **Special fields:** `.any` (full text across the record), `.ipaddr` (any IP field), `.port` (any port field).
- **Filtering by device.** Records reference devices by **discovery_id** — there is no device-OID field on records. OR across all four reference fields to catch the device whichever side of the transaction it was on:

  ```json
  {"operator": "or", "rules": [
    {"field": "client",   "operator": "=", "operand": "<discovery_id>"},
    {"field": "server",   "operator": "=", "operand": "<discovery_id>"},
    {"field": "sender",   "operator": "=", "operand": "<discovery_id>"},
    {"field": "receiver", "operator": "=", "operand": "<discovery_id>"}
  ]}
  ```

  For an IP-only participant with no device, filter `.ipaddr` against the IP instead.
- **Compound filters** combine a participant with the suspicious attribute — participant `and` `statusCode >= "400"`. Numeric operands are still strings.
- **Discovering fields.** Every type has its own field set. Fetch one record with `limit: 1` and read `_source` keys before building filters (`../../SKILL.md`, *Processing output*). The appliance's record-type catalogue (`GET /records/formats`) is REST-only and unreachable here; one real record is the field list.

Rows arrive under `records[]`, each with `_id`, `_type`, `appliance`, and a `_source` object holding the fields — including `_source.first` / `_source.last`, the flow timing you need for packets.

**Size expectation: roughly 1 KB per record** (a 500-row page of `~dns_request` or `~flow` is about 450 KB), and an hour of `~dns_request` on even a small deployment can hold tens of thousands of records. This is the heaviest routine pull. The `search_records` envelope has no `total`, so you cannot ask how many matched — only whether more remain (`has_more`). There is no server-side `summarize` over records from this CLI (`../querying/eql.md`), so **when you only need counts, prefer a keyed `_detail` metric**; when only records carry the dimension, pull bounded windows to `evidence/`, count with `jq`, and state the window and whether `has_more` was still true.

**For a rate or a percentile no metric carries** — a cache hit rate, a per-URI latency percentile, an error-class ratio with no breakdown metric — records bucketed client-side by `_source.timestamp` are the only route to a defensible figure, and a routine one. Check `has_more` per slice before trusting a bucket: a truncated slice under-populates the buckets it covers (usually the most recent edge), and that looks like a drop in activity.

⚠️ **A `clientAddr` or `serverAddr` filter describes one direction of a host pair and hides the other.** The two directions between the same two hosts are different events: they can carry different accounts, different outcomes and opposite meanings, because a management platform reaching a workstation is not the workstation reaching the management platform. **So filter `.ipaddr` to catch both directions, or query the pair both ways** — and whichever you do, say which direction each finding describes.

⚠️ **A record type that does not exist returns an empty result, not an error.** `types: ["~msrpc"]` comes back empty with nothing to say so — indistinguishable from a real type that saw no traffic. Types split by direction far more often than they look (there is no `~dns` — it is `~dns_request` and `~dns_response`; likewise `~ldap_*`, `~kerberos_*`, `~rpc_*`, `~dhcp_*`, `~ssh_*`), and Microsoft RPC is `~rpc_request` / `~rpc_response` rather than any name containing *msrpc*.

**So when you are unsure of a type's name, enumerate what the entity actually produces.** A small `.ipaddr` search with no `types`, over a short window, and `jq -r '.records[]._type' | sort | uniq -c` lists the types that address appears in; widen only if the window was too quiet.

⚠️ **The same silence covers a field that belongs to a different record type.** A field present somewhere in the schema but not on the type you queried is accepted and matches nothing; only a field that exists nowhere is rejected. `~flow` names its endpoints `senderAddr` / `receiverAddr`, so a `clientAddr` filter there reads as "no traffic" and means "wrong field name". **Read a type's field names off the type itself** (*Discovering fields*, above) rather than carrying one over from a neighbouring type.

⚠️ **A degraded recordstore returns a zero that asserts it is complete** — `{"records": [], "has_more": false}`, with no flag to say otherwise. Intermittency, and why "is anything heavy running?" is not a usable test: `../interfaces/known-defects.md`, *A record search can return a zero that looks complete*.

**When a zero is surprising, the check is one extra call: a broad unfiltered control on the same record type, in the same moment.**

- Control comes back **non-zero** → the path is answering, so the zero is real.
- Control comes back **zero** → the path is degraded; your zero is not evidence. Wait and re-run, and do not report absence.

### Principal

**`user` belongs to the record type you read it from.** Every record type resolves its own principal from its own authentication exchange. SMB, remote-management, RPC, LDAP and Kerberos records covering the same two hosts in the same short window can each carry a different account, and all of them can be correct.

Query the protocol you intend to describe. **Where two protocols between the same pair of hosts show different principals in the same window, that divergence is a finding, not an inconsistency to reconcile** — a service account doing service-account things over one protocol while a privileged account opens an interactive session over another is two events, and flattening them into one sentence loses the interesting half.

`user` is also frequently unset: count the rows with no `user` before quoting any share of activity by account.

⚠️ **Principal values arrive in inconsistent case.** `administrator@` and `Administrator@` are one account; fold case (`ascii_downcase` in `jq`) before counting or naming accounts, or a single principal gets reported as two and a per-account share is computed against the wrong denominator.

### Outcome

Whether an interaction *succeeded* is carried in a different field under a different name on every record type, and some types carry none at all. Read the type's own fields before characterising any protocol interaction as successful, failed or routine — the `extrahop-triage` skill keeps the type-to-outcome-field map — and never assume one type's success field exists on another.

---

## Packets

`download_pcap` retrieves raw PCAP for a window plus a BPF, and is the most expensive pull there is. **Read `../querying/packets.md` before the first packet search of a session** — window choice from transaction vs `~flow` records, matching the filter to the layer, why `limit_bytes` is not a cap, and how to keep an existence check from manufacturing a false negative.

---

## EQL

The ExtraHop Query Language is the only way to group or summarize server-side. This CLI exposes it over detection logs and network users only (`search_detectionlogs`, `search_networkusers`, with `get_eql_syntax`, `get_eql_schema` and `get_eql_fieldvalues`). **Read `../querying/eql.md` before writing an EQL query** — the window, query form, aggregation limits, operators and response traps.

---

## Traps worth knowing before you start

- **Sample count is part of the finding.** A percentile over four samples is not a percentile. Carry `n` alongside any distribution you report, and say when a window is thin rather than letting the number imply confidence it has not earned.
- **Gaps are data.** A flat line because nothing was observed means something different from a flat line because the measure was steady. Distinguish them, and say which.
- **An aggregate hides its composition.** See the pitfall in `data-model.md` — a device's `tcp` or `net` totals every peer at once, and nothing in the response says so.
- **Empty is not zero.** `stats[]` comes back empty when the object had no traffic in the window. That is a valid result, not an error — and not proof the traffic never happened, if the window predates retention. The full checklist before believing an empty result is in `../../SKILL.md`, *Empty Metric Responses*, and *Rules that hold everywhere*.
