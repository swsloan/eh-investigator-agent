# Deployment topology: consoles, sensors and stores

Load this when a query spans sensors, when you need per-sensor attribution, when querying capture-level metrics on a console, or when a component looks absent. The orientation calls themselves are in `../core/connect.md`.

`get_appliance_metadata` reports `platform` as an appliance code (`ecm` = console). Upstream material also uses role words for the same things (`command`, `discover`, `trace`, `explore`) and self-query codes (`extrahop`, `eta`, `exa`). Match on meaning, not the string.

**What you cannot see from here.** The console's sensor map (`node_id → name, appliance_uuid`), the full appliance inventory with `licensed_features`, and which packetstore or recordstore is paired with which sensor are all REST reads (`GET /networks`, `GET /appliances`) that this app does not broker. So:

- **Attribute by `node_id`, not by name.** `search_devices` rows carry `node_id`, device OIDs decompose to it (below), and records carry the producing sensor's `appliance_uuid`. Report those identifiers, and ask the user for names when a finding needs them.
- **Store pairings are an operator fact.** Ask, or probe empirically (`../architecture/packets-and-packetstore.md`). Never report an inferred pairing as fact.

**Sensor or console changes how results arrive.** A console federates queries across many sensors and returns per-sensor results — expect a list where a sensor returns one answer, and expect a device to be visible to more than one sensor.

**A console's values are exact, not approximations.** Capture-level metrics, device metrics, device inventory and detection counts all match the sensor queried directly. So do **not** hedge a figure merely because it came from a console. What a console cannot do is *merge* two sensors' views for you, or tell you how their feeds relate — see `../core/data-model.md`. Keep those two separate: the console relays each sensor faithfully; the interpretation across sensors is the part that needs care.

**Identifiers are relative to the vantage point that issued them.** The same appliance has different ids depending on who is asked, and on a sensor `0` means "me" — this applies to `appliance_id` on a detection too. Never compare an id captured from one vantage point against one captured from another.

**Not every sensor produces the full metric set.** Special-purpose sensors — dedicated IDS sensors in particular — intentionally emit little or no L7 protocol telemetry even while carrying heavy traffic, and some contribute no device or metric telemetry at all while still producing detections and records. Upstream reads this off `licensed_features` (`metric_analysis: false`, `headless_sensor: true`), which is not reachable here — so before reading absence as a visibility fault, say that the sensor's role could not be checked, and ask. On a special-purpose sensor, absent categories are by design; scope protocol-level verdicts to the sensors that actually produce them.

A sensor with no device table of its own still raises detections — their participants are resolved to the device records of the **standard sensor it is paired with**, so its detections carry OIDs from that sensor's namespace rather than its own. That is expected, and it makes the pairing visible (`../core/data-model.md`, *The dedicated-IDS exception*). Do not read it as an inconsistency, and do not report such a sensor as a coverage gap.

## OID decomposition

A console namespaces every sensor's objects:

```
console_oid = node_id × 2^32 + sensor_local_oid
```

So `console_oid // 2^32` is the `node_id` and `console_oid % 2^32` is the id that sensor uses internally (`jq '.body[] | {id, node: (.id / 4294967296 | floor)}'`). A device OID is meaningless without knowing which vantage point minted it, and one host seen by several sensors has one OID per sensor — querying "that device" across its vantage points is the normal path on a console, not an edge case. `execute_metric_query` returns one `sensors[]` entry per sensor whichever OIDs you pass.

## Capture-level metrics on a console — the one that bites

On a *sensor*, `{"object_type": "capture", "object_ids": [0]}` queries its own capture. On a *console* `0` identifies nothing — a console has no capture of its own — and how that shows depends on the category:

- **A built-in category fails** with `invalid stat name 'extrahop.capture.<category>'` (`net`, `http`, …) — **a misleading bad-object-ID error, not a bad category.**
- **A trigger's custom metric (`custom` / `custom_detail`) fails silently**: HTTP 200 with no values, the same answer as a metric that recorded nothing. An empty custom capture metric on a console says nothing about whether the trigger is writing.

A console fronts many sensors, each with its own capture, so you must name which ones. Upstream takes the per-sensor network ids from `GET /networks` (unreachable here); each is the sensor's namespace base, `node_id × 2^32`. So with a `node_id` in hand from `search_devices`, a candidate network id is `node_id × 2^32` — query it as the capture object, **and treat it as confirmed only if it returns data** a sensor-level figure can corroborate. If it does not, say capture-level metrics on this console were not reachable and fall back to device or device-group metrics.
