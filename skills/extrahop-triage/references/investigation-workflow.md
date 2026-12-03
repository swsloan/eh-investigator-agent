# L2 Security Investigation Workflow

Use this workflow for a single detection, host, IP, IOC, suspected compromise,
or any L1 escalation that needs transaction evidence. L2 tests hypotheses,
reconstructs attack chains, and decides whether action is warranted. Conclude
with a concise technical narrative and, when detections should be acted on, a
Detection Set using **Close**, **Leave Open**, or **Create Investigation**.

Read this file whether or not the request also asks for a report: it carries the
evidentiary bar a benign verdict must clear, the outcome fields a verdict rests
on, and the retention probe. The `evidence-ladder` skill governs how far up
metrics -> records -> packets to climb and bounds the scope to the detection's
own claim and window; this file governs what each rung must establish. Where
they seem to differ on scope, the ladder's scope rule wins and the extra work
becomes a recorded pivot.

## Plan Shape

Represent the investigation in the structured `./investigation-plan`. Use
outcome tasks for hypothesis framing, participant/timeline scope, the cheapest
deciding corroboration, and final disposition. Do not turn the plan into a list
of tool calls. Record a pivot before widening to a materially new participant,
attack stage, or hypothesis.

## Investigation Query Cost

L2 owns the expensive tools — `search_records` and especially `download_pcap`.

- **Confirm with the narrowest query that tests the hypothesis**, not broad
  participant dumps: attribute and time constraints, `sort`, and a small `limit`.
- **Cheapest corroboration first.** For volumetric questions a metric query is
  cheaper than records; records are cheaper than packets.
- **L2 does not assign device tags.** Tagging a host (for example as
  compromised) is a state change outside this read-and-recommend remit;
  recommend it for the operator, or propose it only if the user asks
  (`reporting.md`, *State Changes And Tagging*).

## Step 0: Consume The L1 Escalation Packet

When L1 escalated the item, load `escalation.md` and reuse what it already
resolved — from conversation context by default, or from
`scratch/escalation-queue.json` if L1 wrote one:

- detection IDs and grouping;
- preliminary verdict and confidence;
- participant OIDs, discovery IDs, IPs, roles, and criticality;
- ATT&CK technique(s) and detection type meaning;
- evidence snapshot and timeline highlights;
- open questions and the proposed investigation grouping.

Do not re-fetch participant metadata unless it is stale, incomplete, or needed
for a different pivot; pick up at Step 3 when the packet covers Steps 1-2. Work
the queue in priority order. Use the proposed grouping to set case boundaries:
detections from one attack chain go in one investigation; unrelated true
positives stay separate. If the queue is large, investigate the top items by
risk and summarize the rest as still open rather than chasing every edge.

## Step 1: Establish Starting Point And Hypothesis

Start from the user's target:

- **Detection ID**: `get_detection` for detail and risk score. It omits
  `participants` and `properties`, so pull the per-observation rows with
  `search_detectionlogs` and
  `{"eql": "detectionId = <id>", "active_from": <the detection's start_time>}`;
  add `| select <fields>` for type-specific ones. **Set `active_from`** — without
  it the search covers only the last six hours, so an older detection returns no
  rows, which reads as "no observations"
  (`../../extrahop-excli/references/interfaces/known-defects.md`).
- To reach the transactions behind one observation, pass that row's `entryId` to
  `search_records` as `detection_log_entry_id`, with no `filter`, `from`,
  `types` or `until` alongside it. It is not yet reliable — it can error or
  return nothing — so a failure is *no answer*, not *no records*: fall back to a
  records filter on the row's offender and victim over its `startTime`–`endTime`.
- `get_detectiontypemetadata` for the type's meaning and MITRE ATT&CK techniques.
  Cache it once per type, and pull it even when the verdict already looks clear:
  the technique context belongs in the record for the next analyst.
- **Device or hostname**: resolve to a device OID and discovery ID with
  `search_devices` / `get_device`, then search recent security detections and
  match participants client-side.
- **IP-only target**: search devices by IP when possible; otherwise use the IP
  as a record pivot with `.ipaddr` and as a participant-matching value.
- **IOC such as domain, URI, or hash**: search records over a narrow recent
  window, then pivot back to involved devices and detections.

`search_detections` has no participant filter: pull by
`categories`/`types`/`status` and time, then match the device or IP client-side
against each detection's participants (`object_id`, `discovery_id`, or IP).

State a **working hypothesis** and its **strongest benign alternative**, framed
and persisted per `evidence-ladder` §2 (`evidence/hypothesis.json` before any
records or packets). Examples:

- possible lateral movement versus authorized admin tooling;
- possible exfiltration versus scheduled backup or replication;
- possible C2 beaconing versus monitoring or update traffic;
- possible credential attack versus normal lockout or service-account behavior.

## Step 2: Resolve Participants And Pivot IDs

Detection participants may be devices, IPs, users, or external entities.
Participants of `object_type` `device` carry an `object_id` (the device OID).
Call `get_device` for each important device participant:

- device OID for metrics and device lookup;
- `discovery_id` (or `extrahop_id`) for record fields;
- current IPs and display name;
- role, OS, and criticality (`critical`) — critical participants raise impact
  and priority;
- tags or group membership if relevant.

Use the shared pivot rules from `extrahop-excli`: metrics on devices use OIDs;
records use discovery IDs across `client`, `server`, `sender`, and `receiver`,
or `.ipaddr` for IP-only pivots; packets pivot from specific records.

**A participant that is a gateway, reverse proxy, load balancer, VPN
concentrator or NAT device owns several addresses, and the detection usually
names only one.** Find the others before going further — other device objects
for the same IP or MAC on any sensor
(`../../extrahop-excli/references/architecture/device-discovery.md`), the
addresses `get_device` and `search_devices` report for it, and the `origin`
field on its `~http` records, which names the clients behind it — and include
each address in the Step 4 peer summaries. Activity on the client-facing side is
attributed to addresses the detection never mentions.

## Step 3: Correlate Detections And Timeline

Look for detections involving the same participants or adjacent attack stages
(recon -> exploitation -> lateral movement -> exfiltration). Pull by time,
category, type, status, or resolution, then match participants client-side on
IP. Check `search_investigations` (explicit `limit`) for cases that already
cover them.

**Bound the expansion.** Start with the detection's own window and participants.
Widen only when evidence shows a confirmed pivot to a new host or stage, and then
record it with `./investigation-plan pivot` — activity outside the detection's
window or on hosts it does not name is its own finding, not evidence for this
verdict (`evidence-ladder` §3). Prioritize critical assets, active recent
behavior, and repeated indicators; stop when correlation becomes speculative.

Build an ordered timeline in UTC. Each step must point to a detection, metric,
record, packet, or user-provided artifact. Do not invent missing attack stages.

**Probe record lookback rather than assuming it** before you treat an empty
records result as clean. Recordstore depth differs by more than an order of
magnitude between deployments, and a window that stops short of the evidence
returns an empty set with nothing marking it as a scoping mistake
(`../../extrahop-excli/references/interfaces/known-defects.md`). One call finds
the edge: search an established record type over a deliberately over-wide
absolute window (epoch milliseconds; the tool help caps relative strings at
7 days) with `limit: 1` sorted ascending on `timestamp`, and read the timestamp that
comes back. ⚠️ The completeness flags (`lookback_exceeded`,
`lookback_truncated`, `terminated_early`) do **not** report a retention overrun
and cannot certify any result
(`../../extrahop-excli/references/core/querying.md`). Without a sort, widen in
steps and watch for the count to stop growing; the plateau is the edge.

## Step 4: Corroborate With Metrics, Then Narrow Records

**Metrics first for volume or shape** — cheaper and safer than broad record
searches:

- exfiltration: outbound bytes, peer volume, unusual destinations;
- scanning: peer fan-out, connection counts, port/protocol spread;
- beaconing: periodic connection counts or repeated peer contact;
- brute force: authentication request/error rates and affected accounts;
- lateral movement: new internal peers or service usage by a device.

Use `search_metric_catalog` for valid category/stat/object combinations before
`execute_metric_query`. Use totals or total-by-object first to prove data exists,
then timeseries only when shape matters. Save raw output under
`evidence/metrics/`.

**Decompose egress before attributing it.** For any exfiltration question, pull
`net_detail` `bytes_out` keyed by peer for the interval and sort the peers into
three buckets, reporting all three:

- **Known-good** — CDN, OS and browser update, telemetry, backup, monitoring and
  scanner endpoints. Name them; do not silently drop them.
- **Internal** — separate, because lateral transfer is a different finding.
- **Unclassified external** — the residual the exfiltration claim rests on.

A host's total outbound is almost never its exfiltration volume. **Never quote a
transfer volume from bytes alone** — see
`../../extrahop-excli/references/architecture/metrics.md` for the packet
cross-check that separates a transfer from a retransmission.

**Records answer what exactly happened.** Patterns, special fields and field
discovery are in `../../extrahop-excli/references/core/querying.md` (*Records*)
and `../../extrahop-excli/references/architecture/records.md`.

- Combine participant and suspicious attribute with a compound `and`; use one or
  two record types; sort by time; keep limits small; paginate only when the
  first page proves the query tests the hypothesis.
- **Narrow by adding attributes, never by subtracting peers.** A `!=` on the
  busiest server, URI or client removes the population an attacker blends into.
  Summarize the whole population and read the small groups.
- **Group by a field that can show the anomaly.** `serverAddr, serverPort`
  answers "which servers", never "which files" or "which account". Where a type
  carries a principal or object field (`user`, `share`, `resource`, `uri`,
  `origin`), include it in at least one summary before setting that protocol
  aside.
- Capture the fields that identify the behavior: usernames, hostnames, URIs,
  filenames, status codes, user agents, TLS versions, DNS names, JA
  fingerprints, bytes, ports, and times.
- Keep the window inside the lookback probed in Step 3. For multi-page searches
  that begin with relative time, reuse the absolute `from`/`until` echoed by the
  first response so later pages do not drift.

Participant filter:

```json
{
  "operator": "or",
  "rules": [
    { "field": "client", "operator": "=", "operand": "<discovery_id>" },
    { "field": "server", "operator": "=", "operand": "<discovery_id>" },
    { "field": "sender", "operator": "=", "operand": "<discovery_id>" },
    { "field": "receiver", "operator": "=", "operand": "<discovery_id>" }
  ]
}
```

Numeric operands are strings; follow the current tool help and examples.

**Read the outcome field of every interaction you characterise.** Whether it
happened is rarely the question; whether it succeeded almost always is. Each
record type carries outcome in its own field, some carry none, and a field from
a different type returns nothing without erroring — **read `outcome-fields.md`
before asserting that any interaction succeeded, failed, or was routine.**

Do not dump all records for a host over days. If a broad search is tempting,
return to metrics or tighten the hypothesis.

## Step 5: Reconstruct, Confirm, And Refute

**Packets last, only for proof** — when payload, protocol detail, or exact bytes
are required, record fields cannot confirm content, and the window is recent
enough for packet retention. Scope `download_pcap` to a **single conversation**
(the two endpoints and port) and take the window from the **transaction
record's** time (`_source.timestamp`, or its own first/last) with a small
cushion. Do **not** take it from a `~flow` record's `_source.first`/`_source.last`
— that is the span of the whole connection and can be hours or days wide. Follow
the bounded expand-and-refine rule in `extrahop-excli` and see
`../../extrahop-excli/references/querying/packets.md`. **An empty packet result
is not an answer**: work through
`../../extrahop-excli/references/architecture/packets-and-packetstore.md` before
concluding anything. Save outputs under `evidence/packets/` and use `tshark`
when available.

**Reconstruct the chain** — entry point, actions on objective, lateral movement,
affected assets, blast radius — tying each step to detection IDs, device OIDs,
or record fields. For a malicious chain, **account for every stage between the
earliest activity and the impact** as *evidenced*, *checked and clean* (with the
query), or *not checked*; a stage left out silently reads as one that did not
happen. *Not checked* is an honest entry — it is not an instruction to climb.

**Every authenticated success raises a credential question:** where did that
principal's credential come from? Within the detection's scope, look at what the
source host authenticated as and what it read before its first malicious action
(`search_networkusers`, and the principal and object fields above), and record
the answer or *not checked*. A lookback beyond the detection's window is a
pivot, not part of this verdict. An exposure not yet tied to the login is a
lead, not the answer.

**Confirm and refute.** Seek both supporting and contradicting evidence, and
actively test the most plausible benign explanation before concluding malicious:
authorized scanner, backup, replication, vulnerability management, monitoring,
EDR, patching, admin tooling, service account or scheduled task, maintenance
window, or misconfiguration causing real but non-malicious traffic.

**Benign downgrade is a first-class outcome — and it carries the same
evidentiary burden as malicious.** A wrong malicious costs an analyst an
afternoon; a wrong benign leaves an intrusion running. When the verdict calls a
protocol interaction "benign", "authorized", "expected" or "management traffic",
establish all three:

1. **Outcome.** Read the protocol's own success/failure field and state the
   split, not just that the interaction happened (`outcome-fields.md`).
2. **Principal, from this protocol's own records.** Every record type resolves
   its own principal from its own authentication exchange, so never carry a
   `user` from an adjacent record type into a claim about this one
   (`../../extrahop-excli/references/core/querying.md`, *Principal*).
3. **Operation sequence.** What was actually invoked, in order. "A management
   platform pushed an agent" and "someone opened an interactive remote shell as
   Domain Admin" are the same two hosts and the same port.

These three are the deciding question for the records rung, not a reason to
climb past it. **Ruling out on identity is not ruling out**: a management-looking
hostname, a service-account name, or a recognizable binary says who plausibly
*could* have done it, never whether it worked or what was run. Where the three
cannot be established, the verdict is **Undetermined** with the specific missing
evidence named — a first-class verdict with its own disposition
(`triage-workflow.md`), not a failure to decide. The bar runs both ways:
conclude malicious only where evidence supports it over the benign alternative.

**Read the authentication transport, per operation.** `~rpc_request` /
`~rpc_response` records carry `encryptionProtocol` (`Kerberos`, `NTLMv2`, `LM`)
and `authType` (`GSS_KERBEROS`, `NTLMSSP`, `SPNEGO`, `SEC_CHAN`, ...). The
finding is the **split across operations within one session**: a session that
holds a usable Kerberos ticket dropping to NTLM for the sensitive operation is
consistent with tooling authenticating from a hash rather than a password or
ticket. Keep it honest:

- **Moderate confidence, named alternatives** — consistent with a hash-based
  tool, not proof; NTLM fallback also happens on SPN resolution failure, a
  hardened Kerberos policy, or an IP-literal target.
- **State the null denominator.** Many `~rpc_*` rows carry no `operation` and no
  `encryptionProtocol`; group by both and quote the null bucket.
- **It is `~rpc_*`-specific in practice.** Other types declare the field and
  leave it unpopulated; confirm it is populated before drawing anything.

A hash-based path implies the credential was dumped upstream, and a password
reset alone does not close it — say so as a recommendation.

## Step 6: Conclude

Write a concise technical narrative (what happened, scope, why it matters), then,
if the detections should be acted on, present a Detection Set
(`detection-set-output.md`) and close the ladder with `evidence/verdict.json`
per `evidence-ladder` §6 (verdict mapping in `reporting.md`).

- **Create Investigation** for a confirmed malicious true positive. First check
  for duplicates: match the detections against `search_investigations` (explicit
  `limit`) and `get_investigation`. If a case already covers the activity,
  propose `update_investigation` to extend it — `event_ids` replaces the whole
  list, so send the existing IDs plus the new ones — or tell the user. Otherwise
  propose `create_investigation` with `event_ids`, a clear `name`, `notes`
  capturing the narrative and blast radius, and the case `assessment`
  (`malicious_true_positive`, `benign_true_positive`, `false_positive`, or
  `undecided` for a working case whose verdict is not yet certain — never a
  euphemism for benign). Propose each detection's `ai_disposition` to match.
- **Close** if the activity is benign or a false positive: propose
  `update_detection` with `status: "closed"`, `ai_disposition` set to the
  verdict, and `resolution: "no_action_taken"`, or `action_taken` when a response
  was performed (name it in the label).
- **Leave Open** for Undetermined, with the disposition-only proposal and the
  missing evidence named.

Benign downgrade is a complete result: if L1 escalated a detection as suspicious
and L2 shows it was scheduled backup traffic (with the three-part bar met),
conclude benign and recommend close rather than forcing an investigation.

`ai_disposition` is the AI verdict and `assessment` the case-level verdict: set
both, do not conflate them, and never overwrite one a human set. Every write is a
`./propose-action` proposal under **State Changes** in `../SKILL.md`.

For durable output, use the SOC investigation report type unless the work is a
proactive hunt, in which case use threat hunting (`reporting.md`).
