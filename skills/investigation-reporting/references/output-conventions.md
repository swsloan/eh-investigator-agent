# Output conventions (all report types, and chat answers)

Conventions every deliverable shares — reports, Detection Sets, discovery inventories, and the chat answer that accompanies them. Type-specific structure lives in each report type's reference.

---

## Writing

**Lead with the conclusion.** The verdict, the status, or the inventory comes first; the supporting detail follows. A reader who stops after two sentences should still have the answer.

**Keep visible prose short.** One or two sentences of framing, then the structured content. Let tables carry detail. If a chat answer runs past one screen, you are over-reporting — the depth belongs in the report.

**Identifiers in backticks.** Device names, IPs, hostnames, metric names, record types, detection IDs. (This app does not build console deep-links; plain backticked identifiers plus the OID or detection ID are the reproducible pointer.)

**Tables for incidental lists** — devices, records, endpoints. The primary verdict belongs in the report's verdict/status card rather than in a table.

**Prose carries reasoning; tables carry evidence.** Where a fact is load-bearing for a verdict, it appears in a labelled row adjacent to that verdict — not only inside the paragraph that reasons about it, and not only in an appendix. A reader deciding whether to act scans for the discriminating facts, and prose hides them from a person as effectively as from a parser.

**Report only what the interface returned.** Never fabricate a host, IP, count, record or link — in tables, captions and summaries as much as in prose. A partial or failed pull is reported as partial or failed.

## Scope every number

**State the window and resolution.** "Median 3 ms" means nothing without "over 330 half-hour samples." A reader who cannot tell whether a flat line is calm or under-sampled cannot use the finding.

**State the sensor scope on a console.** Same reasoning as the window: a number without its vantage point cannot be judged. Metric responses are structured per sensor (`sensors[]`), and a device's `node_id` names the sensor that discovered it. Before publishing any aggregate:

- **Name the sensors that contributed**, and name any that returned nothing. A figure drawn from a subset of a deployment reads as deployment-wide unless you say otherwise, and that is the most common way a console report misleads.
- **Attribute device- and detection-level figures to their sensor.**
- **Do not present a cross-sensor total without addressing overlap** (`../../extrahop-excli/references/core/data-model.md`): report per-sensor figures, or give a total, say plainly that overlap was not ruled out, and label it an upper bound.
- Where sensors disagree about the same host, **report both** rather than choosing — after confirming the two rows are the same kind of object.

**Pin down what a group figure covered.** Most device groups are dynamic, so their membership is re-evaluated over time and a figure quoted for one is not reproducible on its own. Record the member count — and for a small group the members — as of the query (`list_devices_in_devicegroup`), alongside the number. Say explicitly when a figure comes from a **custom device** (`../../extrahop-excli/references/architecture/custom-devices.md`), and give same-named custom devices on different sensors one figure per sensor.

## Findings that are easy to bury

**A control gap found while ruling something out is still a finding.** Security controls that were absent, misconfigured or not yet deployed on the affected assets during the incident window are distinct from sensor visibility limits, and they are the more actionable of the two. An agent still being deployed to the victim on the day it was compromised, an empty threat-intel feed, an interception proxy nobody alerted on — each belongs in its own section (SOC: *Control Gaps Observed*) with the control, the evidence it was absent, and the consequence for this incident. Promote it out of the alternatives paragraph where it was noticed; an aside inside a ruled-out hypothesis reads as reasoning the author discarded.

**Insufficient Evidence is a real answer, not a failure.** Use it (as *Inconclusive*, *Not determined*, or the type's equivalent) when freshness, sample count, baseline validity, or retention makes a verdict unsupportable. It outranks a guess every time.

## The closing message

**The closing message is a deliverable, not a pointer to one.** Whatever the report file contains, the chat answer independently carries the verdict and confidence, the two or three observations that most discriminate it from the leading alternative, the single highest-consequence recommended action, and the principal limits. State the action specifically enough to execute — the parameters and the sequencing, not the category of action. Assume the reader acts on the summary alone, because frequently it is all they read.

**Quick-look mode.** For "tldr", "is everything okay", or "headline only", collapse to a one-line verdict, one sentence, and an offer to elaborate.

**Continuation.** When a report ends with two or more actionable drill-downs, offer them as a short list of follow-ups ending the turn, with an escape hatch ("or stop here"). Skip this on clean results.
