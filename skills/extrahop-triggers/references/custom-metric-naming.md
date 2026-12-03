# Naming custom metrics and linking detail metrics

A trigger that writes custom metrics leaves them with machine-derived names, a generic `Key` label on detail metrics, and no drilldown from a scalar to its keyed breakdown. This file covers fixing all three. The tool is a **bundle** — a JSON export/import format — because it is the only way to set the drilldown relationship.

**In this app you build the bundle; the user applies it.** `./excli-interface` has no bundle or catalog-write tool, so write the bundle JSON into the workspace as a deliverable and tell the user to upload and apply it from the console (the Bundles page in the console's system settings). Applying it changes metric names everyone sees, so say exactly which metrics it renames and relinks. Never say the names were changed until the user confirms it.

---

## What can be set where

A trigger writes, for example:

```js
Network.metricAddCount("orders_total", 1);                      // scalar   -> custom
Network.metricAddDetailCount("orders_by_region", region, 1);    // topn_set -> custom_detail
```

Both register in the metric catalog on their own. What you usually want to change, and where each can be set:

| Want | Bundle field | Catalog UI | Bundle |
|---|---|---|---|
| A readable metric name | `long_display` | yes | yes |
| The drilldown key's column header | `topn_key_1_label` | yes | yes |
| **Drilldown from the scalar to the detail metric** | **`base_metric`** | **no** | **yes** |

The metric catalog carries no relationship field at all — its entries hold fields such as `data_type`, `description`, `dimension`, `display_name`, `metric_category`, `name`, `object_type`, `origin`, `topn_key_1_label` and `units`, the last few only when set. So the relationship can be neither read nor written except through a bundle.

**Field names and UI labels differ, and the relationship is drawn from opposite ends.**

| Bundle field | Where the UI shows it |
|---|---|
| `long_display` | the metric's **Display → Name** |
| `units` | **Display → Units** |
| `description` | **Display → Description** |
| `topn_key_1_label` | the **Drill Down by** label in Metric Explorer |
| `base_metric` | the parent's **Detail Relationships → Detail Metrics** |

In the bundle the relationship lives on the **child**: the detail metric's `base_metric` points at its scalar parent. The UI lists it on the **parent**, as one of its detail metrics. Same edge.

After a bundle sets `base_metric` on the child, the parent's Detail Metrics list holds the child and Metric Explorer offers **Drill Down by** with the child's key label, resolving to the per-key values the trigger wrote. The parent did not need to be charted anywhere.

---

## The minimal bundle

A full dashboard export has up to twelve top-level sections. **Metric naming needs exactly two: `.meta` and `Metric`.** A bundle with only those uploaded, applied and took effect.

```json
".meta": { "comment": "", "created": 1793627842, "name": "Order metric names",
           "version": "<appliance firmware>", "version_min": "" }
```

`created` is epoch **seconds**. `name` is what the bundle list shows; the file name is irrelevant.

**Cross-references are by natural key, never by numeric id**: metrics by `field_name` + `category` + `type`, dashboards by `name`, widgets and regions by `uuid`. And they come in **two encodings in one file** — real JSON arrays of `[key, value]` pairs, as `Metric` uses throughout:

```json
"base_metric": [["field_name", "orders_total"], ["category", [["name", "custom"], ["object_type", "capture"]]], ["type", "count"]]
```

and, in other sections, stringified Python reprs: `"region": "[['uuid', '3aecb05a…']]"`. Anything parsing a full export must handle both.

**Exports are `json.dumps(obj, indent=4, sort_keys=True)`.** Re-serialising an export with exactly those options reproduces it byte for byte, so round-trip that way when editing one and the diff holds only your change.

---

## The `Metric` record

A detail metric wired to its parent:

```json
{
  "author": "Example Author",
  "base_metric": [["field_name", "orders_total"],
                  ["category", [["name", "custom"], ["object_type", "capture"]]],
                  ["type", "count"]],
  "category": [["name", "custom_detail"], ["object_type", "capture"]],
  "desc_link": "",
  "description": "Orders by shipping region",
  "dimension": "topn_set",
  "discover_time": 1793627842,
  "field_name": "orders_by_region",
  "filters": null,
  "long_display": "Orders by Region",
  "record_types": "[]",
  "setup_required": false,
  "short_display": "",
  "source": "trigger",
  "source_roles": "[]",
  "stat_field_desc": null,
  "topn_key_1_label": "Region",
  "topn_key_2_label": "",
  "type": "count",
  "units": ""
}
```

The scalar parent has the same shape with `"base_metric": null`, `"dimension": "scalar"`, category name `custom`, and an empty `topn_key_1_label`.

| Field | Notes |
|---|---|
| `field_name` | The name **exactly as the trigger writes it**. A bundle cannot rename it. |
| `category` | `[["name", custom \| custom_detail], ["object_type", capture \| application \| device \| …]]` |
| `dimension` | `scalar` for `metricAdd*`, `topn_set` for `metricAddDetail*` |
| `type` | the catalog's `data_type` — `count`, `dataset`, `snap`, … |
| `base_metric` | child → parent reference; `null` on a top-level metric |
| `long_display` | the name **without** the platform's prefix (next section) |
| `discover_time` | epoch seconds. Its effect on import is unknown; "now" works |
| `short_display` | empty on every record inspected; purpose unknown |

**The platform adds a prefix to `long_display`.** A detail (`topn_set`) metric on `capture` shows `Custom Detail - <name>`; everything else — scalars, and detail metrics on application, device and flow-interface objects alike — shows `Custom - <name>`. So strip either prefix when mapping catalog to bundle, and expect it back when reading the result.

**Defaults depend on which catalog you read.** Each appliance derives its own: a console title-cases the field name (`Custom Detail - Orders By Region`), a sensor shows it raw (`Custom Detail - orders_by_region`). Either way the key label defaults to `Key` and `base_metric` is absent.

### From the catalog to a record

Build records from the console's metric catalog (`./excli-interface search_metric_catalog`; run it with `-help` first and check which of these fields it returns), so any label someone already curated survives. Where a field is not returned, ask the user for the current value from the console's Metric Catalog rather than guessing:

| Bundle field | From the catalog |
|---|---|
| `field_name` | `name` |
| `long_display` | `display_name`, minus a leading `Custom Detail - ` or `Custom - ` |
| `description`, `dimension`, `units`, `topn_key_1_label` | the same-named field |
| `type` | `data_type` |
| `category` | `[["name", metric_category], ["object_type", object_type]]` |
| `source` | `origin` |

`base_metric`, `discover_time` and `author` have no catalog source; you supply them.

---

## Applying it (the user does this in the console)

Upload and apply are separate. Uploading stores the bundle and changes nothing; applying is the step that changes anything. Tell the user:

- **Apply from a console.** The change lands on the console's catalog — it changes the console's names and labels and leaves the sensors' catalogs as they were. Dashboards are built on the console, so that is where it matters.
- **Choose the overwrite policy** so existing labels are replaced.
- **Deleting the stored bundle afterwards does not undo what it applied.**

**Blast radius: apply matches by natural key.** A `Trigger` or `Dashboard` section applied with `overwrite` should be expected to replace the live object of that name. Build a naming bundle from scratch with only `.meta` and `Metric`, never by deleting sections from an existing export, where a stray `Trigger` section is easy to leave behind. Before handing a bundle over, check its top-level keys are exactly `.meta` and `Metric`.

**No API deletes a catalog entry** — settle names before the trigger is first saved (`../SKILL.md`, *Common checks*). Removing the write from the trigger does stop it re-registering.

**A name a trigger writes on several objects — `Network` and `Device`, say — has one catalog entry per `object_type`, and each needs its own record**, linked to the parent on the same `object_type`.

**Nothing you can query exposes `base_metric`**, so you cannot verify the drilldown link after the user applies the bundle. List the relationships the bundle sets and ask the user to confirm them in the parent's Detail Metrics list or Metric Explorer's **Drill Down by**. Names and key labels you can re-read from the catalog.

---

## Around the edges

- **Registration timing.** A metric name that is a **string literal** in the trigger registers in the catalog when the trigger is **saved**, before any data. A name built from an expression — concatenation, ternary, template literal — registers only on its first commit. Names inside commented-out code do not register.
- **An export is not a catalog snapshot.** A dashboard export carries `Metric` definitions only for metrics some widget charts; one trigger's 108 metrics exported as 60. On a fresh appliance the rest stay unselectable until data populates them, so top a delivery bundle up from the catalog.
- **`Network.metricAdd*` is capture-scoped** — `object_type: capture`. On a console, query it by network id, not `[0]`: there `[0]` returns an empty result for a custom metric.
- **A custom metric comes back keyed by its own name.** A scalar as `{"key": {"key_type": "string", "str": "orders_total"}, "vtype": "count", "value": 5}`, not the bare number a built-in stat returns; a detail metric as one `tset` keyed the same way, holding the per-key counts.
- **A name one appliance lists may be unknown to another.** A sensor that never registered a custom name rejects it (`Provided spec name or category is incorrect`), though the console's catalog lists it.
- **Detail keys may be `String` or `IPAddress`.** An `IPAddress` key is stored as `key_type: ipaddr` with `addr` and a resolved `host`, so a widget can show hostnames while the key stays the address.
