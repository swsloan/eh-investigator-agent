# Pulling records for a chart

Records are transaction logs — one row per observed transaction, with rich per-request detail, retained for days rather than months. They are the source for **filtered slices** metrics can't express and the occasional **client-bucketed time series**. Read this before your first record query.

Contents:
- [The request](#the-request)
- [Get the type and field names from the appliance](#get-the-type-and-field-names-from-the-appliance)
- [Rankings](#rankings)
- [Time series from records](#time-series-from-records)
- [Comparing two periods — the limit trap](#comparing-two-periods--the-limit-trap)
- [Response shape](#response-shape)

---

## The request

`./excli-interface search_records -json '{…}'` takes a JSON `filter` (field / operator / operand, with `and` / `or` / `not` compounds), `types`, `from` / `until`, `limit`, `offset` and `sort`. **Record EQL is not available in this app** — the EQL form of a record search is REST-only, and there is no REST passthrough. Request and paging rules: `../../../extrahop-excli/references/core/querying.md` *Records* and the `extrahop-excli` skill.

## Get the type and field names from the appliance

Search the **`record_type` id, not the display name.** The ids use the protocol's older name while the display names use the current one — the TLS family is `~ssl_open`, `~ssl_close`, `~ssl_alert`, `~ssl_heartbeat`, but their display names read "TLS Open" and so on. Related: fields can be unique to one member of a family — only `~ssl_open` carries `host` (the SNI), so a "top server names" figure has exactly one type it can come from.

`./excli-interface search_records -help` prints the known record types, the filter operators and worked filter examples without touching the appliance — the fastest first stop. For the exact fields of one type, pull one row (`"limit":1`) and inspect its keys (`./unwrap f.json | jq -r '.records[0]._source | keys_unsorted'`).

Note the relative-window cap: record queries accept `-30m`, `-1h`, `-7d` and so on, but **not more than 7 days**. Anything longer has to come from metrics.

Type names (split by direction, no `~dns`) and the silent empty result for a nonexistent type: `../../../extrahop-excli/references/core/querying.md` *Records*.

**Field names are flat camelCase.** `clientAddr`, `serverAddr`, `senderAddr`, `receiverAddr`, `qname`, `reqBytes`, `statusCode`, `uri`. `client.ipaddr` and a bare `ipaddr` are not fields. To match an address on any side, filter the special field `.ipaddr`; to match a device, filter `client` / `server` (or `sender` / `receiver` for `~flow`) on its **discovery ID**, not its OID.

## Rankings

Without record EQL there is no server-side `summarize count() by <field>` for records. Rank from a keyed `_detail` metric instead (`charts.md` *Metrics or records*). If the only source is records, a count over the rows you pulled is a **floor**: say how many rows were read, whether `len(records)` hit the `limit`, and do not present the result as a complete ranking.

## Time series from records

When a series genuinely needs record-level detail — latency to one external prefix, errors for one URI — pull the rows and bucket them yourself:

```python
import collections, datetime as dt
buckets = collections.defaultdict(list)
for r in resp["records"]:
    src = r["_source"]
    t = dt.datetime.fromtimestamp(src["timestamp"] / 1000, dt.timezone.utc)
    key = t.replace(minute=0, second=0, microsecond=0)   # hourly
    buckets[key].append(src["roundTripTime"])
```

Two cautions. Keep the window narrow — records are expensive and short-lived, and a week-long sweep is what metrics are for. And check whether the row limit truncated the pull before you bucket: if `len(records)` equals your limit, the later buckets are missing rows and every derived number is wrong.

⚠️ **Do not mix a record-derived count with a metric-derived count in one series.** They answer different questions for the same object and window: a metric counts the sensor's own parse of every transaction it saw, while a record count covers only what was written to and retrievable from the recordstore — subject to per-protocol record capture, recordstore reachability, and the row cap. A record count is therefore a floor, not a total. Pick one source per figure and say which in the caption.

**The right edge of a live window is always under-populated.** A flow record is written when the flow *ends*, so the most recent minutes hold only the flows that have already closed. Plotted naively, a healthy series appears to collapse at the right-hand edge — which is exactly where the reader's eye goes, and exactly the wrong conclusion. Either end the window a few minutes short of now, or mark the trailing buckets as incomplete. The same applies to any protocol record: they are written at transaction completion.

If you find yourself reaching for this over a long span, that is a signal the figure should come from metrics instead.

## Comparing two periods — the limit trap

A relative window plus a row limit returns the same most-recent rows for every window (`../../../extrahop-excli/references/core/querying.md` *Time*). Compare periods with explicit, non-overlapping `from`/`until` bounds in epoch ms, one query per window; flag any window where `len(records) >= limit` as capped, and do not plot its percentiles beside uncapped ones without saying so.

## Response shape

Envelope, `_type`, `_source` and `total`: `../../../extrahop-excli/references/core/querying.md` *Records*. One thing to plan for:

- **Typed fields arrive as `{"type": ..., "value": ...}` objects**, and `value` is sometimes a list. Unwrap during extraction so the chart never sees the wrapper; a ranking chart that prints `{'type': 'ipaddr4', 'value': '10.0.0.1'}` as its axis label is the tell that this step was skipped.
