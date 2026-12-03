# Health Check Methodology

Procedures for running a health check through `./excli-interface`. The
numbers they apply (thresholds, gates, breakdown names, baselines, TCP math,
workload inference) are in `domain-knowledge.md`; load it before assessing any
tier. Exact JSON shapes are tool-specific: read `./excli-interface TOOL -help`
before first use.

## Pre-Assessment Gates

Every scope runs the same gates before any verdict, Normal included
(`domain-knowledge.md`, *Pre-Assessment Checks* and *Evidence Sufficiency*):

1. **Freshness.** Newest `net:bytes` bucket per sensor. > 10 minutes stale is
   Insufficient Evidence: return immediately and stop. 5-10 minutes lowers
   confidence to Medium.
2. **Minimum activity** for the category that would drive the verdict.
3. **Baseline validity** for any change claim or `(new)` / `(chronic)` /
   `(recovered)` marker.
4. **Asymmetric routing** (`tcp:unidirectional_flows`) before any TCP
   transport verdict.

If a gate fails for the driving category, that category is Insufficient
Evidence. Report the raw counts and offer a longer window.

## Metric Scope Model

- `capture`: sensor-level aggregates with bare categories (`http`, `dns`,
  `net`, `tcp`, `app`). Good for environment screening. At capture scope DNS,
  LDAP, DB and AAA carry only `rsp` and `rsp_error` (no `req`); HTTP carries
  `req`, `rsp`, `rsp_error`. Asking for `dns:req` there fails and silently drops
  DNS from the screen.
- `device`: per-device metrics by OID; protocol categories need `_server` or
  `_client`.
- `device_group`: group-level aggregation over member devices, same categories
  as device. The fleet screen when capture ids are out of reach.
- `application`: application rollups when the environment defines them.

Capture scope is a screening layer, not a substitute for device evidence: it
lacks device processing latency, detailed error classes, and peer-specific TCP
transport. Move to device or group scope before attributing a capture-level
signal to a host or dependency. Scope rules and the bucket-time convention
(a bucket's `time` is the end of the bucket, for timeseries and totals alike) are in
`../../extrahop-excli/references/core/querying.md`.

## Procedures

### Pre-check, every scope

Run the freshness gate first: `net:bytes` at capture level (single sensor,
`object_ids: [0]`) for the most recent 5 minutes, or at device-group level on a
console (below). The verdict covers only the sensors the gate reached. Before
reporting that a device or the deployment stopped, check the other sensors and
the device's records, as `../../extrahop-excli/references/core/connect.md`
describes.

### Environment

1. Discover the sensors and the screening objects (capture on a single sensor;
   built-in device groups on a console).
2. Screen per sensor with `total` bucketing: `app:bytes` top-N (capture only),
   protocol volume and error aggregates (`rsp`, `rsp_error`; `req` only where
   the scope carries it), `tcp:desync`, `tcp:unidirectional_flows` (capture
   only), and the same over a baseline window.
3. Evidence sufficiency per non-trivial protocol, then the volume-drop scan.
4. Drill into devices **only** for protocols flagged by errors or a volume
   drop. Rank a bounded top set with `total_by_object` rather than enriching
   the fleet.
5. Two-pass classification, HSI per category, per device and fleet, role
   weighting, and multi-tier correlation on anything Warning or Degraded.
6. Report.

### Device

1. Resolve the device with `search_devices` (name it with an exact
   `name` filter before concluding it does not exist; a search that returns
   names you did not ask for has not filtered), then `get_device` for role,
   discovery id and identifiers. Do not guess identifiers.
2. **Find which protocols it is active on.** Upstream uses `GET
   /devices/{id}/activity`, which `./excli-interface` does not wrap. Substitute:
   query `app:bytes_in` / `app:bytes_out` at device scope (keyed by L7
   protocol) with `total` over the window and `timeseries` over a longer span.
   A protocol present in the long span but absent recently is a device that
   *stopped* doing something; that is different from never having done it. A
   device carrying only L2 traffic is still passing frames; read the L2
   guidance in `../../extrahop-excli/references/core/querying.md` before
   calling it idle.
3. **Workload inference** for DB and HTTP before applying latency thresholds
   (`domain-knowledge.md`, *Workload Inference*). Without the software call,
   the workload is inferred; say so.
4. Query all relevant protocol categories (with the `_server` / `_client`
   suffix) plus TCP and latency percentiles, current window and baseline.
5. Volume-drop check, two-pass classification per protocol, activity gates and
   temporal pattern.
6. HSI, role weighting, and multi-tier correlation, promoting any downstream
   root cause to a first-class drill-down.
7. Compare with same-role peers when valid. Run the matching playbook in
   `playbooks.md` for every Warning or Degraded category.

### Protocol fleet

1. Screen the protocol at capture level (or on the matching built-in device
   group) across sensors.
2. Discover the fleet by a verified role or observed protocol activity.
3. Workload inference per device.
4. Assess a sample of up to 10 devices, each against its own baseline including
   the volume-drop check. Say when the population was sampled or truncated.
5. Peer comparison against the fleet median, outliers by the MAD test.
6. Fleet HSI, sample-weighted, checked for bimodality.
7. Report ranked worst first, calling out fleet-wide versus localized; a
   bimodal fleet is "mostly healthy with N outliers", not an average.

## Capture metrics on a console

The step environment checks fail on most often. **On a console, `capture`
with `object_ids: [0]` fails with
`invalid stat name 'extrahop.capture.<category>'`**: a bad-object-id error,
not a bad category and not an absence of traffic. The working ids are the
per-sensor network ids from `GET /networks`, and `./excli-interface` does not
wrap that call, so on a console capture-level screening is normally not
possible. If the user supplies the ids, use them.

Do not abandon the check: **screen on built-in device groups instead.**
`search_devicegroups` with `type: "built_in"` (and an explicit `limit`) returns
role- and activity-scoped groups (DNS Servers, Domain Controllers, Databases,
HTTP Server Activity and so on), and `execute_metric_query` with
`object_type: "device_group"` gives a fleet-level protocol view per sensor.

It is a working substitute, not an equal:

- it covers only what the groups cover and omits devices no group matches;
- the **asymmetric-routing check is capture-scope only, so it is unavailable**;
- the freshness gate still runs: query the group's `net:bytes` with
  `timeseries` over the last few minutes and compare each sensor's echoed
  `until` with the current time. It covers only sensors the group's members
  are on; name any sensor it did not reach.

Say which screen you ran, name the asymmetric-routing check as the one you
could not perform, and cap confidence accordingly: a Warning reached this way
is Medium confidence at best. Record each group's member count as of the query
(dynamic groups change), per `reporting.md`.

## Query Strategy

Start broad; drill to device level only where screening flagged something by
errors **or** a volume drop. Batch metric specs from one category into a single
query, and always set `limit` explicitly: the default is a cell count that can
silently drop sensors and buckets.

- **Device latency for HSI:** `object_type: "device"`, `_server` suffix,
  percentiles `[10, 25, 50, 75, 90, 95, 99]` (`domain-knowledge.md`,
  *Dataset / Sampleset Metrics*). Records carry status and processing time per
  transaction, for placing errors.
- **Volume tracking:** query `:rsp` alongside `:rsp_error` so a volume drop is
  visible.
- **Requests against responses:** where the category carries both `req` and
  `rsp` (device and device-group scope), compare them on the window and the
  baseline. A large share of requests with no response is either one-way
  visibility (the feed carries one direction) or real non-response, and they
  need different fixes. The asymmetric-routing check separates them where
  capture metrics exist; where it cannot run, report the gap and its baseline
  value in **Drill in further** rather than leaving it out of a Normal verdict.
- `cycle: "auto"` unless tool help or a boundary sweep needs an explicit cycle.

### When to use records

Record search is expensive and retention-bounded. Drill into it **for a
verdict** only when a category is Degraded, or Warning with a sustained pattern
(> 50% of buckets) and the window fits inside retention, or when the user asks.

**Two record uses are census, not drill-down, and this gate does not hold them
back:** establishing what is anomalous when the request names a window rather
than a fault (the census rule in `../SKILL.md`), and the boundary sweep below.
Both are bounded by construction: a boundary window is seconds wide. Run the
census on keyed metrics where one exists and on records only for what metrics
do not carry. For example, `redis_server:method` returns requests by verb for a
device, and `redis_server_detail:method` returns verb x client address in one
call, each inner key carrying the client's `device_oid`, so "which client did
what" costs one metric query, and the pivot to a device is already in the
response.

Records through `./excli-interface` are filter-only (no EQL `summarize`), so a
record census means pulling rows over a narrow window with an explicit `limit`
and counting client-side with `jq` in `scratch/`. Check field names on one
record first, read `has_more` before trusting a count, and narrow the
*window*, not the type list, when a pull is truncated. State the bound behind
any count ("first 2,000 of more").

## Boundary sweep

Onset and recovery are where cause and remediation sit, and neither is
reachable through a filter derived from the fault, because they are not part
of the fault. Once either boundary is localized to the second, ask what the
whole capture was doing across about ±60 s of it. At onset: what changed just
before. At recovery: what **started**, not only what resumed. An intervention,
and any workload that was blocked on the failed resource, appear here and
nowhere else.

**Metric form (upstream's cheap path; normally unavailable here).** Upstream
queries `object_type: "system"`, `metric_category: "capture"`, spec
`record_count_detail` ("Capture System Health, Record Count by Type"),
`cycle: "30sec"`, with the **packet sensors' node ids only**, taken from
`GET /appliances` entries whose `platform` is `discover`. `./excli-interface`
does not wrap `GET /appliances`, so use this form only if those node ids are
supplied. If you do: pass an explicit `limit` (the default can drop a whole
sensor and most buckets, reported only in `limit_truncation`), and never
include the console's id: a keyed `system` metric fails if the object set
includes the console
(`../../extrahop-excli/references/interfaces/known-defects.md`).

**Record form (the usual path here).** Pull records over the ±60 s span with no
type restriction and a predicate every record carries
(`{"field": ".ipaddr", "operator": "exists"}`), an explicit `limit`, and check
`has_more`. Count rows by record type client-side, and diff against the same
span before onset. Two unfiltered minutes can hold tens of thousands of
records: narrow the window, not the types.

**That census answers which record *types* started, and only that.** A
workload starting inside a type that is already active, or inside one still
decaying from the fault, is invisible in it: a few hundred new
`~dns_request` records landing in buckets that already carry over a thousand do
not show in a type-level count. So when the boundary sits inside an active
type, census the type's own discriminating field (`serverAddr`, `qname`, `uri`,
`method`, `reqKey`) over ±60 s and diff it against the same span before onset.
Prefer a keyed `_detail` metric for that diff where one exists. The type-level
series tells you where to look, not that there is nothing to find.

## Temporal Pattern

Use time-series buckets when the shape affects severity:

- sustained: > 50% of buckets affected; full severity;
- transient: < 20% of buckets affected; reduce severity by one level unless
  impact was severe;
- intermittent: 20-50%; report the aggregate severity and the pattern;
- step change: name the transition time and assess the post-change state.

A metric bucket's `time` labels the **end** of its window, for timeseries and
totals alike: an event belongs to the first bucket labelled after it. If the
tool help says a timeseries bucket's `time` is its start, the help text is wrong
(`../../extrahop-excli/references/core/querying.md`, *Metrics*).

## Downstream Correlation and Playbooks

Before finalizing Warning or Degraded, apply the multi-tier correlation table
in `domain-knowledge.md`, then run the matching recipe in `playbooks.md`.
When a downstream tier is promoted to likely root cause, record a `pivot` in
the investigation plan before drilling into it.
