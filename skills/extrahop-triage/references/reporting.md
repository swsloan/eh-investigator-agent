# Triage Reporting Nuance

Use this file to decide how triage findings should be handed off, and for the
shared verdict vocabulary, chat conventions, and state-change and tagging rules
the triage references cite. The
`investigation-reporting` skill remains authoritative for report mechanics,
template selection, required sections, evidence provenance rules, styling, and
HTML output.

## Authority Boundary

This triage skill decides:

- whether the result should stay in chat, become a Detection Set, or become a
  durable report;
- whether a durable report should route to SOC investigation or threat hunting;
- which triage-specific context should be carried into that report.

The `investigation-reporting` skill decides:

- the report type's structure and vocabulary;
- the HTML template and filename rules;
- how evidence, limits, alternatives, recommendations, and visuals are rendered;
- when to remove or keep template sections.

If this file and `investigation-reporting` appear to conflict,
`investigation-reporting` wins for all durable report content and formatting.

## Output Decision

Use chat only when the user asked for quick triage, the answer is minor, or the
result is "nothing material found." Lead with what can safely close, what should
stay open, and what needs investigation.

Use `detection-set-output.md` when the answer carries an action-bearing triage
decision: close, leave open, escalate to L2, create an investigation, or ask the
operator to perform a RevealX action. Detection Sets are chat handoff blocks,
not report templates.

Use a durable HTML report when the user asks for one or when triage reaches a
material security conclusion: confirmed or strongly suspected malicious
activity, meaningful blast radius, incident handoff, or a proactive hunt result
worth auditing later.

Do not create a triage-specific HTML template. Existing report types cover the
deliverables.

## Report Routing

When a durable report is needed, load `investigation-reporting` and then the
chosen report-type reference:

| Triage result | Use |
| --- | --- |
| Single detection, alert, suspected incident, confirmed compromise, or benign/false-positive disposition that needs durable handoff | SOC investigation |
| Proactive sweep across a hypothesis, IOC set, population, or environment | Threat hunt |
| Queue triage without a material case | Chat Detection Sets and escalation queue, not an HTML report by default |
| Operational root cause, outage, latency, or service health | Pivot to `extrahop-health-check` / NOC or operational health reporting |

## Triage Context To Carry Into A Report

Pass these triage-specific facts into the selected report type when they exist:

- the final disposition: malicious true positive, benign true positive, false
  positive, or undetermined;
- confidence and why it is calibrated that way;
- detection IDs, types, categories, risk scores, and MITRE ATT&CK mappings;
- offender/victim roles, device criticality, and any identity or external
  participants;
- the L1/L2 path: what was safely closed, what was escalated, and why;
- prior benign or prior malicious history that affected confidence;
- safe-close or tuning recommendation rationale;
- alternatives considered, especially the strongest benign explanation;
- open questions and visibility limits from ExtraHop's passive network view.

Let `investigation-reporting` decide where these facts belong in the SOC or
threat-hunt structure.

## Triage-Specific Caveats

- A queue-triage summary is not automatically an incident report. Report only
  the material case or hunt result, and keep routine queue-clearing in chat.
- A Detection Set can summarize an action, but it does not replace a SOC report
  when the activity is malicious or materially risky.
- A clean proactive hunt can be worth a threat-hunting report when coverage is
  strong and the result is useful for audit.
- Do not claim a detection was closed, tuned, tagged, or escalated unless its
  `./propose-action` proposal reads verified or executed, or the user performed
  the action outside the agent. A pending proposal is reported as pending.
- Do not infer absence of compromise from empty records alone. Preserve the
  retention, scope, and query-shape limits for the selected report type to
  render.

## Chat Output Conventions

These apply to triage answers in chat. For durable reports,
`investigation-reporting` governs.

- **Lead with the conclusion.** The verdict comes first; a reader who stops
  after two sentences should still have the answer. Keep framing prose short and
  let structured blocks carry detail.
- **Prose carries reasoning; tables carry evidence.** A fact that is
  load-bearing for a verdict appears in a labelled row adjacent to that verdict —
  the discriminator table in `detection-set-output.md` — not only inside a
  paragraph or an appendix.
- **Identifiers in backticks**, wrapped in console links where
  `console-links.md` allows.
- **State the window, the limit, and the sensor scope.** A count without its
  window and vantage point cannot be judged. On a console, name the sensors that
  contributed and any that were offline or stale, attribute detection-level
  figures to their `appliance_id`, and do not present a cross-sensor total
  without saying overlap was not ruled out and labelling it an upper bound
  (`../../extrahop-excli/references/core/data-model.md`).
- **A control gap found while ruling something out is still a finding.** A
  security control absent or misconfigured on the affected assets during the
  window gets its own line, not an aside inside a ruled-out hypothesis.
- **The closing message is a deliverable.** It independently carries the verdict
  and confidence, the two or three most discriminating observations, the single
  highest-consequence recommended action stated specifically enough to execute,
  any proposals still awaiting approval, and the principal limits.
- **Quick-look mode.** For "tldr" or "headline only", collapse to a one-line
  verdict, one sentence, and an offer to elaborate.
- **Continuation.** When an interactive answer ends with two or more actionable
  drill-downs, offer them as a short list with an escape hatch. Skip this on
  clean results and unattended runs.

## Shared Vocabulary

**Confidence** — `High`, `Medium`, `Low`: how much the evidence supports the
conclusion. State it whenever you commit to a verdict.

**Undetermined / Insufficient Evidence** is a real answer, not a failure. Use it
when freshness, sample count, baseline validity, or retention makes a verdict
unsupportable, and name what would settle it. It outranks a guess every time.

**AI disposition** — the machine verdict recorded as telemetry, deliberately
separate from human-facing fields: `false_positive`, `benign_true_positive`,
`malicious_true_positive`, `indeterminate`. It exists so machine verdicts can be
**scored against human ground truth** — the human `resolution` on a detection
and the `assessment` on an investigation (the accuracy review in
`triage-workflow.md` Step 8). Use `indeterminate` for anything you cannot stand
behind.

**Never overwrite human ground truth.** If a detection already carries a human
disposition, resolution, or case assessment, do not propose a write that
replaces it. Propose a machine verdict only where none exists, and where the two
differ, surface the disagreement — that disagreement is the signal worth having.
Read the existing `ai_disposition` first (a missing key means *unset*,
`../../extrahop-excli/references/interfaces/known-defects.md`); **where you
cannot read it, do not propose writing it** — record the verdict in the answer
instead.

**Mapping to `evidence/verdict.json`.** The triage verdict and the
`evidence-ladder` disposition describe the same judgment in two vocabularies:

| Triage verdict | `ai_disposition` | `verdict.json` disposition |
| --- | --- | --- |
| Malicious True Positive | `malicious_true_positive` | `malicious` |
| Benign True Positive — sanctioned or expected activity | `benign_true_positive` | `benign-authorized` |
| Benign True Positive — real, not a threat (hygiene/misconfiguration) | `benign_true_positive` | `benign` |
| False Positive | `false_positive` | `false-positive` |
| Undetermined | `indeterminate` | `inconclusive` |

## State Changes And Tagging

Every write — closing a detection, proposing a disposition, opening or
extending an investigation, creating a tuning rule, assigning or clearing tags —
changes what the next person sees, and every one goes through `./propose-action`
under **State Changes** in `../SKILL.md`. A narrower limit from the user wins:
if they have said what may be written (one console, certain objects, or
nothing), dispositions fall under it like any other write; record the verdict in
the answer instead.

**Tagging** applies only when the user asks to persist conclusions as device
tags ("tag the compromised hosts", "mark the ones we cleared"):

1. **Tags must already exist.** Confirm with a device-tag search. If one is
   missing, report it and skip — this workflow does not create tags.
2. **Clear stale state first.** Propose `unassign_devicetag_from_devices` for
   the managed tag on in-scope devices whose conclusion changed, so a recovered
   device does not keep yesterday's tag.
3. **Propose `assign_devicetag_to_devices`** with the tag matching the
   conclusion and the member OIDs.
4. **Report a tagging summary** — devices proposed for tagging and clearing,
   each proposal's status, and any errors.

Tag only devices actually assessed, never ones that passed a screening step
unexamined. A device the user named explicitly is always included. Report tag
errors and continue rather than aborting.
