# L1 Detection Triage Workflow

Use this workflow for detection queues, noise reduction, safe-close
recommendations, and prioritization. L1 triage is deliberately shallow: decide
what is safely benign, what is suspicious enough for L2, and what cannot be
determined from cheap evidence.

Only triage the detections that match the user's request criteria. Do not act
on detections outside that scope.

## Triage Modes

| Mode | User signal | Depth |
| --- | --- | --- |
| Quick triage | "triage the queue", "latest detections" | Pull, group, rank, summarize; verdict from detection metadata and risk; minimal enrichment |
| Find safe closes | "what can I close", "reduce noise", "clear these" | Prioritize high-confidence false positives or benign true positives |
| Find investigations | "what should we investigate", "bad ones" | Surface malicious true positives and undetermined suspicious items for L2 |

If the user does not specify a mode, default to quick triage and avoid state
changes.

## Plan Shape

Represent this workflow with outcome-oriented tasks in the structured
`./investigation-plan`; do not copy a command-by-command checklist into scratch.
A typical L1 plan establishes the scoped population, groups and classifies it,
reconciles safe actions, and hands suspicious items to L2. Add a cross-sensor
duplicate outcome only on a console whose population spans sensors, and the
read-only accuracy-review outcome only when the user asks for it.

## Step 1: Pull The Scoped Detection Population

Use `search_detections` through `./excli-interface`. Confirm its real arguments
with `-help`. The window, the `filter` nesting trap, `id_only`, explicit
`limit`, and the volume guardrail are in **Scoping The Pull** in `../SKILL.md`.

Common filters, all nested inside `filter`:

- Open queue: `status` of `["new", ".none", "in_progress"]` (`.none` is the
  status the console shows as Open), or `recommended: true` on a console.
- Unassigned work: `assignee` of `[".none"]`.
- A category or type the user names: `categories` (for example
  `["sec.lateral"]`; `"sec"` matches every security category) or `types`.
- `resolution` and `risk_score_min` when the user's scope calls for them.

There is no participant, criticality, or disposition filter. Pull the bounded
population, paginate when needed, then rank and filter client-side, and say
what population the ranking was computed over.

If the scoped pull is unexpectedly empty, verify the status/category/type
filters, their nesting, and time units, widen the window, and relax one
constraint at a time. Check `./tuning-interface list` — a rule may be hiding the
type. After three or four defensible attempts, report every attempted scope and
stop; an empty response is not evidence for an invented clean bill of health.

## Step 2: Rank And Group

Rank client-side by:

- higher risk score;
- critical offender or victim device;
- multiple detections that share participants or adjacent attack stages;
- recency or ongoing activity;
- user-stated priority, such as "domain controllers" or "finance segment".

Group detections into one triage unit when they share:

- the same detection type;
- the same offender, victim, or peer;
- a common benign explanation, such as an authorized scanner;
- a plausible attack-stage chain on the same assets.

Compare participants by **IP**, not device OID. Two standard sensors never share
a device OID, so an OID match between them fails silently and the detections
just look unrelated. (A dedicated IDS sensor's participants resolve to its
paired standard sensor's devices, so those two can share an OID — see
`../../extrahop-excli/references/core/data-model.md`.) On a console also keep
`appliance_id` in view: detections from different sensors may be one event seen
twice rather than two related events (Step 5a).

Singleton groups are fine. Do not merge unrelated high-risk items just because
they appeared in the same queue.

## Step 3: Enrich Cost-Aware And Assign A Verdict

Climb the enrichment cost ladder in `../SKILL.md` only as far as the verdict
needs. Many high-confidence false-positive or benign verdicts (known-good
scanner, backup host, monitoring) are reachable from the bulk summary plus the
type's meaning, with no per-detection call at all. Metrics are a cheap
volume/shape check when they help decide priority. Records and packets stop L1:
escalate to L2 instead.

When you reach `search_detectionlogs`, **set `active_from`** to the detection's
start time, or the search covers only the last six hours and an older detection
comes back empty (`../../extrahop-excli/references/interfaces/known-defects.md`).

Do not pull full details for every item in a homogeneous bulk-noise cluster.
Spend detail calls on the detection that could invalidate the batch or needs L2.

### Prior-disposition history

Recurrence is the strongest false-positive signal in an enterprise SOC: this
type, from this participant, has been closed benign before. For any
FP/benign candidate cluster:

1. Run one scoped `search_detections` with the **same `types`** and `status` of
   `["closed"]` (optionally `resolution`) over a wider window than the current
   pull.
2. Match the same participant(s) client-side, on IP.
3. Check `search_investigations` (with an explicit `limit`) for cases covering
   those detections and read their `assessment`.

- A **consistent benign history** corroborates the benign read, supports raising
  confidence to **High** (making the cluster batch-closable), and supports a
  tuning recommendation (Step 4).
- A **mixed or malicious history** — some closed `action_taken`, a malicious
  investigation, or critical participants — is a caution flag: lower confidence
  and consider escalation instead of close.

Use only cheap bulk calls here — no per-detection enrichment.

### Assign

- **Verdict**: `False Positive` (the detection did not represent the claimed
  behavior or is misattributed), `Benign True Positive` (real, correctly
  detected, authorized or expected), `Malicious True Positive` (evidence supports
  unauthorized or compromise-related behavior), or `Undetermined`.
  `Undetermined` is a committed answer — the activity is real and the evidence
  does not settle it — and it carries the obligation to name what would settle
  it. It is the correct verdict wherever a benign read cannot be established on
  evidence (`investigation-workflow.md` Step 5), not a holding position.
- **Confidence**: `High` (direct evidence; alternatives largely settled),
  `Medium` (strong indication, one material gap), or `Low` (suggestive only;
  never close as benign) — including what the prior-disposition history showed.
- **AI disposition**: mirrors the verdict — `false_positive`,
  `benign_true_positive`, `malicious_true_positive`, or `indeterminate`
  (undetermined verdict, or a Low-confidence verdict you cannot stand behind).
  Propose it per **State Changes** in `../SKILL.md`; never overwrite a
  disposition a human already set — surface disagreement instead.

### Verdict x confidence x action matrix

This drives both the recommended action and whether a detection may be closed
in a batch.

| Verdict | Confidence | Action | Disposition |
| --- | --- | --- | --- |
| False Positive | High | Close (batchable) | `false_positive` |
| False Positive | Medium/Low | Present individually, or leave open | `false_positive` |
| Benign True Positive | High | Close (batchable) | `benign_true_positive` |
| Benign True Positive | Medium/Low | Present individually | `benign_true_positive` |
| Malicious True Positive | High | Propose an investigation directly, or escalate to L2 | `malicious_true_positive` |
| Malicious True Positive | Medium | Escalate to L2 to confirm (do not propose a case directly) | `malicious_true_positive` |
| Undetermined | Low | Leave open; escalate if suspicious | `indeterminate` |

Every row has a definite disposition — record it even when the action is "leave
open" or "escalate"; a verdict left unrecorded cannot be measured. Use
`indeterminate` only for a genuinely undetermined verdict, not as a substitute
for a Medium/Low-confidence but committed read.

L1 may propose an investigation directly only for a clear-cut, High-confidence
malicious true positive. Medium-confidence or uncertain true positives, and
undetermined-but-suspicious items, are escalated to L2 to confirm first. See
`escalation.md`.

Heuristics:

- Expected behavior from a known-good source (scanner, backup host, monitoring)
  -> often False Positive or Benign True Positive.
- Activity consistent with the type's ATT&CK technique, targeting or originating
  from critical devices, or correlating across multiple detections -> lean
  Malicious True Positive and consider escalation.
- For deeper correlation than quick triage allows, hand the group to
  `investigation-workflow.md`.

## Step 4: Present Detection Sets

Emit one Detection Set per group using `detection-set-output.md`. Set the
recommended action to **Close**, **Leave Open**, **Escalate to L2**, or
**Create Investigation**. Always include the `ai_disposition`. For Close,
include the resolution and notes; for Create Investigation, a suggested name and
blast-radius notes; for Undetermined, the missing evidence.

When prior-disposition history shows a recurring benign cluster, add a **tuning
recommendation** with the contents and preview described under **Tuning Rules**
in `../SKILL.md`. Creating the rule is a governed write under the approval gate,
never a step you take to complete this workflow.

## Step 5: Batch Close Decision Tree

One approval per detection is tedious; one over-broad close can bundle a real
threat with noise. Resolve both with **homogeneous batches the user reviews
once, proposed per detection ID.**

Homogeneity signals, strongest first:

- **Same `detection_type`** — the strongest signal that detections are
  equivalent.
- **Shared participant(s)** — same offender or victim, matched on **IP** as in
  Step 2.
- Consistent supporting evidence — same benign explanation, comparable risk
  scores, ATT&CK technique consistent with the benign read.

A detection is **eligible for a batch close** only when ALL hold:

- verdict is `False Positive` or `Benign True Positive` (never Malicious);
- confidence is `High`;
- resolution is `no_action_taken` — any `action_taken` close is per-asset and
  must be itemized, not batched;
- it is homogeneous with the rest of the batch by the signals above.

Pull any detection that breaks homogeneity — different type and no shared
participant, a markedly higher risk score, a critical-device exception, or an
ATT&CK technique inconsistent with the benign explanation — out of the batch and
handle it individually or hand it to `investigation-workflow.md`. There is no
cap on batch size; homogeneity is the gate.

Before proposing any close, present a single **batch summary**:

- the full list of detection IDs to be closed, with the count;
- the shared verdict, `ai_disposition`, and `resolution` being applied;
- the grouping rationale (which homogeneity signal binds them);
- an **excluded** list — detections pulled from the batch and why;
- **whether the batch spans sensors**, and if so which `appliance_id`s are
  involved, so the approval is informed rather than implicit. A batch whose
  rationale reads as single-sensor homogeneity must not quietly contain
  detections from several sensors.

## Step 5a: Suspected Same-Event Detections Across Sensors

On a console, one network event can be reported by more than one sensor whose
feeds overlap, producing separate detections with separate IDs and different
`appliance_id`s. There is no server-side sensor filter; every row carries
`appliance_id`, so grouping by sensor is client-side.

**Identity is not the test; corroborating detail is.** Treat a pair as
*suspected* same-event only when several things agree at once: the same `type`,
the same participant IP set, an agreeing `risk_score`, and `start_time` /
`end_time` close enough that one event is the simpler explanation than two.

- **Do not apply a fixed time threshold.** How closely two sensors timestamp the
  same packets depends on feed design (a buffering broker shifts arrival). Reason
  from the feed-design section of
  `../../extrahop-excli/references/core/data-model.md`: tight alignment suggests
  overlapping feeds, wide separation suggests distinct events *or* a buffered
  path, and only the operator's feed design settles it.
- **A loose grouping key badly overstates duplication.** Type plus participant
  IPs plus a coarse time bucket sweeps distinct events into large groups. Never
  report a duplicate count derived that way, never report one as fact, and state
  the method behind any estimate.
- **Even a closely aligned pair may hold different detail.** Compare
  `properties` (via `search_detectionlogs`), participant roles, and
  `object_type` (`device` vs `ipaddr`) before treating either as redundant.
  Prefer reporting both over collapsing to one.
- **Proposing is fine; deciding is not.** Tell the user you think detections are
  duplicates, with both IDs, both `appliance_id`s, and the observed time delta,
  and suggest closing them. The user makes the call.
- **Do not assume closing one copy closes another.** Treat copies as
  independent: propose each close explicitly and rely on each proposal's
  read-back status rather than inferring.

## Step 6: Propose Only Approved State Changes

After the user has seen and accepted the batch summary or Detection Set, propose
each write through `./propose-action` (contract in **State Changes** in
`../SKILL.md`). Build `params` from `update_detection -help` /
`create_investigation -help`.

- **Batch close**: one `update_detection` proposal **per detection ID**, each
  with `status: "closed"`, `resolution: "no_action_taken"`, and `ai_disposition`
  set to the verdict. Label each with the batch name so the approver can see
  they belong together. Nothing outside the enumerated list is proposed.
- **Single close with action taken**: `update_detection` with
  `status: "closed"`, `resolution: "action_taken"`, `ai_disposition` set, and a
  label naming the response that was performed.
- **Leave open, classify only**: `update_detection` with only `id` and
  `ai_disposition` — no status change. Propose it in the same turn as the
  verdict.
- **Create Investigation**: `create_investigation` with the detection IDs in
  `event_ids`, a `name`, `notes`, and the `assessment`. If an existing case
  already covers the activity, propose `update_investigation` instead — its
  `event_ids` **replaces** the whole list, so read the case with
  `get_investigation` first and send the existing IDs plus the new ones. See
  `investigation-workflow.md` for assembling the context.

If no detections match, report that directly and stop. Never overwrite human
ground truth silently: if a person already closed or assessed a detection, report
whether your read agrees or disagrees.

## Step 7: Escalate To L2

Malicious true positives and undetermined-but-suspicious items go to L2 as an
**escalation queue** — structure, prioritization, grouping and persistence in
`escalation.md`. Propose `ai_disposition` on each, **leave `status`
untouched**, and propose no investigation for a Medium-confidence or uncertain
item. Present the queue in chat and immediately continue to L2 when the user
asked to "dig into the bad ones."

## Step 8: Read-Only Accuracy Review

Run this only when the user asks how AI triage verdicts performed. It closes the
loop that recording `ai_disposition` on acted/escalated detections exists for.

Rank human ground truth by strength:

- **Strongest**: an investigation `assessment` (`malicious_true_positive`,
  `benign_true_positive`, `false_positive`).
- **Strong**: a close with `resolution="action_taken"` — a real response, i.e. a
  true positive worth acting on.
- **Usable**: an explicit human-set disposition, where present.
- **Weak / ambiguous**: a bare close with `no_action_taken`. Analysts use it for
  genuine benign closes **and** dismissed-without-investigation, so it does not
  confirm the AI verdict. Count these separately; do not fold them into the
  agreement rate.

1. Pull the review window with a time-scoped `search_detections`, paginate fully,
   and filter client-side to detections carrying both an `ai_disposition` and a
   human outcome. Pull `search_investigations` with a `limit` above the case
   count to attach assessments.
2. Bucket each detection:
   - **Agreement** — AI benign/FP and a strong human signal also benign/false;
     or AI malicious and the human acted (`action_taken` or malicious
     `assessment`).
   - **Missed true positive (safety-critical)** — AI benign/FP but a human took
     `action_taken` or opened a malicious investigation.
   - **False alarm** — AI malicious but a human closed it benign/false.
   - **Ambiguous** — only a bare `no_action_taken` close; count separately.
   - **Pending** — no human outcome yet; count separately.
3. Report the agreement rate over the strong-signal population, **the missed
   true-positive count as a separate headline safety metric** (never blended
   into one percentage), disagreements itemized by detection ID with both
   verdicts, and any pattern (a type the AI consistently misjudges). Propose
   follow-ups — a tuning recommendation, a disposition to revisit, types to route
   to L2 by default. If missed true positives appear, recommend a more
   conservative bias (prefer leave-open over close when torn).

Ground every number in tool data. **Never fabricate an accuracy rate**; if too
few detections carry a strong human signal, report raw counts instead of a
percentage. This review is read-only — it proposes no closes and no
investigations.

**On a console, state that the counts are un-deduplicated.** Some of the
population may be the same events reported by several sensors (Step 5a):
per-sensor rates are not additive, a cross-sensor total is an **upper bound**,
and a denominator with repeated events makes an agreement rate optimistic in a
way the number does not show. Say so rather than adjusting quietly, and state
the method behind any duplicate estimate.
