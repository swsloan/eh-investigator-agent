# Charts

Getting ExtraHop data into chart shape, and the figure onto the report page.

**Which style rules apply.** The palette and form rules here are for figures inside an investigation-reporting template, or a standalone figure the user asks to match ExtraHop's look. This file still governs how to pull and read the data for any chart.

**Load first:** `../brand.md`, `../../../extrahop-excli/references/core/querying.md`. **Before writing chart code:** `design.md` — the form heuristic, verified palettes, mark specs, axis and label rules. **Before embedding:** `embedding.md`.

Read `../../../extrahop-excli/references/keyed-metrics.md` before your first `_detail` / `topn` metrics query and `records.md` before your first record query. Both document response shapes that are genuinely surprising the first time.

All ExtraHop access goes through `./excli-interface TOOL -json '{...}'` (see the `extrahop-excli` skill). There is no REST passthrough in this app: anything below that a direct-API client could do and `./excli-interface` cannot is called out as unavailable rather than approximated.

---

## First: does this need a figure at all?

A chart costs the reader attention and the report a page. It earns that when the evidence has **shape** — something a sentence flattens:

- a value moving over time, especially a spike or a step change
- a distribution, where the spread is the point and the median hides it
- a ranking, where the gap between first and fifth is the finding
- two measures that move together
- a comparison across periods or peers

It does not earn it when the number is a single value ("CPU was 17%"), when the figure would restate a sentence already in the prose, or when three data points and a table say it better. Write the sentence, or use a Key Numbers tile.

**Chart it when the user asks, or when the shape carries the argument.** If you are unsure, say what the figure would show and let the user decide — an unnecessary figure is worse than none, because it implies the shape mattered.

---

## The pipeline

1. Name the claim.
2. Choose the layer — metrics or records.
3. Extract to JSON, in a step separate from any chart code.
4. Compute the geometry and emit SVG.
5. Integrate, verify.

Steps 3 and 4 stay separate because charts are wrong on the first try. When the data lives in a file, fixing the chart is a re-render; when extraction and drawing are tangled, it is a re-query against a live appliance. The raw pull is evidence in its own right — it belongs under `evidence/` (see `workspace-organization`), and the generator script under `scratch/`.

### 1 — Name the claim first

Write the caption sentence before writing any code. If you cannot state what the figure proves in one line, you are decorating.

That sentence determines the form, the axis, the annotation, and which layer you pull from. It also becomes the `figcaption`, so the work is not wasted.

### 2 — Metrics or records

| The figure shows | Layer | Why |
|---|---|---|
| A measure over time | **Metrics** | Pre-bucketed by cycle; weeks-to-months of retention |
| Spread of a timing (p50/p95/p99) | **Metrics** | Dataset-type metrics carry the whole distribution |
| Top N by count — talkers, peers, methods, status codes | **Metrics** (keyed `_detail`) | Ranked per device over any window the metrics retain |
| Exactly which transactions | **Records** | One row per transaction, with full detail |
| Long baseline vs. now | **Metrics** | Record retention is short; metrics reach back |

**Record EQL (`| summarize count() by <field>`) is not available here** — it is a REST-only feature and this app has no REST passthrough. A top-N by count takes one of two substitutes, and the caption says which:

- **Detection data:** `search_detectionlogs` takes an EQL query and accepts `| summarize count() by <field>` (grammar: `./excli-interface get_eql_syntax -json '{}'`; fields: `get_eql_schema` — see the `extrahop-excli` skill), so offenders, victims and detection types rank server-side.
- **Traffic:** a keyed `_detail` metric (`../../../extrahop-excli/references/keyed-metrics.md`) ranks talkers, peers, methods or status codes per device. It counts what the metric counts — requests, responses, bytes — not transactions, and it ranks only within the device you query.

Neither gives a field the metrics do not key on, such as a URI or a query name outside a `_detail` key. For those, say the ranking cannot be produced server-side from this app. Counting one capped page of `search_records` client-side is a floor, not a ranking — if you show it at all, the caption names the row cap and says so (`records.md`).

### 3 — Extract to JSON

One step, one job: query the appliance, write a file. Two things bite here: `execute_metric_query` returns a *total* unless you pass `"bucketing": "timeseries"`, so a chart built from the default has a single data point; and a large pull belongs straight in a file via shell redirect, never in your context.

```bash
./excli-interface execute_metric_query -json '{"object_type":"device","object_ids":[4294967302],"metric_category":"tcp","metric_specs":[{"name":"rtt"}],"bucketing":"timeseries","cycle":"1hr","from":-1209600000,"until":0}' > evidence/metrics/tcp-rtt-hourly.json
```

**Write the raw response to disk before transforming it.** Re-running a query against a live appliance to recover data you already had is wasted time and wasted load.

Transform it (with `jq`, `./unwrap`, or a short `python3`/`node` script under `scratch/`) into a shape the chart can consume without arithmetic:

```json
{
  "collected": "2026-08-02T17:19:00Z",
  "source": "metrics tcp/rtt, device 4294967302, cycle 1hr",
  "window": {"from": "...", "until": "...", "cycle": "1hr"},
  "unit": "ms",
  "n": 330,
  "ts": ["2026-08-02T00:00:00Z", "..."],
  "series": {"Pixel-7 p50": [13.1, 12.9], "Pixel-7 p99": [105.5, 925.7]}
}
```

**Normalize at extraction, never in the chart.** Convert units, resolve device OIDs and discovery IDs to display names, record the cycle. A chart doing arithmetic to undo a source's encoding will silently disagree with the prose around it.

### 4 — Choose the form, compute the geometry

`design.md` carries the form heuristic, palettes and mark specs. The mappings that come up again and again:

| Data you pulled | Form | Notes |
|---|---|---|
| Metrics with a cycle | Line, one panel per measure | **Never a dual axis** — stack panels on a shared, aligned time axis |
| Dataset metric percentiles | Range plot (dots at p50/p90/p99) or histogram | Dots, not bars, on a log axis |
| Keyed `_detail` / `summarize count() by` | Horizontal bars, sorted, direct-labeled | Rank order is the message; keep it |
| Baseline vs. now, mixed magnitudes | Ratio bars against a 1× reference line | Label each bar with the actual before → after values |
| One number | Key Numbers tile | Not a chart |

**Compute the geometry; do not hand-place it.** Declare the data and the scale functions, then derive every coordinate. Moving a mark becomes a number change instead of a redraw.

### 5 — Integrate and verify

- **Static inline SVG only.** The app's viewer enforces a Content-Security-Policy that blocks inline and third-party scripts, and the PDF export does not run scripts either — a JavaScript charting library or a CDN `<script>` renders as nothing. Emit finished SVG markup.
- **Colors come from the template's tokens, or from the brand — never from taste.** Inside a report template use its `:root` tokens; standalone, use the verified palettes in `../brand.md` and `design.md`.
- **Wire the caption into the evidence chain.** Number the figure, state what it shows, and cite the evidence ID the data came from. A figure nobody can trace back to a query is decoration.
- **Verify before shipping** — the structural checks in `embedding.md`. You cannot rasterize or look at the page from the workspace shell, so **say in your answer that the figure was not visually verified**, naming what that misses: clipping, overlap, collided labels, a mark running past its axis. A figure presented as checked when nothing looked at it is the failure worth avoiding; an unverified figure that says so is fine.

---

## Traps that cost real time

Query-level traps — relative windows with row limits, dataset frequency distributions, nonexistent record types, what an aggregate is summing — are in `../../../extrahop-excli/references/core/querying.md`. Read them; every one of them produces a *plausible* chart that is wrong.

Two of them bite drawing hardest — *Sample count is part of the finding* and *Gaps are data*: carry `n` into the JSON and onto the figure, and break the line at missing buckets.
