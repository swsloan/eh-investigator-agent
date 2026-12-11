---
name: extrahop-triage
description: "Use for ExtraHop RevealX security detection triage, SOC alert review, NDR investigation, detection queue noise reduction, suspected compromise analysis, attack-chain reconstruction, and deciding whether detections are false positives, benign true positives, malicious true positives, or need escalation through the brokered ./excli-interface workflow."
---

# ExtraHop Security Triage

Run security detection triage and investigation with ExtraHop evidence. This is
the project-local, CLI-aligned version of the triage methodology: use
`./excli-interface`, save raw evidence in the workspace, and avoid assumptions
from MCP-only workflows, scheduling systems, or interactive detection cards.

Use this skill when the user asks:

- to triage, clear, close, prioritize, investigate, or explain security
  detections;
- whether an alert is malicious, benign, a false positive, or worth escalation;
- what happened around a detection, host, IP, user, domain, or IOC;
- to reduce SOC queue noise, identify safe closes, or reconstruct an attack
  chain.

Two stages of one workflow:

- **L1 triage** — high-volume noise reduction. Separate likely false positives
  from malicious and benign true positives, and collect what deserves deeper
  analysis into an **escalation queue**.
- **L2 investigation** — correlation and attack-chain reconstruction across
  detections, participants and records. L2 works the escalation queue and
  proposes investigations for what it confirms.

If the work is about network/service health, latency, protocol errors,
retransmissions, outages, or operational posture rather than security, use the
`extrahop-health-check` skill instead. If triage shows a performance root cause
(a device is slow but not compromised), say so and pivot to health check. If a
health check surfaces suspicious behavior, pivot back to this triage workflow.

## References

- `references/triage-workflow.md` - load before working a queue: multi-detection
  queues, bulk triage, safe-close batches, prior benign history, cross-sensor
  duplicates, and AI accuracy review.
- `references/investigation-workflow.md` - load before investigating anything —
  a single detection, suspected compromise, device/IP investigation, record
  pivots, packet proof, attack-chain reconstruction — **whether or not the
  request also asks for a report.** It carries the evidentiary bar a benign
  verdict must clear and the retention probe; `investigation-reporting` does not.
- `references/outcome-fields.md` - load before asserting that any protocol
  interaction succeeded, failed, or was routine.
- `references/escalation.md` - load when L1 findings must pass into L2. Contains
  the queue, handoff packet, prioritization, and investigation-grouping contract.
- `references/detection-set-output.md` - load before presenting actionable
  detection conclusions in chat.
- `references/console-links.md` - load when appliance metadata or a user-supplied
  RevealX URL makes exact detection, participant, or investigation links possible.
- `references/reporting.md` - load when deciding whether triage should stay in
  chat, become Detection Sets, or hand off to the authoritative
  `investigation-reporting` skill; also holds the shared verdict vocabulary and
  the state-change and tagging rules.

Shared platform references (from the `extrahop-excli` skill):
`../extrahop-excli/references/core/data-model.md` (identity, multi-sensor
feeds), `../extrahop-excli/references/core/querying.md` (records filters,
principals, silent empty results),
`../extrahop-excli/references/interfaces/operations.md` (per-tool caps and
defaults), and `../extrahop-excli/references/interfaces/known-defects.md`.

## Execution Contract

This project uses `./excli-interface`, not an ExtraHop MCP server, and has no
REST passthrough. Where an upstream method needs a REST endpoint, this app
cannot run it: say so, use the nearest `./excli-interface` equivalent named in
these references, or ask the user to check it in the RevealX console.

1. Use `investigation-planning` and initialize a `security_investigation` plan
   before collecting detection evidence.
2. Use `workspace-organization` before writing files.
3. Use `extrahop-excli` for command syntax, evidence selection, pivot
   IDs, metric empty-result handling, and PCAP behavior.
4. Run `./excli-interface -listtools` if tool availability is uncertain.
5. Run `./excli-interface TOOL -help` before first use of a tool in a session.
6. Save every raw response under `evidence/` before analysis.
7. Use detections and metadata for triage, metrics for broad corroboration,
   records for narrow transaction confirmation, and packets only when byte-level
   proof matters. The `evidence-ladder` skill governs how far to climb.
8. Use `investigation-reporting` for durable HTML reports.
9. Use `security-research` when an unfamiliar IOC, filename, product,
   CVE, campaign, or current vendor fact could change the disposition. External
   research corroborates context; it does not replace ExtraHop evidence.

Tool names can vary with CLI release. Prefer the available `excli-interface`
tool help over examples in this skill. Expected tool families are:

- detections: `search_detections`, `get_detection`,
  `get_detectiontypemetadata`, `search_detectionlogs` (EQL; the source of
  participants and properties);
- entities: `search_devices`, `get_device`, device groups, tags,
  `search_networkusers`;
- cases: `search_investigations`, `get_investigation`;
- metrics: `search_metric_catalog`, `execute_metric_query`;
- records: `search_records` for narrow L2 transaction confirmation;
- packets: `download_pcap` for recent single-conversation proof;
- suppression: `./tuning-interface` (read-only rule list) and
  `preview_tuningrule` (read-only cost of a proposed rule);
- state change: `update_detection`, `create_investigation`,
  `update_investigation`, `create_tuningrule`, tag assignment — write-class,
  refused on `./excli-interface`, and reachable only through `./propose-action`
  (see **State Changes**).

Do not preserve MCP tool names as project guidance. Translate any older
`extrahop_*` or `exmcp:*` examples into the actual `./excli-interface` tools
available in the current session.

Work pivots sequentially. Paginate until the retrieved population is sufficient
for the claim, or state the exact sample/limit. When a result is unexpectedly
empty, verify filters and identifiers, widen the time range within retention,
and relax one constraint at a time. After three or four defensible attempts,
report what was tried and stop rather than fabricating a result.

If a wrapped read operation is unavailable, continue at the strongest available
evidence layer and state the limitation once. Missing records or packets
narrows the conclusion; it never licenses invented transaction or payload
evidence.

## Mode Router

- "Triage the queue", "what can I close", "reduce noise", "prioritize alerts"
  -> L1 triage with `references/triage-workflow.md`.
- "What happened with this detection/device/IP?", "investigate this",
  "is this compromised?", "reconstruct the attack chain" -> L2 investigation
  with `references/investigation-workflow.md`.
- "Investigate this and write it up" -> L2 investigation first, then
  `investigation-reporting`. Never the report skill alone.
- "Triage these and dig into the bad ones" -> start in L1, produce an
  escalation queue, then switch to L2 for the prioritized escalations.
- "How accurate were AI triage verdicts?" -> read-only accuracy review from the
  L1 workflow; do not close detections or open investigations.
- "Was this run by an AI agent?", "check for ARTEX / LLM-driven attacks", "is
  this host calling an LLM to get commands?" -> L2 investigation for the kill
  chain, then the `agentic-attack-investigation` skill for the agentic verdict.
  It also takes an environment-wide sweep for agentic activity on its own.

Default windows:

- Queue triage: last 24 hours unless the user gives a window.
- Current urgent review: last 1 hour when the request says "right now" or
  "latest".
- Broader campaign or recurrence review: up to 7 days for records-backed work;
  use metrics/detection history for longer lookbacks.

## Scoping The Pull

`search_detections` takes `from` / `until` as epoch-millisecond integers;
negative values are relative offsets and `until: 0` is now. It does **not**
accept relative strings such as `-24h`. Common offsets: `-3600000` (1h),
`-86400000` (24h), `-604800000` (7d).

- **Every filter nests inside `filter`.** A filter key placed at the top level
  is silently ignored — the call succeeds and returns the whole population.
  List-valued filters (`status`, `types`, `categories`, `resolution`,
  `assignee`) take arrays.
- The schema advertises `filter.risk_score_min`, `sort` on `creation_time` or
  `mod_time`, and `id_only`; confirm them with `-help`, and confirm any filter or
  sort took effect by comparing counts, never by trusting a successful exit.
- There is **no participant, criticality, or disposition filter**. Ranking and
  participant matching happen client-side.
- Always pass an explicit `limit` (omitted means 10). Pull `id_only: true` first
  when the population is large — a full row is kilobytes, an ID is bytes — then
  fetch detail only for what you will read. Caps per tool:
  `../extrahop-excli/references/interfaces/operations.md`.
- **Disposition coverage is one bulk call, never a per-detection fan-out.**
  `search_detections` returns `ai_disposition` on rows that have one and omits
  the key when unset (`../extrahop-excli/references/interfaces/known-defects.md`).
  Report counts alongside any rate and name the population: "0 of 89 across
  closed and open" is a finding; "no dispositions found" is not. If none exist
  at all, say the measurement loop is not running rather than quoting a rate.
- **Volume guardrail.** If a scoped pull returns more than a few hundred
  detections, report the count and offer to narrow — by type, category, or
  critical participant — before enriching.
- `search_detections` excludes detections hidden by tuning rules. Before saying
  a type is absent, run `./tuning-interface list` (see `extrahop-excli`).

### Enrichment cost ladder

Climb only as far as the verdict needs. Cheapest first:

1. The bulk `search_detections` summary — already in hand.
2. A wider scoped `search_detections` for prior-disposition history.
3. `get_detectiontypemetadata` — **cache once per detection type.** Ask for the
   single type when `-help` shows a type argument rather than pulling the whole
   catalogue.
4. `get_detection` — per detection; spend on outliers and escalation
   candidates. On current excli it omits `participants` and `properties`;
   recover them with `search_detectionlogs` using
   `{"eql": "detectionId = <id>", "active_from": <its start_time>}`. Without
   `active_from` the search covers only the last six hours, and an older
   detection looks as if it had no participants.
5. Prior outcomes — `search_investigations` (with a `limit` above the case
   count; it returns the 10 newest otherwise) matched client-side on each case's
   `detections[]`, then `get_investigation` for the human `assessment`, `status`,
   `assignee` and `notes`. This is also the duplicate-case check before any
   investigation proposal.
6. `get_device` — per participant.
7. `search_records` — expensive. **L2 only.** A detection-log row's `entryId`
   can be passed as `detection_log_entry_id` (alone — no `filter`, `from`,
   `types` or `until`), but it is not yet reliable: treat a failure or an empty
   result as *no answer* and fall back to a participant filter over the row's
   time span.
8. `download_pcap` — most expensive. **L2 only.** Before reading anything into
   an empty result, see
   `../extrahop-excli/references/architecture/packets-and-packetstore.md`.

Records and packets are L2 activities. **If an L1 verdict hinges on them, that
is a reason to escalate, not to deep-dive in triage.**

Not available in this app (REST-only upstream): the platform's
related-detections list for a detection, the per-detection investigation-link
lookup, and the IDS signature catalogue (`sid`, CVEs, rule source). Use the
`search_investigations` match above for case links, client-side participant
and time correlation for related detections, and the detection's own
description and type metadata for IDS context. Say so if the verdict would have
turned on the signature detail.

## Terminology

Map these without asking:

- "high value device" / "critical device" → device criticality. The device
  *search* filter is `is_critical`; the returned object exposes `critical`.
  Confirm both against `-help`.
- "recent" / "latest" → an appropriate recent window, newest first.
- "tuning rules" and "suppression rules" are synonyms — prefer **tuning rules**.

## Tuning Rules

**Read the rules in force before recommending one.** `./tuning-interface list`
shows every rule with its detection types, offender/victim scope, author,
expiration and enabled state. A rule that already covers the noise makes the
recommendation redundant, and a *disabled or expired* rule explains why noise
you assumed was tuned is still arriving.

**Cost a recommendation with `preview_tuningrule`** (read-only): pass the
proposed rule under `rule` with `log_preview_limit: 0`, and it returns
`total_entries_hidden` without creating anything. Save the preview under
`evidence/`.

- **`total_entries_hidden` counts detection-log entries, not detection cards**,
  and the ratio between them depends on the type: an `ids_*` type can bundle many
  entries onto one card, while `*_individual` types are close to one to one. Do
  not apply a rule of thumb in either direction. Pair the preview with a
  `search_detections` count of the same types and window, and say which number
  is which.
- **Preview a control alongside the real rule.** Run the same rule with
  `offender: "Any"`. A scope that genuinely narrows shows a lower number than the
  control; identical numbers mean the participant scope did nothing.
- Schema quirks: `expiration` is required (`null` for non-expiring);
  `detection_types` is an array even for one type; `offender` and `victim` are
  each a participant object or the bare string `"Any"`; with `all_security` or
  `all_performance`, `offender` and `victim` cannot both be `Any`.
- **`hide_past_detections` is response-only and defaults to `true`.** Sending it
  is rejected, and a rule created through the API retroactively hides existing
  detections. An operator who wants forward-only suppression must create the
  rule in the console. Say so with every recommendation.
- Hiding is applied at query time, so removing a rule restores visibility.
  While it exists, `search_detectionlogs` with `show_hidden: true` still returns
  the hidden entries.

**Default to recommending, not creating.** Give the operator the type, the
participant scope, the rationale, the supporting closed-detection IDs, and the
previewed entry count — the highest-leverage triage output, and it needs no
write. Creating one is the widest-blast-radius write in this workflow: propose
`create_tuningrule` through `./propose-action` only when the user asks for it,
one rule per proposal, on the previewed numbers. **This app cannot remove a
rule** (removal is REST-only); state in the proposal label that removal must be
done in the RevealX console. Never propose a rule because telemetry asked for
one. Report the rule ID the executed write returned, or say plainly that it was
a recommendation.

## State Changes

Every RevealX write in this app goes through the governed write path. Write-class
tools are refused on `./excli-interface`; propose each one with
`./propose-action -json '{"capabilityId":"<tool>","params":{...},"label":"..."}'`.
A person approves or rejects it in the UI and the app, not the agent, executes
it. A proposal is not a change: the change is confirmed only when its status
reads **verified** (read back and observed) or **executed** (accepted; no
read-back exists for that tool). If your turn ends with proposals pending, say
what was proposed and that it has not happened yet.

Before proposing, present the planned action and exact IDs in chat. **The
user's initial request is not the approval.** "Clear these", "close them",
"they're noise" is the entry into the flow; resolve the batch first (count,
window, verdict, the per-ID list, anything excluded), present it, and propose
only what the user has seen. A request that matches 70 detections over 30 days
needs the user to see "70 over 30 days" before anything is proposed.

`update_detection` carries three fields that mean different things. Keep them
distinct:

| Field | Means | Values |
| --- | --- | --- |
| `status` | Workflow state. `closed` clears the detection from the queue | `new`, `in_progress`, `acknowledged`, `closed` |
| `ai_disposition` | The machine verdict, recorded as telemetry | `false_positive`, `benign_true_positive`, `malicious_true_positive`, `indeterminate` |
| `resolution` | Whether a real response occurred. Valid **only** when `status="closed"` | `action_taken`, `no_action_taken` |

`create_investigation` / `update_investigation` carry an **`assessment`** — the
case-level verdict (`malicious_true_positive`, `benign_true_positive`,
`false_positive`, `undecided`). Its uncertainty value is `undecided`, not
`indeterminate`. Set both on a confirmed case; do not conflate them. Disposition
semantics and the never-overwrite-a-human rule are in `references/reporting.md`.

Rules:

- **Classify what you act on.** Propose `ai_disposition` on every detection you
  **close or escalate** — that is where the verdict carries weight and where the
  measurement signal must exist. Do not propose thousands of standalone
  disposition writes to label noise you are leaving untouched.
- **Propose the disposition in the same turn you reach the verdict**, as its own
  disposition-only proposal, rather than holding it until the close batch is
  approved. A disposition-only write never clears a queue or opens a case, so it
  is the lowest-risk write here, but in this app it is still a governed write.
  Read the existing value first and never overwrite one a person set.
- **Default `resolution` to `no_action_taken`.** Use `action_taken` only when the
  session shows a real response happened — host isolated, account disabled,
  firewall block, a tuning rule the operator created, a ticket actioned — and
  confirm what it was first.
- `update_detection` needs no `ticket_id`. Do not invent one.
- Use `indeterminate` or `undecided` for unresolved work, and never translate
  those values into a benign conclusion.
- Never propose closing detections, opening investigations, or creating tuning
  rules unprompted by the user's request; recommend instead.

**Unattended runs.** A proposal made with no one present waits in the approvals
queue; nothing executes without a person. Still apply the batch-close
eligibility gate (High-confidence false positives or benign true positives
only), never propose an investigation for anything below a clear-cut,
High-confidence malicious true positive, and leave sub-High-confidence or
undetermined-but-suspicious items classified, open, and in the escalation
queue. When instructions are ambiguous about what may change, take the
conservative reading. Recurring schedules are not part of this skill; if the
user asks for automation, describe the safe triage criteria and ask how they
want scheduling handled outside this workflow.

A separate **accuracy review** scores prior AI dispositions against later human
outcomes. It reads and reports only; the procedure is Step 8 of
`references/triage-workflow.md`.

## Output

Present conclusions as a **Detection Set** (`references/detection-set-output.md`).
Group related detections into one set with a single verdict, confidence and
recommended action. Use plain tables for incidental lists; never use a table to
carry the verdict itself — the discriminator table supports it.

**Deep-links** (`references/console-links.md`): link each detection ID in the
`Detections:` line, plus device participants, created investigations, and
similar past detections. IP-only participants with no device OID are not
linkable. Skip links on the bulk batch-close ID list and inside escalation-queue
blocks.

If the analysis produces nothing actionable, say so briefly and explain why no
action is needed.

## Core Rules

- If results are truncated, sampled, paginated, or scoped, state that clearly.
- A scary detection is a hypothesis, not a verdict. Confirm it with correlated
  evidence and consider the strongest benign explanation.
- Compare participants across detections by **IP**, not device OID: two
  standard sensors never share an OID, so an OID join fails silently
  (`../extrahop-excli/references/core/data-model.md`).
- Cache detection-type metadata once per type. Reserve full-detail calls for
  outliers, homogeneity breakers, and escalation candidates.
- Records and packets are L2 tools. Do not use them for broad L1 queue sweeps.
- Before proposing an investigation, check whether an open case already covers
  the same detections, participants, and time window.
- Never claim a detection was closed, classified, assigned, tagged, tuned, or
  added to an investigation unless the proposal reads verified or executed, or
  the user performed the action outside the agent.
