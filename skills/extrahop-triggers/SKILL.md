---
name: extrahop-triggers
description: Build, modify, debug, and review ExtraHop Trigger API JavaScript. Use to write ExtraHop triggers, choose trigger events, inspect protocol class properties and methods, create custom metrics or records, name custom metrics and link detail metrics for drilldown, use Flow/session/datastore APIs, export data through Remote open data streams, or configure advanced trigger options
---

# ExtraHop Triggers

Author, modify, debug and review ExtraHop Trigger API JavaScript against the generated Trigger API reference. **Prefer exact event, class, method and property names from the reference over memory** — the reference is generated from the product documentation and this is the one area where a plausible-looking guess reliably fails.

## What this app can and cannot do with triggers

Triggers *execute* on the sensors — the console does not process packets — but authoring, deploying and debugging is a **console** workflow, and `./excli-interface` exposes no trigger tool. In this app:

- **You write and review trigger code; the user deploys it.** Hand back the script, its events, and any advanced options (step 7 below), and say the user saves and assigns it in the console's trigger editor. Do not claim a trigger was deployed, enabled or changed.
- **Deployment from a console syncs to all connected sensors.** A trigger assigned to a device group whose members live on several sensors runs on all of those sensors. There is no per-sensor deployment or activation step, and none should be proposed — assignment is to device groups. A sensor's own trigger list does not show triggers a console deployed to it, so it cannot confirm or rule out a deployment: check the trigger's effects on that sensor instead.
- **Reviewing or changing a deployed trigger starts from its source, and you cannot fetch it.** Ask the user to paste the script from the trigger editor, along with its `events`, `disabled`, `debug` and `apply_all` settings: `apply_all: true` runs the trigger on every device, and `debug: true` left on in production costs on every event. To find which trigger raises a custom detection type or commits a custom record type, the user can search trigger scripts for that name in the console. If you have to work without the source, say the review is based on the trigger's observed effects, not its code.
- **Trigger debug output is UI-only — plan around it.** `debug()` and `log()` write to the trigger's debug log (`references/trigger-api/global-functions.md`), and nothing you can call returns it. So you cannot confirm a trigger's behavior by reading its debug output. Two real options:
  1. **Ask the user to read the debug log in the UI** and report back.
  2. **Emit through Open Data Stream** — `Remote.HTTP`, `Remote.Syslog`, `Remote.Kafka`, `Remote.MongoDB`, `Remote.Raw` (see `references/trigger-api/classes/remote/`) — to a destination the user can reach.

What you *can* verify directly is the trigger's *effects*: a custom metric (`search_metric_catalog`, then `execute_metric_query`) or a custom record type (`search_records`) appearing where the trigger should have put it, queried through `./excli-interface` the ordinary way (`extrahop-excli` skill). A custom metric comes back keyed by its own name — a scalar as `{"key": {"key_type": "string", "str": "<name>"}, "vtype": "count", "value": 5}`, not a bare number — and `Network.metricAdd*` metrics are capture-scoped (`object_type: capture`).

## Reference routing

Start at `references/trigger-api/index.md` unless the request already names an event, class or method.

| Use | When |
|---|---|
| `references/trigger-api/event-index.json` | The request names an event — `HTTP_RESPONSE`, `SSL_OPEN`, `TCP_PAYLOAD`, `REMOTE_RESPONSE`. It lists **no** event for the metric classes `Network`, `Application` and `Device`, though they work on events such as `TIMER_30SEC` and `DETECTION_UPDATE` — a class missing from an event's list is not evidence it is unavailable there |
| `references/trigger-api/class-manifest.json` | The request names a class or protocol and you need its file path, events, methods, property count, or `commitRecord()` support |
| `references/trigger-api/protocol-index.md` | Protocol and network trigger work |
| `references/trigger-api/record-commit-matrix.md` | **Before** writing recordstore logic or calling `commitRecord()` |
| `references/trigger-api/advanced-trigger-options.md` | **Before** payload parsing, metric cycle triggers, external data triggers, or any event needing configuration beyond selecting the event |
| `references/trigger-api/examples.md` | Implementation patterns, after loading the relevant class files |
| `references/trigger-api/deprecated-api.md` | Updating old trigger code or replacing removed APIs |
| `references/custom-metric-naming.md` | Custom metrics people will chart or drill into, or existing ones showing raw names, a generic `Key` drilldown label, or no drilldown from a total to its breakdown |

Class shards live under `references/trigger-api/classes/`:

- `general/` — `Flow`, `Device`, `Application`, `Session`, `Buffer`, metric source classes
- `protocol/` — `HTTP`, `SSL`, `DNS`, `TCP`, `CIFS`, `NetFlow`, `MCP` and ~55 others
- `remote/` — `Remote.HTTP`, `Remote.Kafka`, `Remote.MongoDB`, `Remote.Raw`, `Remote.Syslog`, and `Remote`
- `datastore/` — `MetricCycle`, `MetricRecord`, `AlertRecord`, `Dataset`, `Sampleset`, `Topnset`

## Authoring workflow

1. **Identify the event or protocol class first.** If unclear, inspect `references/trigger-api/event-index.json`, `references/trigger-api/protocol-index.md` and the likely class files before writing any code.
2. **Load the smallest relevant files.** Do not pull the whole generated reference unless the task is genuinely broad — it is over a megabyte.
3. **Confirm event-scoped properties.** Many are valid only on request, response, open, close, tick, payload, or record events.
4. **Confirm side effects and timing** before committing records, mutating Flow or session state, starting packet capture, or exporting through a Remote class.
5. **Prefer built-in trigger globals and Trigger API classes.** Do not assume browser, Node.js, npm, filesystem or asynchronous JavaScript APIs exist in a trigger unless the reference explicitly says so.
6. **Keep trigger code efficient.** Triggers run in the packet-processing path: avoid repeated large lookups, cache constant maps with `cache()`, guard debug output, and minimize payload parsing.

   **No `try`/`catch` in a trigger that ships:** a thrown exception is expensive in the trigger engine even when caught. Guard instead: where there is reason to think a value may be null, test it before using it (for example `if (HTTP.query) { … }`). Checks cost too, so don't test every property. Read a property only on the events where it is valid (step 3). `try`/`catch` is fine in development and debug builds.
7. **Return the intended events and any required advanced options** alongside the code.

## Common checks

- **Custom metrics** — verify the metric source supports the metric method. See `references/trigger-api/concepts/custom-metric-data-types.md` and the class file. **Settle metric names before the trigger is first saved:** a literal name registers in the metric catalog at save, and no API removes a catalog entry — only someone in the UI can.
- **Custom metric names, drilldown labels and scalar-to-detail links** — read `references/custom-metric-naming.md`. They are set with a metric bundle, and the drilldown relationship can be set no other way.
- **Payload parsing** — read the protocol class *and* `references/trigger-api/advanced-trigger-options.md`; payload buffers usually require explicit collection settings. **Client and server port ranges are ANDed:** set both and the trigger runs only on flows that match both, and nothing reports that it is matching nothing. Traffic that needs either range needs two triggers, with the same script and different port settings.
- **Multipart parts** — `HTTP.payloadParts[i].headers` can only be read by position: loop over `headers[j].name` / `.value`. A lookup by name such as `headers['Content-Disposition']` returns `undefined` without an error, so a check by header name never matches. The documented per-part `payloadSHA256` and `payloadMediaType` are not present either.
- **Session table `expire` is only as precise as the sweep** — entries are evicted on the ~30 s `SESSION_EXPIRE` sweep, so a short `expire` can last about that much longer than set: a 5 s entry can still be readable 25 s later. For a short rate window, store the window's start time in the value and compare it with `getTimestamp()`, and use `expire` only for clean-up.
- **UDP_PAYLOAD roles** — `Flow.client` / `Flow.server` are not the protocol's client and server, and they can swap between the request and the response of one flow: the event has no protocol parser to tell the sensor which end is which (native SNMP records on the same traffic assign manager and agent correctly, and on TCP_PAYLOAD the connection's opener stays the client in both directions). The client/server fields `commitRecord()` adds follow the same swap, and port ranges follow the sensor's orientation — an SNMP agent's port 161 matched the *client* range. `Flow.sender`, `Flow.receiver` and `Flow.sender.payload` were correct in both directions. Take roles from the ports or the payload.
- **Records** — check whether the class supports `commitRecord()`, and whether records commit immediately or after the paired response event.
- **`Remote.HTTP`** — check `references/trigger-api/classes/remote/remote-http.md` and `references/trigger-api/classes/remote/remote.md` for response events, context, target naming, headers and return semantics.
- **Migrations** — read `references/trigger-api/deprecated-api.md` and replace old globals, methods, properties, events and classes with the documented current equivalents.

## Reference freshness

**Read the bundled reference's own version rather than trusting any number written here.** It is recorded in `references/trigger-api/index.json` under `source.doc_version`, and on the `Documentation version` line of `references/trigger-api/index.md`. ExtraHop firmware and documentation follow `YY.Q`, so `26.4` means Q4 2026.

Before writing or reviewing trigger code, compare that version against the firmware `./excli-interface get_appliance_metadata` reports. If the firmware is newer, or the reference carries no version, say so, and check any event, class, method or property the task needs against the current Trigger API reference at `https://docs.extrahop.com/current/extrahop-trigger-api/` when you can reach it. Where you cannot, continue against the bundled files and keep to the rule at the top of this file harder than usual: **take every name from the reference**, and where the task needs something the reference does not carry, say the reference predates it rather than supplying a plausible name.

`scripts/build_trigger_api_reference.py` is kept for provenance only; the bundled reference is refreshed by maintainers from the upstream `extrahop` skill, not regenerated during an investigation.
