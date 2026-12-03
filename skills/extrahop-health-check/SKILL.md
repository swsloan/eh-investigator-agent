---
name: extrahop-health-check
description: "Use for ExtraHop operational health checks, service-performance assessment, network-health review, protocol fleet checks, device health, cache-tier (Redis) health, silent outage checks, and root-cause-oriented IT operations triage through the brokered ./excli-interface workflow."
---

# ExtraHop Health Check

Assess network, service and application health with ExtraHop evidence, and
find root cause. This skill is the project-local, CLI-aligned version of the
upstream health track: use `./excli-interface`, keep raw evidence in the
workspace, and never assume a capability the broker does not wrap.

Use this skill when the user asks:

- "Run a health check", "is the network healthy?", "what is wrong with the network?"
- DNS, HTTP, Kerberos, LDAP, SMB/CIFS, database, cache (Redis), TLS, TCP,
  latency, timeout, retransmission, packet loss, account lockout, service
  slowness, or outage questions.
- General operational posture for an environment, device, protocol fleet, or
  critical service.

This is the NOC/SRE counterpart to security triage. If the work becomes a
detection-triage or incident-response question, use `extrahop-triage`. If a
health check surfaces a likely security issue, such as an account-lockout spike
that looks like a password spray, say so and pivot to security triage.

## References

Load by trigger, not all at once:

| File | Load when |
| --- | --- |
| `references/methodology.md` | Every health check. Scopes, gates, procedures, query strategy, baselines, temporal pattern, boundary sweep. |
| `references/domain-knowledge.md` | **Before assessing any specific tier** (cache, database, HTTP, auth, DNS, TCP). Exact thresholds, breakdown-metric names, benign-error filters, TCP math, HSI bucketing, workload inference, per-tier failure modes. A tier assessed without it is guesswork with numbers attached. |
| `references/caching.md` | The question involves a cache: Redis, Memcached, a hit rate, or a cache in front of a slow or failing tier. |
| `references/playbooks.md` | Any category is Warning or Degraded. Multi-tier root-cause recipes. |
| `references/reporting.md` | **Before writing the answer, every time.** Output modes, format rules, worked examples, durable HTML report, tagging. Runs that skipped it broke the format. |
| `references/console-links.md` | The output names a device, group, detection or investigation and appliance metadata or a pasted RevealX URL makes links possible. |

Shared platform references (in the `extrahop-excli` skill):

- `../extrahop-excli/references/core/connect.md` before the first call:
  orienting to a sensor or console, and checking that each sensor's metrics and
  records are current.
- `../extrahop-excli/references/core/data-model.md` before deciding whether an
  answer is a metric, a record or a packet.
- `../extrahop-excli/references/core/querying.md` for metric scope rules, the
  bucket-time convention, and record-search limits.
- `../extrahop-excli/references/playbooks.md` (Playbook A, a performance
  incident) when the order of steps for an end-to-end investigation is unclear.
- `../extrahop-excli/references/interfaces/known-defects.md` when a query fails
  in a way the error message does not explain.

## Execution Contract

This project uses `./excli-interface`, not an ExtraHop MCP server or the REST
API.

1. Use `investigation-planning` and initialize a `performance_investigation`
   plan before collecting health evidence.
2. Use `workspace-organization` before writing files.
3. Use `extrahop-excli` for command syntax, response shapes, `limit` traps and
   empty-result handling.
4. Run `./excli-interface -listtools` if tool availability is uncertain.
5. Run `./excli-interface TOOL -help` before first use of a tool in a session.
6. Save every raw response under `evidence/` before analysis.
7. Use metric evidence first for broad health and trends. Use records only after
   metrics identify the device, protocol, and narrow time range that matter, or
   for the bounded census uses in `references/methodology.md`.
8. Use `investigation-reporting` for durable HTML reports.

Tool names can vary with CLI release. Prefer `./excli-interface TOOL -help`
over examples in this skill. Expected tool families: `get_appliance_metadata`;
`search_devices`, `get_device`, `search_devicegroups`,
`list_devices_in_devicegroup`; `search_metric_catalog`,
`execute_metric_query`; `search_records`; `search_devicetags`,
`list_devicetags_for_device` (read); `assign_devicetag_to_devices` and
`unassign_devicetag_from_devices` (write, proposal only).

**There is no REST passthrough.** The upstream method uses several REST-only
calls — `GET /networks`, `GET /appliances`, `GET /devices/{id}/activity`,
`GET /devices/{id}/software`, `POST /metrics/total` without `calc_type`, and
EQL `summarize` on records. `./excli-interface` wraps none of them. Where
this skill reaches one of those steps it names the substitute. If there is
none, state the missing capability once, continue with the strongest available
evidence, or ask the user to read the value in the RevealX console. Never
substitute invented telemetry.

## Scope and window

| Scope | User signal | Approach |
| --- | --- | --- |
| Environment | no target, "overall", "the network" | capture-level (or device-group) screening across sensors, then device drill-down only where signals appear |
| Device | hostname, IP address, application or server named | resolve device, assess role-relevant protocols plus TCP, latency and volume, role-weighted |
| Protocol fleet | protocol named without a device | screening, then fleet discovery and sampled drill-down |

If scope is ambiguous, default to environment and offer a drill-down
afterwards.

**When the request names no window, use the last hour and say so in the
verdict line** (`· Last 1 hour`) so the reader can ask for longer. The same
server can be Normal over an hour and Degraded over a day, and a silently
chosen window decides the answer. Words that imply a cadence count as naming a
window: "daily posture" means 24 hours; "weekly hygiene", chronic or
performance-debt questions mean 7 days. Also parse a comparison window
("compare to last week") and a protocol focus on a device ("focus on TCP").

Tagging mode activates on "tag the results" or "mark the unhealthy ones"; see
**State Changes**.

## Core Methodology

Ten load-bearing principles. The numbers behind them are in
`references/domain-knowledge.md`; the procedures that apply them are in
`references/methodology.md`.

1. **Two-pass error classification.** Never verdict a protocol from raw
   `rsp_error`. Query the aggregate, then the breakdown metric, and compute
   status from the actionable rate only. Then check whether an excluded class
   *moved*: a benign class that jumped is still a finding. Disclose the
   reclassification in the answer.
2. **Evidence sufficiency.** Before any verdict, Normal included, confirm
   freshness, minimum activity, baseline validity and asymmetric routing. If
   the check fails for the category that would drive the verdict, the verdict
   is **Insufficient Evidence**: a handful of clean responses does not show a
   service is healthy any more than a handful of errors shows it is not.
3. **Silent outage / volume drop.** A sustained > 5x drop in request volume
   against baseline is Degraded even with normal error rates. A > 5x rise is a
   load event; check whether peers absorbed the shift. No server's volume is
   Normal until it has been compared with its prior window, in a quick check
   too.
4. **Multi-tier correlation.** Before finalizing Warning or Degraded, check
   whether the cause is downstream and promote the downstream device to a
   first-class drill-down. Where a cache sits in the path, check it before the
   database.
5. **Baseline, and new vs chronic.** Compare against the prior equivalent
   period. A meaningful deviation needs a > 2x change, an absolute difference
   above the activity gate, and a baseline at or above the gate. Mark
   `(new)` / `(chronic)` / `(recovered)` by re-running the assessment on the
   baseline window.
6. **Temporal pattern.** Use time-series buckets to separate sustained
   (> 50% of buckets) from transient (< 20%) and note the transition time on
   step changes.
7. **Latency.** Primary indicator is `tprocess`; workload type sets the band.
   **A claim that latency was unaffected carries the same burden as a claim that
   it was degraded:** p50/p95 for the object over the incident window and a
   matched baseline. A mean alone hides the tail. On a mixed-workload object,
   read the mixed-workload trap in `references/domain-knowledge.md` before
   quoting a device-level percentile.
8. **TCP retransmissions.** Prefer the per-packet rate `rto_out / pkts_out`;
   otherwise events per connection. High per connection but low per packet is
   a long-lived-connection workload finding, not a transport fault.
9. **HSI** is computed for verdict calibration and trend tracking, not shown in
   default mode.
10. **Interrogate the boundaries.** Once onset or recovery is localized, ask
    what the *whole capture* was doing across about ±60 s of it, not only what
    the objects your hypothesis named were doing. At recovery, ask what
    **started**, not only what resumed. Procedure and its `./excli-interface`
    limits: `references/methodology.md`, *Boundary sweep*.

**Where the request supplies no entry point, earn one with a census.** A
symptom and a window ("something was slow between 14:20 and 15:00") make
finding the entry point the work. Spend a call or two establishing what is
anomalous before committing to a theory: counts by protocol verb, by client,
**by server**, and by record type, over the incident window and a matched
baseline, then diff them. Keyed `_detail` metric categories answer most of that
without touching records.

**Before you commit to a verdict, name what it does not explain.** List the
observations in your own tool output that the conclusion does not account for
(a client that appears once, a service that went quiet, a count that moved the
wrong way) and every line of inquiry abandoned because a call failed. Chase
them, or carry them into the output as explicitly unexplained: in default mode
as a **Drill in further** item phrased as the question it raises.

## Planning the check

The `performance_investigation` plan should carry outcome-level items, not a
command log. A typical shape: orient and freshness gate; screen (capture or
device group); assess flagged categories against baseline; correlate
downstream; reconcile and report. When a category flags and a playbook in
`references/playbooks.md` starts, `add` it as one item. When multi-tier
correlation promotes a downstream device to the likely root cause, `pivot`
before drilling into it.

## Status Vocabulary

`Normal`, `Warning`, `Degraded`, `Insufficient Evidence` in visible output;
uppercase in YAML. When baseline data supports it, append exactly one of
`(new)`, `(chronic)`, `(recovered)`. Output rules for each mode, including
which category supplies the overall modifier, are in `references/reporting.md`.

## Evidence Discipline

For every figure in the answer or report, preserve:

- exact collection time;
- exact `./excli-interface ... -json ...` invocation or request body file;
- raw output path under `evidence/`;
- any derived calculation in `scratch/`;
- what was checked and found clean.

Do not report "no issue" from an empty metric response until you have followed
the empty-response checks in `extrahop-excli`: verify the metric catalog,
object type, active object IDs, time range, limit, bucket type, and
client/server category.

## Principles

1. **Accuracy over sensitivity.** Better Normal than a false flag.
2. **Trust the engineer.** State findings plainly with the one or two numbers
   that matter. Confidence levels, HSI and threshold quotes belong in detailed
   mode.
3. **Silent failures matter.** Zero errors on zero traffic is not healthy.
4. **Bimodal honesty.** When a fleet has wide spread, lead with the shape
   ("12 healthy + 3 degraded"), not the misleading average.
5. **Role-aware.** A domain controller's health is Kerberos, LDAP and DNS, not
   its HTTP management console.

## State Changes

Run health checks read-only by default. Assigning or clearing health tags is a
write: `./excli-interface` refuses write-class tools, so every tag change goes
through `./propose-action` for human approval, and stays pending until a person
approves it. Never report a proposed tag change as applied. The tagging-mode
procedure (tags must pre-exist, clear stale state, assess-only scope, summary)
is in `references/reporting.md`, *Tagging mode*.
