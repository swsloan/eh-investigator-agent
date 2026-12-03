# ExtraHop NPM Domain Knowledge

Metrics model, error classification rules, evidence-sufficiency gates, health
thresholds, baselines and per-tier failure modes. Load before assessing any
specific tier. The procedures that apply these numbers are in
`methodology.md`; the cache tier is in `caching.md`.

Every query here runs through `./excli-interface TOOL -json '{...}'`. Example
values are illustrative, not figures from the connected system.

---

## Pre-Assessment Checks

### Data Freshness Gate

Stale data is the worst failure mode. Query `net:bytes` for the most recent
5-minute window (`bucketing: "timeseries"`, `cycle: "auto"`) at capture level,
or at device-group level where capture ids are unobtainable (`methodology.md`,
*Capture metrics on a console*). Compare each sensor's echoed `until` and newest
bucket with the current time: a relative window resolves against the sensor's
latest metric data, so a sensor whose metrics stopped returns old buckets that
look recent.

| Most recent data | State | Action |
| --- | --- | --- |
| <= 60 s old | Fresh | Proceed normally. |
| 60 s - 5 min | Slightly stale | Proceed. Note in Key insight only if it matters. |
| 5-10 min | Stale | Reduce confidence to Medium. Recommend investigating ingestion. |
| > 10 min | Very stale | Return `Insufficient Evidence` regardless of other metrics. |
| No data | No data | Return `Insufficient Evidence`; investigate deployment, credential or scope. |

Runs once per assessment, applied to all scopes. For multi-sensor environments,
check per sensor; scope the verdict to fresh sensors and call out blind spots.
Before reporting that a device or the deployment stopped, check the other
sensors and the device's records: a host whose metrics end on one sensor can be
current on another, and a sensor's records can stay current while its metrics
have stopped (`../../extrahop-excli/references/core/connect.md`).

---

## Metrics Model

Object scopes (`object_type` on `execute_metric_query`):

- **Device** (`device`): per-device metrics by OID from `search_devices`.
  Primary scope for host-level analysis.
- **Device group** (`device_group`): aggregated across a group's devices; same
  categories as device. Group ids come from `search_devicegroups`.
- **Application** (`application`): admin-defined application groups.
- **Capture** (`capture`): per-sensor aggregates across all traffic.
  - On a single sensor, `object_ids: [0]` works.
  - On a console, `capture` with `[0]` fails with
    `invalid stat name 'extrahop.capture.<category>'`: a bad-object-id error,
    not a bad category and not an absence of traffic. The per-sensor ids come
    from `GET /networks`, which `./excli-interface` does not wrap. See
    `methodology.md`, *Capture metrics on a console*.
  - Bare category names (`http`, `dns`, `ssl`, `tcp`), no `_server`/`_client`
    suffix.
  - No latency (`tprocess`), no TCP transport health (rto, rtt, aborted), no
    error-type breakdowns: those need device-level queries.
- **System** (`system`): appliance self-metrics. Object ids are sensor node
  ids, which no wrapped tool returns; usable only when ids are supplied out of
  band.

Always verify category and stat names with `search_metric_catalog`, and read
`object_type` off the catalog entry.

### General Categories (no `_server` / `_client` suffix)

Most stats here are device-scope; capture scope carries only what
*Capture-Level Categories* lists below.

| Category | Stats | Type | Indicates |
| --- | --- | --- | --- |
| **net** | `bytes` | count_rate | Throughput |
| **net** | `pkts_in`, `pkts_out` | count | Packet volume by direction |
| **net** | `external_bytes_in`, `external_bytes_out` | count | Internal vs external traffic |
| **tcp** | `rto_in`, `rto_out` | count | Retransmission timeouts (severe loss) |
| **tcp** | `retrans_out` | count | Fast retransmissions (moderate loss). **There is no `retrans_in`**: asking for it fails the whole query with `Provided spec name or category is incorrect` |
| **tcp** | `rto_multi_in`, `rto_multi_out` | count | **Flow stalls**: multiple consecutive RTOs (most severe) |
| **tcp** | `aborted_in`, `aborted_out` | count | Connection resets |
| **tcp** | `connected`, `accepted` | count | Outbound / inbound connections |
| **tcp** | `rtt`, `setup_time` | dataset | Round-trip / handshake time |
| **tcp** | `zwnd_in`, `zwnd_out` | count | Zero-window events (buffer exhaustion) |
| **tcp** | `syn_unanswered_in`, `syn_unanswered_out` | count | Unreachable service signal |
| **tcp** | `rcv_throttle_in`, `rcv_throttle_out` | count | Receive-window throttles |

**Directional stats are device-scope; undirected aggregates are capture-scope.**
This is a rule, not a quirk of one category:

| stat | device scope | capture scope |
| --- | --- | --- |
| `net:pkts_in` / `pkts_out`, `bytes_in` / `bytes_out` | yes | no |
| `net:bytes`, `net:pkts` | yes | yes |
| `app:bytes_in` / `bytes_out` | yes | no |
| `app:bytes` | no | yes |

Both directions fail with the same message, `Provided spec name or category is
incorrect`, which names the category when the problem is the scope. If a spec
that works at one scope is rejected at the other, try the directional or
undirected counterpart before hunting the catalog.

### Protocol Categories (device level: MUST use `_server` / `_client`)

| Bare name | Device categories | Key stats |
| --- | --- | --- |
| **http** | `http_server`, `http_client` | `req`, `rsp`, `rsp_error`, `tprocess`, `rsp_ttlb`, `rtt`, `status_code` |
| **dns** | `dns_server`, `dns_client` | `req`, `rsp`, `rsp_error`, `tprocess`, `req_timeout`, `rsp_rcode` |
| **ssl** | `ssl_server`, `ssl_client` | `connected`, `aborted`, `expired_cert`, `self_signed`, `weak_ciphers`, `rtt`, `version` |
| **cifs** (SMB) | `cifs_server`, `cifs_client` | `req`, `rsp`, `rsp_error`, `access_time`, `rtt`, `bytes_read`, `bytes_write` |
| **ldap** | `ldap_server`, `ldap_client` | `req`, `rsp`, `rsp_error`, `tprocess`, `rtt`, `error_msg_short` |
| **kerberos** | `kerberos_server`, `kerberos_client` | `req`, `rsp`, `rsp_error`, `tprocess`, `account_lockout`; `error_msg` on `kerberos_server_detail` |
| **db** | `db_server`, `db_client` | `req`, `rsp`, `rsp_error`, `tprocess`, `rsp_ttlb`, `rtt` |
| **redis** | `redis_server`, `redis_client` | `req`, `rsp`, `rsp_error`, `tprocess`, `method`; keyed breakdowns on `redis_server_detail` (see `caching.md`) |

### Capture-Level Categories (bare names)

| Category | Key stats | Indicates |
| --- | --- | --- |
| **app** | `bytes` at capture scope; `bytes_in` / `bytes_out` at device scope (topn_set by L7 protocol) | Traffic volume by protocol |
| **net** | `bytes`, `pkts`, `external_bytes_in`/`out` | Throughput, internal vs external |
| **tcp** | `desync`, `unidirectional_flows`, `external_accepted` | Network-level anomalies. Capture TCP does NOT include rto, rtt, aborted, setup_time. |
| **http** | `req`, `rsp`, `rsp_error` | Aggregate HTTP. No latency at capture level. |
| **dns** | `rsp`, `rsp_error` | Aggregate DNS. No `req`, no rcode breakdown at capture level. |
| **ldap**, **db**, **aaa** | `rsp`, `rsp_error` | Aggregate counts, no `req` (aaa = RADIUS/TACACS-class auth, not Kerberos) |
| **ssl** | `decrypted_total`, `secret_decrypted_total`, `static_decrypted_total` + topn-by-certificate sets | Decryption accounting only; all zero when decryption isn't configured. No session-health stats (`connected`/`aborted` are device scope). |
| **cifs** | `bytes_read`, `bytes_write`, `fsinfo_bytes` | SMB byte volume only; `req`/`rsp`/`rsp_error` are device scope. |

**Not capture-level categories at all:** `kerberos`. Querying it at capture
scope returns `Provided spec name or category is incorrect`; every `kerberos`
catalog entry carries `object_type: "application"`. Screen Kerberos at device
scope against the DC fleet (or the Domain Controllers built-in group) instead.
Because the same message covers a bad stat name, a bad category and a valid
category at the wrong scope, read `object_type` off the catalog rather than
reading the error.

### Dataset / Sampleset Metrics

Metrics of type `dataset` (`rtt`, `setup_time`, `tprocess`, `rsp_ttlb`,
`access_time`) and `sampleset` take a `calc_type`:

- `calc_type: "mean"`: the mean.
- `calc_type: "percentiles"` with `percentiles: [10, 25, 50, 75, 90, 95, 99]`
  (or `[50, 95]` for a quick check): those percentiles.

Upstream observed that `execute_metric_query` requires one of the two and
returns percentiles only; the exact distribution (`{value, freq}` pairs) comes
from a REST call `./excli-interface` does not wrap. If the live
`execute_metric_query -help` documents that a dataset query without
`calc_type` returns `{freq, value}` samples, use that for exact HSI buckets;
otherwise percentiles are the route and HSI buckets are an estimate (see
*HSI Bucket Counts*).

### Device Roles

Role values accepted by `search_devices` are in that tool's `-help`; an
unsupported role returns a 400.

---

## Two-Pass Error Classification

Not all protocol "errors" indicate degradation. Many protocols use error
responses as normal operation. Always:

1. Query aggregate `rsp` and `rsp_error` (Pass 1).
2. Query the breakdown metric (Pass 2). Classify each class as benign or
   actionable.
3. Compute final status from the actionable rate.
4. **Say in the report that you did it.** A reclassified rate is not the
   number the reader would get from the product's own error counter, so an
   undisclosed one is indistinguishable from a mistake, or from an attempt to
   make a problem look smaller.

**Disclosure is part of the method.** Name the excluded class, and give the
raw rate alongside the actionable one whenever both are non-trivial (Example 3
in `reporting.md`).

**Excluding a class from the rate does not exclude it from the
investigation.** A benign class that *moves* is a finding even though it
contributes nothing to the actionable rate. A two-minute burst of lookups for
non-existent names can take NXDOMAIN from about 1% of responses to over half;
two-pass classification applied mechanically returns an actionable rate near
zero and a Normal verdict, and the event disappears. So compare each excluded
class against its own baseline too: a large rise in NXDOMAIN is name-space
enumeration, a DGA or a misconfigured client; in `KDC_ERR_PREAUTH_REQUIRED`, a
client retry storm; in `referral`, a directory topology change. Report it as a
finding in its own right, or hand it to triage.

**Breakdown category naming.** The breakdown is a `topn_set` stat queried via
`metric_category`. **Omit `key1` to get every key.** `key1` is a filter, not a
required argument; a bare wildcard (`"*"`, `".*"`) matches nothing and returns
an empty list with success, and a regex must be wrapped in slashes
(`"/.*/"`). Some breakdown stats live on the base protocol category
(`http_server:status_code`, `dns_server:rsp_rcode`,
`ldap_server:error_msg_short`, `ssl_server:version`); others exist only on the
`_detail` variant (`kerberos_server_detail:error_msg`). If unsure on a given
firmware, confirm with `search_metric_catalog` rather than guessing the
`_detail` suffix, since a wrong category returns no data. Read keyed values per
`../../extrahop-excli/references/keyed-metrics.md`.

### HTTP: `http_server:status_code` (topn_set, key1: string)

| Code range | Classification | Notes |
| --- | --- | --- |
| **5xx** | Actionable | Server-side failures impacting users |
| 4xx | Exclude, informational | Client errors, auth challenges, rate limiting |
| 3xx | Exclude, benign | Redirects, cache revalidation |

**HTTP error rate = 5xx / `rsp`**

### DNS: `dns_server:rsp_rcode` (topn_set, key1: string)

| Code | Classification | Notes |
| --- | --- | --- |
| **SERVFAIL** | Actionable | Upstream failure or misconfiguration |
| **FORMERR** | Actionable | Malformed query: client or resolver bug |
| NXDOMAIN | Exclude, benign | Normal with DNSBL, WPAD, AD discovery, reverse DNS |
| REFUSED | Context-dependent | Normal for authoritative servers refusing recursive queries |

**DNS error rate = (SERVFAIL + FORMERR) / `rsp`**

### Kerberos: `kerberos_server_detail:error_msg` (topn_set, key1: string)

**Benign:** `KDC_ERR_PREAUTH_REQUIRED` (standard pre-auth negotiation; usually
the highest-volume "error" and completely normal).

**Actionable:** `KDC_ERR_PREAUTH_FAILED` (wrong password),
`KDC_ERR_CLIENT_REVOKED` (account disabled or locked), `KDC_ERR_KEY_EXPIRED`
(expired password), `KDC_ERR_C_PRINCIPAL_UNKNOWN` (unknown account),
`KDC_ERR_S_PRINCIPAL_UNKNOWN` (unknown service), other policy, lockout or
privilege errors.

Also check scalar metrics: `account_lockout`, `user_auth_error`,
`computer_auth_error`, `user_policy_error`, `computer_policy_error`.

**Kerberos error rate = actionable / `rsp`**

### LDAP: `ldap_server:error_msg_short` (topn_set, key1: string)

**Benign:** `referral` (normal in multi-domain AD), `noSuchObject` (common in
authorized directory enumeration).

**Actionable:** `invalidCredentials`, `insufficientAccessRights`,
`unavailable` / `busy`, `operationsError`, `unwillingToPerform`.

**LDAP error rate = actionable / `rsp`**

### Redis: `redis_server_detail:rsp_error` (topn_set, key1: string)

The benign and actionable classes are in `caching.md`, with the rest of the
cache tier. **Redis error rate = actionable / `rsp`.**

### Database and SMB/CIFS

Error semantics are environment-specific. Treat raw error rates as signals,
then inspect breakdowns or records for the actual failure mode before a hard
verdict.

### SSL/TLS

No single error-rate model. Assess across dimensions:

- **`aborted` / `connected` ratio:** > 5% may indicate handshake failures.
  First check whether aborts correlate with scanner, health-probe or monitor
  activity (intentional aborts).
- **`expired_cert`:** informational; verify renewal is in progress.
- **`self_signed`:** informational; common on internal services.
- **`weak_ciphers`:** informational security finding.
- **`version` distribution** (`ssl_server:version`, topn_set): flag TLS 1.0 /
  1.1 as a security or compliance finding.
- **`client_handshake_failure`** (if available): actionable; a cipher or
  version mismatch indicates a real configuration problem.

---

## Health Thresholds

Apply only after error classification and only when activity gates are met.

### Error Rate Thresholds

| Indicator | Normal | Warning | Degraded |
| --- | --- | --- | --- |
| TCP retransmission (per packet) | < 0.1% | 0.1-1% | > 1% |
| TCP RTO events per connection | < 0.5/conn | 0.5-2/conn | > 2/conn |
| TCP abort ratio | < 2% | 2-10% | > 10% |
| HTTP error rate (5xx only) | < 1% | 1-5% | > 5% |
| DNS error rate (SERVFAIL + FORMERR) | < 0.5% | 0.5-2% | > 2% |
| Kerberos error rate (actionable) | < 1% | 1-5% | > 5% |
| LDAP error rate (actionable) | < 1% | 1-5% | > 5% |
| SSL/TLS abort ratio | < 2% | 2-5% | > 5% |
| Database error rate | < 1% | 1-5% | > 5% |
| SMB/CIFS error rate | < 1% | 1-5% | > 5% |

### Latency Thresholds (`tprocess` p50)

| Protocol | Normal | Warning | Degraded | Notes |
| --- | --- | --- | --- | --- |
| HTTP, application | < 200 ms | 200 ms-1 s | > 1 s | The default |
| HTTP, static / CDN edge | < 50 ms | 50-200 ms | > 200 ms | When role indicates a static or caching tier |
| DNS, authoritative | < 5 ms | 5-20 ms | > 20 ms | Answering directly from zones |
| DNS, recursive/forwarding | < 50 ms | 50-200 ms | > 200 ms | Querying upstream |
| Database, OLTP | < 100 ms | 100-500 ms | > 500 ms | Transactional (default) |
| Database, OLAP / DW | < 5 s | 5-30 s | > 30 s | Analytical (see *Workload Inference*) |
| LDAP | < 50 ms | 50-200 ms | > 200 ms | |
| Kerberos | < 20 ms | 20-100 ms | > 100 ms | |
| SMB (`access_time`) | < 50 ms | 50-200 ms | > 200 ms | |
| Redis / cache | < 1 ms | 1-5 ms | > 5 ms | Sub-millisecond when healthy. Latency is a weak health signal for a cache; see `caching.md` |

Workload inference is critical: applying OLTP thresholds to a data warehouse
produces false Degraded verdicts on every check.

### TCP Transport Thresholds

| Indicator | Normal | Warning | Degraded |
| --- | --- | --- | --- |
| RTT versus valid baseline | < 2x | 2-5x | > 5x |
| Setup time (p50) | < 100 ms | 100-500 ms | > 500 ms |
| Flow stalls (`rto_multi_in` / `rto_multi_out`) | 0 or near zero | > 0.1 per 100 conns | > 1 per 100 conns |
| Zero-window events (`zwnd_in` / `zwnd_out`) | < 1 per 100 conns | 1-10 per 100 conns | > 10 per 100 conns |
| Unanswered SYN ratio | < 1% | 1-5% | > 5% |
| Throughput change | within 2x baseline | 2-5x deviation | > 5x or near zero |

(Upstream lists RTT Warning as 2-3x and Degraded as > 5x, leaving 3-5x
unbanded; this fork keeps 2-5x as Warning so every value has a band.)

### TCP Retransmission Math

**`rto_out` is inferred, not observed.** The sensor keeps a per-peer TCP state
machine for both sides, computes a smoothed round-trip time from it, and counts
an RTO when a retransmission *should have* fired by that model. So the figure
can legitimately disagree with what either endpoint reports, and it degrades
when the sensor sees only one direction of a conversation. That is why the
asymmetric-routing gate (`tcp:unidirectional_flows` < 25%) has to pass before
any retransmission finding is trustworthy. Treat a high `rto_out` behind a
failed routing gate as unmeasured, not as a transport fault.

`rto_out`, `retrans_out`, `connected`, `accepted` are all counts. Two formulas
with distinct semantics:

**Form A, events per connection** (use when `pkts_out` is unavailable):

```text
events_per_conn = (rto_out + retrans_out) / (connected + accepted)
```

An event rate, NOT a probability. It can exceed 1.0 on busy servers: one
congested long-lived connection emits many RTOs. Don't describe it as a
percentage; use the events-per-connection thresholds.

**Form B, per-packet rate** (preferred when `pkts_out` is available). It
always costs two queries: `rto_out` is a **tcp** stat and `pkts_out` is a
**net** stat, so no single `metric_specs` list returns both. At capture scope
it cannot be computed at all: `net:pkts_out` does not exist there, and the only
denominator is the bidirectional `pkts`, which measures something different.
Form B is a device-scope formula.

```text
per_packet_rate = rto_out / pkts_out
```

A true probability between 0 and 1. **Prefer Form B for verdicts.** When Form A
is high and Form B low, report a workload finding (long-lived connections), not
a transport finding.

**Direction matters.** `rto_in` reflects loss from clients; `rto_out` reflects
loss from the server. `zwnd_in` and `zwnd_out`, and initiator versus responder
perspectives, localize different sides of a problem too. Do not blend them into
one rate if the asymmetry changes the action.

---

## Workload Inference

Several latency thresholds depend on workload type. Run inference once per
device, reuse it for the assessment, and note it in Key insight. Prefer an
explicit user-specified workload type.

Upstream reads wire-fingerprinted server software from `GET
/devices/{id}/software`; `./excli-interface` does not wrap it. Check whether
`get_device` output carries a software or product field on this firmware; if
not, infer from the signals below and say the workload is inferred.

### Database: OLTP vs OLAP

| Signal | OLTP | OLAP / data warehouse |
| --- | --- | --- |
| `rsp_ttlb` p50 | < 200 ms | > 500 ms (often multi-second) |
| Request rate | Hundreds-thousands/sec | Tens/sec, often bursty |
| Bytes per response | Small (KB) | Large (MB+) |
| `tprocess` p50 baseline | 10-100 ms | 1-10 s |
| Ports | 1433, 3306, 5432 | Same + 8123 (ClickHouse), 21050 (Impala), 9090 (Vertica) |
| Naming hints | `db-prod`, `oltp-`, `app-db` | `dwh-`, `warehouse-`, `analytics-`, `dbt-` |

**Procedure:** query `db_server:rsp_ttlb` and `db_server:tprocess` p50 over a
recent stable window.

- p50 `rsp_ttlb` < 200 ms AND `tprocess` < 100 ms: **OLTP**.
- p50 `rsp_ttlb` > 500 ms AND `tprocess` > 1 s: **OLAP**.
- In between: **Mixed**. Apply OLTP (the more conservative band) with a note,
  and ask the operator to confirm before making a threshold-driven severe
  claim.

### HTTP: Application vs Static / CDN

Default is application server (200 ms / 1 s). Use static-content thresholds
(50 ms / 200 ms) when:

- p50 `tprocess` < 20 ms in baseline AND p50 `rsp_ttlb` < 50 ms, OR
- the device role is `web_proxy`, `cdn_edge`, or `load_balancer` with static
  backends, OR
- naming hints: `cdn-`, `cache-`, `static-`, `edge-`.

### Percentiles on a mixed-workload object measure the wrong workload

A device-level percentile pools every workload the object serves, and the
distribution is dominated by whichever workload is noisiest and highest
volume, rarely the one under investigation. A Kubernetes node exposing several
NodePort services, a web server hosting an API alongside static content, and an
appliance carrying a management console all return a `tprocess` distribution
that describes something other than the thing asked about. This is the
composition pitfall in `../../extrahop-excli/references/core/data-model.md`
applied to percentiles, and it is worse there, because a percentile reads as a
property of the object.

Check what else the object serves before trusting a device-level percentile:
query `app:bytes_in` / `app:bytes_out` at device scope (keyed by L7 protocol),
and the `_detail` categories for the protocol (for example
`http_server_detail` keyed by URI or host). When the object is mixed,
re-scope the measurement rather than abandoning it: pull records filtered to
the workload of interest over a narrow window with `search_records`, compute
percentiles of `processingTime` client-side in `scratch/`, and state the sample
size and whether the pull was truncated. A substitute proxy ("share of
responses over 300 ms") still needs the before/during/after distribution the
percentile would have given.

---

## Caching Tiers (Redis, Memcached)

**A cache can fail without slowing down.** A Redis instance refusing every
write with `OOM` answers in microseconds, so processing time, connections, TCP
health and liveness checks all stay nominal. Assess a cache from its error
breakdown, never from latency. Before assessing a cache tier, load
`caching.md`.

---

## Volume-Drop Detection

The most dangerous failure mode produces zero errors because zero traffic is
flowing. Always check request volume alongside errors and latency.

| Volume vs baseline | Status | Notes |
| --- | --- | --- |
| Within 2x | Normal | Typical variation |
| 2-5x drop or rise | Warning | Volume anomaly; investigate |
| > 5x drop toward zero | **Degraded, silent outage** | Service down, isolated, or in maintenance |
| > 5x rise | Warning, load event | Capacity event or workload shift; check errors and latency are still healthy |

A volume-drop verdict can be issued with normal error rates; that is the
point. Category in output: `<protocol>_request_volume`.

**Pair with peer behavior.** When a drop is detected on one device, check
whether same-role peers absorbed the load:

- **Load shifted cleanly** (peer volume up proportionally, peer healthy):
  source is silently offline; the peer is now a single point of failure. Add
  to operator actions.
- **No peer pickup:** broader service or client-side issue.
- **Peer overloaded:** cascading failure; escalate severity.

**Baseline gate:** if baseline volume is < 100 responses, don't issue a
volume-drop verdict; a "5x drop to 0" from a tiny baseline is noise.

---

## HSI Bucket Counts from Dataset Metrics

`tprocess`, `rtt`, `setup_time` and `access_time` are dataset metrics. With
the full distribution (`{value, freq}` pairs whose frequencies sum to the
response count), bucket counts are exact. There is no `histogram` calc type.
Through `./excli-interface` the distribution is normally out of reach (see
*Dataset / Sampleset Metrics*), so the buckets are usually an **estimate** from
percentiles; say so. On a mixed workload, interpolating between percentiles can
miss the true share by several points.

Percentile approximation: find the adjacent returned percentiles whose values
bracket `T` and `4T`, linearly interpolate the percentile rank at each
boundary, and multiply by total samples. The distribution does not mark which
samples were errors; count actionable errors as Frustrated, and place them
from records (`~http` records carry `statusCode` and `processingTime` per
transaction) when that matters. Because there is no joint latency/error
distribution, label HSI derived this way as an estimate and use it for
calibration or trend, never as the sole reason for a severe verdict.

| Protocol | T (ms) | 4T (ms) |
| --- | --- | --- |
| HTTP, app | 200 | 800 |
| HTTP, static | 50 | 200 |
| DNS, auth | 5 | 20 |
| DNS, recursive | 50 | 200 |
| DB, OLTP | 100 | 400 |
| DB, OLAP | 5000 | 20000 |
| LDAP | 50 | 200 |
| Kerberos | 20 | 80 |
| SMB | 50 | 200 |

---

## Evidence Sufficiency

### Minimum Activity Gates

Below these volumes, percentages are noise:

| Protocol | Minimum | If below |
| --- | --- | --- |
| HTTP, DNS, LDAP, Kerberos, CIFS, DB | >= 100 `rsp` | Report raw counts; classify **Insufficient Evidence** ("Low activity: 97 responses, below the 100 needed for a rate"), never Normal |
| TCP retransmissions | >= 1,000 connections OR >= 100K `pkts_out` | Report raw RTO counts; don't compute a rate |
| TCP zero windows | >= 500 connections | Don't assess zero-window health |
| SSL/TLS | >= 50 `connected` | Report raw counts |

The gates govern rate verdicts. If the user only asked for a count, give the
count.

### Asymmetric Routing

`tcp:unidirectional_flows` at capture level counts flows the sensor saw in only
one direction: almost always a deployment artifact that makes TCP-derived
metrics unreliable.

| `unidirectional_flows` / total flows | Treatment |
| --- | --- |
| < 10% | Normal, full confidence |
| 10-25% | Reduce confidence to Medium; caveat "asymmetric routing observed" |
| > 25% | Don't issue Warning/Degraded on TCP transport alone for this sensor; recommend investigating sensor deployment |

**The denominator.** Capture scope exposes `unidirectional_flows` but no total
flow counter. Upstream takes the denominator from system scope, `capture:flows`
("Capture System Health, Flows Created"), with each sensor's node id from
`GET /appliances`. `./excli-interface` does not wrap that call, so use the
ratio only when node ids are supplied out of band. `capture:flows` counts all
protocols while `unidirectional_flows` is TCP-only, so the ratio slightly
understates TCP asymmetry; acceptable for this gate.

**Without the ratio, read the absolute trend:** a stable low
`unidirectional_flows` count on a busy sensor is not asymmetry; a 10x+ step
change, or growth tracking total traffic, is; treat it like the ratio bands.
Where capture metrics are unavailable entirely (device-group screening on a
console), the check cannot run: say so and cap confidence. Never silently skip
it; the caveat belongs in Key insight either way.

### Baseline Validity

A baseline is **invalid** when:

- it crosses a maintenance window the assessment window doesn't;
- it spans a business-hours / off-hours boundary the assessment doesn't (or
  vice versa);
- the assessment crosses a weekend boundary the baseline doesn't (or vice
  versa);
- baseline data is missing or zero.

A missing, zero or incomparable baseline cannot support `(new)`, `(chronic)`
or `(recovered)`, and caps confidence at Medium at best.

### Confidence Rollup

| Condition | Confidence |
| --- | --- |
| Fresh, all driving categories above gates, comparable baseline, unidirectional < 10% | **High** |
| Driving category at the minimum gate, OR baseline crosses a boundary, OR unidirectional 10-25%, OR device-group screen in place of capture | **Medium**; state the caveat |
| Driving category below gate, OR unidirectional > 25%, OR baseline missing for a change claim | **Low**: the affected verdict is Insufficient Evidence, whatever it would otherwise have been |

Do not use a generic confidence label to rescue a verdict whose required
evidence failed. Downgrade the affected category and name what would make it
decidable.

---

## Baseline Selection

### Comparison Method

| Situation | Method |
| --- | --- |
| Single device, high volume (> 10K rsp), > 7d history | Historical (same-day-last-week) |
| Single device, moderate volume (100-10K rsp) | Peer comparison + historical |
| Single device, low volume (< 100 rsp) | Raw counts only, no rate-based verdict |
| Fleet check | Each device vs fleet median; flag > 2 MAD as outliers |
| First-of-its-kind device (no history) | Peer comparison only |

Historical comparison answers "did this device change?" Peer comparison
answers "is this device worse than its siblings now?" Use both when volume is
moderate and history exists.

### Historical Window

| Assessment window | Preferred baseline | Fallback |
| --- | --- | --- |
| <= 1 hour | Prior 1-hour block | none |
| 1-6 hours | Prior equivalent block | Same hour yesterday |
| 6-24 hours | Same period 7 days ago | Prior equivalent (with caveat) |
| > 24 hours | Same window 7 days ago | Prior equivalent (with caveat) |

Same-day-last-week avoids weekly batch-job boundaries. A Monday-morning prior
equivalent compares to Sunday, usually a poor comparison.

### Meaningful Deviation

Requires all three: the rate changes by more than 2x; the absolute difference
exceeds the activity gate; the baseline itself meets the activity gate.

### Peer Comparison

1. Resolve the device role and a bounded same-role peer population.
2. Compute the median for the shared metric (for latency, `tprocess` p95) and
   the median absolute deviation (MAD).
3. Treat values with `|value - median| > 2 * MAD` as outlier candidates,
   keeping the activity and visibility gates.
4. Report the absolute value and its rank ("4th of 12 peers, 1.8x the fleet
   median"), not only the multiplier.

---

## Multi-Tier Correlation

Most enterprise outages have a single root cause that propagates upward. Before
finalizing Warning or Degraded, look for downstream evidence.

| Degrading category | Check downstream | Downstream cause pattern |
| --- | --- | --- |
| HTTP 5xx on `http_server` | `db_server:tprocess` on backends; `tcp:rto_out` web to db | Backend latency rose at or before HTTP errors |
| HTTP `tprocess` elevated | Same + SSL handshake on outbound | Outbound dependency latency precedes elevation |
| HTTP 5xx or `tprocess` elevated where a cache is in the path | `redis_server:rsp_error` **and** its error breakdown on the cache tier, before the database | A cache rejecting writes, or missing wholesale, presents nominal latency while driving app errors and pushing load onto the DB; checking the DB first blames the tier that absorbed the fault |
| LDAP errors on a DC | Kerberos on same DC; `tcp:rto_out` to replication | If Kerberos is also down, treat as a single AD root cause |
| Kerberos errors on a DC | LDAP and DNS on same DC; replication | Same AD root cause |
| SMB/CIFS slowness | `tcp:rto_out` and `tcp:zwnd_in` on the file server | TCP layer precedes SMB symptoms |
| DB latency on `db_server` | `tcp:rto_out` to replication peers; storage (out of band) | Replication or storage as a common DB root cause |
| Web proxy / LB 5xx | Pool member health; aborts to specific backends | Single pool member failure cascading to the LB |

When a downstream cause is identified, the upstream verdict still reflects user
experience (HTTP 5xx is real), but the report's recommended actions target the
downstream tier.

---

## Device Role Relevance Weighting

| Device role | Primary (drives `overall_status` and HSI_device) | Secondary (reported, doesn't drive status) |
| --- | --- | --- |
| `http_server`, `load_balancer` | HTTP, SSL, TCP latency | net throughput, TCP retransmissions |
| `dns_server` | DNS, TCP | net throughput |
| `domain_controller` | Kerberos, LDAP, DNS | TCP, SSL |
| `file_server` | CIFS/SMB, TCP | net throughput |
| `db_server` | Database, TCP (connections, latency) | net throughput |
| `gateway`, `nat_gateway` | net throughput, TCP | all protocols equally |

`overall_status` logic:

- max severity across **primary** categories;
- a secondary Warning does NOT elevate above Normal unless primaries also show
  issues;
- a secondary Degraded elevates to Warning if it is operationally relevant.

Only primary categories contribute to HSI_device. Secondary categories report
their own per-category HSI separately, so a DC's HTTP management console does
not drag down its AD health score.

---

## Account Lockout Findings

`kerberos_server:account_lockout` gets first-class treatment. Activity gate:
>= 5 lockouts in the window, OR >= 3x a valid baseline rate. Below this, noise.

| Pattern | Probable cause | Priority | Action |
| --- | --- | --- | --- |
| Small constant rate, no spike | Misconfigured service accounts with stale credentials | Medium | Identify source accounts; rotate credentials |
| Sudden spike, broad account distribution | **Password spray** | **Critical: hand to security** | Capture source IPs from `~kerberos_request` / `~kerberos_response` records via `search_records`; pivot to `extrahop-triage` |
| Sudden spike, concentrated on few accounts | Credential testing OR MFA outage forcing password fallback | High | Verify MFA health; check accounts for compromise |
| Coincident with `KDC_ERR_PREAUTH_FAILED` spike | Failures producing lockouts | High | Treat as a single finding (PREAUTH_FAILED is upstream) |

Do not label a spray from count alone. Use account distribution, source
distribution, timing, and the strongest benign alternative.

---

## Sensor Deployment Caveats

Cloud and virtual sensor deployments have failure modes that look like network
problems but aren't.

| Signal pattern | Likely cause |
| --- | --- |
| `unidirectional_flows` > 25% sustained, broadly distributed | VPC mirroring loss (AWS/Azure) or SPAN oversubscription |
| `tcp:setup_time` p50 elevated uniformly across all devices on one sensor | Hypervisor CPU steal on the sensor host; recommend out-of-band host checks |
| Low device diversity, low protocol diversity | Overlay encapsulation (NSX/VXLAN/GENEVE) not being decapsulated |
| Volume of all metrics drops uniformly to near zero | Sensor disconnected or ingestion problem, not a silent outage on every application; cross-reference the freshness gate |

When detected, return `Insufficient Evidence` for the affected categories and
recommend investigating sensor deployment. Don't issue Normal on data that may
not be representative.

---

## Enterprise Environment Notes

- **Load balancers:** high `aborted_out` may be intentional (the LB resetting
  connections to unhealthy backends). Check correlation with backend health
  first.
- **NAT gateways:** high connection counts and asymmetric traffic are normal;
  RTT may be misleading. Focus on throughput and connection success.
- **Health probes and scanners:** background noise (small constant rates of
  aborts, 4xx, short-lived connections). Don't flag if baseline-consistent.
- **PMTU blackholes:** localized destinations with elevated `rto_out` on large
  transfers but normal `connected` counts and healthy small traffic suggest a
  path-MTU problem (misconfigured VPN or tunnel MTU). Keep it a hypothesis
  until packet or path evidence supports it.
- **Transient routing events:** brief unidirectional-flow spikes during BGP
  convergence appear as TCP problems. Treat as transient if they recover within
  the window.
- **Microburst-induced retransmissions:** a short retransmission spike that
  recovers in < 5 min is usually a microburst on a shared link. Temporal
  pattern analysis catches this; call out the pattern explicitly.

---

## Operation Capability Map

What to do when a wrapped operation is missing from `./excli-interface
-listtools` or fails on this deployment.

| Operation | If unavailable | Workaround |
| --- | --- | --- |
| `search_devicegroups` | Cannot enumerate built-in groups for screening | Fall back to device-by-name; ask the user for sensor or group names |
| `search_devices` | No fleet discovery by role | Restrict to user-named devices; no protocol fleet or peer comparison |
| `get_device` | No role or discovery id for weighting and record pivots | Treat all categories as primary; note the ambiguity |
| `execute_metric_query` | **Skill cannot function** | Report the error; no verdict |
| `search_metric_catalog` | Can't verify uncommon metric names | Use known metrics from this reference; flag uncertainty |
| `search_records` | No transaction drill-down or census | Limit to metric level; recommend the operator query records in the RevealX console |
| `assign_devicetag_to_devices` / `unassign_devicetag_from_devices` | Tagging unavailable | Run report-only; note tags would not persist |
| `get_appliance_metadata` | No FQDN/UUID for deep links | Emit plain backticked identifiers; never fabricate URLs |

Always unavailable here (REST-only upstream): `GET /networks`, `GET
/appliances`, `GET /devices/{id}/activity`, `GET /devices/{id}/software`, the
full dataset distribution, and EQL `summarize`. The substitutes are named where
each is used.

When an operation is unavailable, mention it once in Key insight and proceed
with what's available. Don't refuse to run.
