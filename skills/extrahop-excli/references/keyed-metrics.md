# Reading keyed, `_detail`, topn and sampleset metric values

Load this **before flattening any `_detail`, `topn` or custom-device metric**, chart or not, and before reporting a mean or percentile from a dataset or sampleset stat. How to request the metric (category, scope, bucketing, cycle, `limit`) is in `core/querying.md`, *Metrics*; this file is about what comes back inside `values`.

## Where the values sit

`execute_metric_query` returns one entry per sensor:

```json
{"sensors": [{"sensor_id": 1, "response": {"cycle": "1hr", "from": ..., "until": ..., "stats": [
  {"time": 1785600000000, "duration": 3600000, "oid": 4294967302, "values": [ ... ]}
]}}]}
```

One `stats` entry per bucket per object (per sensor). `values` aligns **positionally** with the `metric_specs` you asked for — `values[0]` is the first spec. A bucket's `time` is its **end** (`core/querying.md`). Several specs in one call share the same buckets, so a multi-series comparison lines up by construction.

## Branch on `vtype`

What sits inside `values[i]` depends on the metric's type, and each keyed entry names its own shape in `vtype`. Branch on it:

| `vtype` | Value shape | Handling |
|---|---|---|
| `count` | a plain number | use it directly |
| `sset` | a sampleset, `{count, sum, sum2}` | the mean is `sum / count` — **never `sum`** |
| `tset` | **another list of keyed entries** | unwrap a second level before summing |

The `tset` case is the one that breaks naive code: an outer key such as an L7 protocol (`"SSL:443"`) holds a nested array of its own keyed entries, so a single pass over `values` yields objects where numbers were expected. Recurse, or flatten explicitly, rather than summing whatever comes back. The `custom_device` category (`architecture/custom-devices.md`) mixes `vtype`s within one category.

## Keys carry their identity

A `_detail` entry carries its identity in the key, already resolved:

```json
{"key": {"key_type": "ipaddr", "addr": "10.120.30.4",
         "device_oid": 4294967303, "host": "db01.corp.internal"},
 "value": {"count": 1, "sum": 0.212, "sum2": 0.044944}}
```

`key_type` tags the dimension — `ipaddr` keys carry `addr` and `host`, `string` keys carry the value as a string field. Take the label from `host` when it is present and fall back to `addr`; a table or chart full of bare IPs is one nobody can read. Address-pair keys (custom devices, conversations) may carry `host1` / `host2`.

⚠️ **The same peer address can appear twice in one bucket under different `device_oid`s.** When flattening, merge on the address rather than letting the last entry win, or the series silently drops half its observations.

```bash
# Top peers by bytes from a net_detail total_by_object pull (count vtype),
# merging duplicate addresses. For an sset value, sum .count and .sum separately.
./unwrap evidence/metrics/net-detail.json | jq -r '
  [.sensors[].response.stats[].values[0][]?
   | {peer: (.key.host // .key.addr // .key.str // (.key|tostring)), v: .value}]
  | group_by(.peer) | map({peer: .[0].peer, total: (map(.v) | add)})
  | sort_by(-.total) | .[:20][] | "\(.total)\t\(.peer)"'
```

Read one entry's `key` with `jq '... | .[0].key'` first: string keys name their field per category, so adjust the label expression before aggregating.

## Gaps, truncation and ceilings

A missing bucket may appear as `-1`, `null`, or simply be absent. Treat all three as *no observation* — never as zero — and keep the gap visible in whatever you report. "Gaps are data" (`core/querying.md`, *Traps*).

A topn set covers only the keys returned. `limit` counts cells (sensors × buckets × objects × keys) and defaults to 100, so a default pull of a busy `_detail` category is silently cut. A result of exactly your `limit` keys — or exactly 1000 — is a ceiling, not a count; say "top N", not "all". An empty topn beside a nonzero scalar sibling is a truncated or malformed query, not absence (`core/querying.md`, *Topn/detail limits*).

## Computing percentiles from a dataset metric

This is the step that most often goes quietly wrong. A dataset stat returns a frequency distribution, `[{"value": 10.7, "freq": 2}, …]`, sorted ascending by value, so printing the first few entries shows the **low tail** and looks like a perfectly believable median. Anything derived that way will be wrong and plausible at the same time.

```python
def percentile(dist, q):
    """dist: [{"value": float, "freq": int}]; q: 0.0-1.0"""
    total = sum(d["freq"] for d in dist)
    if not total:
        return None
    target, running = total * q, 0
    for d in sorted(dist, key=lambda x: x["value"]):
        running += d["freq"]
        if running >= target:
            return d["value"]
    return dist[-1]["value"]
```

Carry `n = sum(freq)` alongside every percentile you extract. A p99 over 6 samples is not a p99, and the figure should say so. For a percentile *band over time*, compute p50/p90/p99 per bucket and keep `None` for empty buckets rather than substituting `0`.

`execute_metric_query` requires `calc_type` (`mean`, or `percentiles` with a list) on dataset and sampleset stats, and some stats reject every value it accepts — `tcp_detail` / `rtt` answers both with `bad summary req for field 'rtt' … (-32602)`. Upstream works around that over REST; from here it is a limit of the CLI. Say the stat could not be summarised rather than reporting it as empty.

## Other reading traps

- **`net` at application level is not `tcp` at device level.** `net` / `rtt` with `object_type: application` fails with `invalid stat name 'extrahop.application.net'`; the working device-level equivalent is category `tcp`, spec `rtt`.
- **Real-time (30-second) data carries full per-instance detail** regardless of the appliance's statistics collection level; historical per-device detail may need a higher level. An empty historical `_detail` beside populated 30-second detail is a collection setting, not an absence of traffic.
- **Device-level metrics mix destinations.** For a destination-specific claim, use a `_detail` category keyed by peer or filter records, and label any device-total series as supporting context only.
- **Metrics reach back much further than records.** If an event predates record retention you can still show its shape in metrics — say explicitly that the transactions were not checked.
