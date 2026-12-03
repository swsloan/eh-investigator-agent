# Caching Tiers (Redis, Memcached)

How a cache tier is assessed and how it fails: Redis error classification, why
latency cannot show a failing cache, hit rate from the wire, and where the
parser loses responses. The thresholds and the two-pass method this applies are
in `domain-knowledge.md`.

---

## Confirm the decode

A cache sits in the request path of most modern web applications and fails in
ways no other tier does, none of which the signals operators usually watch will
show. Confirm the sensor is decoding it before promising an assessment: a
non-zero `redis_server:req` (or `redis_client:req`) at device scope over the
window, or `redis` among the device's `app:bytes_in` / `app:bytes_out` keys, is
the cheap check. On a device the categories are `redis_server` /
`redis_client`, with keyed breakdowns on `redis_server_detail` /
`redis_client_detail`; bare `redis` is application and capture scope only, per
the scope rule in `../../extrahop-excli/references/core/querying.md`.

## A cache can fail without slowing down

`OOM command not allowed when used memory > 'maxmemory'` is returned in
microseconds. Processing time, connection counts, TCP health and `PING` all
stay nominal while every write is rejected: a rejecting cache shows the same
sub-millisecond processing times as a healthy one. Any health model built on
liveness (Sentinel, a Kubernetes readiness probe, a load-balancer check)
reports the instance healthy and will not fail over. So assess a cache from
`redis_server:rsp_error` and its error breakdown, never by inferring health
from latency.

## Error classification: `redis_server_detail:rsp_error` (topn_set, key1: string)

Read it alongside the aggregate `redis_server:rsp_error`,
`redis_server_detail:rsp_error_method` (errors by method) and
`redis_server:method` (requests by method: the per-verb census with no record
cost; it counts requests, so it holds even where responses lose their method,
below). The key is the error text as the parser saw it, so read the keys that
come back rather than assuming a code prefix. Omit `key1` to get every key.

**Benign:** `MOVED` / `ASK` (cluster slot redirection: a client holding a stale
slot map, routine in Redis Cluster; a sustained *rise* is slot churn rather
than failure), `NOSCRIPT` (the expected first half of an `EVALSHA` to
`SCRIPT LOAD` fallback), `BUSYGROUP` (idempotent consumer-group creation).

**Actionable:** `OOM` (writes rejected; see above, and treat it as a
configuration finding before a capacity one), `READONLY` (writes arriving at a
replica: failover or routing fault), `MASTERDOWN`, `WRONGTYPE` / `CROSSSLOT` /
`EXECABORT` (application faults), `NOAUTH` / `WRONGPASS` / `NOPERM` (auth and
ACL: hand to triage). `LOADING` is actionable with context: the dataset is
still loading after a restart, which is transient and impacting at the same
time.

**Redis error rate = actionable / `rsp`**

## Failure modes and measurement

**An OOM error on a key that carries a TTL is a configuration finding, not a
capacity one.** Under `allkeys-lru` or `allkeys-lfu` an evictable key is never
refused, so a rejected `SETEX` indicates `noeviction`, or a `volatile-*` policy
with no eligible candidate: the cache is configured to fail closed. That moves
the remediation from "add memory" to "change the policy," so establish that the
request carried a TTL (the method itself often says so: `setex`, `expire`) from
the `~redis_request` record or the packet before writing it up.

**Hit rate is measurable from the wire, with no agent, and the platform exposes
no equivalent counter.** A Redis `GET` miss replies with a null, and its size
gives it away: a RESP2 miss (`$-1\r\n`) lands in `~redis_response` as
`rspSize: 5`, and a hit as the value's length plus framing.

Upstream groups this with EQL (`summarize count() by rspSize, error`), which
`./excli-interface` does not offer. Here: `search_records` on `~redis_response`
with a `method = get` filter (scoped to the server's discovery id) over a
narrow window, explicit `limit`, and check `has_more`. Then count by `rspSize`
and `error` client-side with `jq` in `scratch/`, and state the sample size
behind the rate. Group by `error` too: an error reply is also small, and `GET`s
refused with `NOAUTH` come back as their own small-size group. Bucket by time
client-side for a curve.

**A RESP3 client defeats this.** After a client sends `HELLO 3`, every response
on that connection comes back with no `method` while its requests keep theirs.
A `method = get` filter then finds none of that client's responses, and its
misses are 3 bytes (`_\r\n`), not 5. On the metric side `redis_server:method`
counts requests exactly, but `redis_server:rsp` counts extra responses, one per
element of the `HELLO 3` reply. Errors on RESP3 are still counted in
`rsp_error` and keyed by text in `redis_server_detail:rsp_error`, but
`rsp_error_method` leaves them out entirely. The client library chooses the
protocol, so this is per connection, not per server. When an application
connection carries a null-`method` group, look for `method = hello` in its
`~redis_request` records. Pipelining is not the cause: deep pipelines still
pair every response.

**The metric side cannot substitute.** `redis_server:rsp_size` pools every
verb, and `execute_metric_query` refuses the stat without `mean` or
`percentiles` (the full distribution is REST-only). Even the distribution could
not tell a miss from an acknowledgement: the 5-byte bin holds `+OK` and RESP2
misses together, and 7 bytes is `+PONG`. Records are the only route to a
per-verb size split. Size the null-`method` group before quoting a rate, and
verify the miss size on the deployment rather than trusting the number here.
Generalize the idea rather than the byte count: wherever a protocol's "nothing
found" reply has a distinctive small size, a response-size distribution turns a
raw operation count into a semantic rate.

**Cache recovery is not instant, and the database peak may follow it.** A cache
that empties refills at the rate of live traffic, so expect the downstream
tier's highest load *after* the cache fault clears, and the hit rate to recover
on a slope rather than a step. Scope the window past the end of the fault, or
the worst numbers sit outside it.

**Watch which keyspaces share one memory budget.** Session state, application
cache, and audit or queue structures co-resident in one instance mean whichever
grows takes the others down. High-cardinality keys make per-key counts
unwieldy; bucket by key prefix (`reqKey` up to the first delimiter)
client-side instead.
