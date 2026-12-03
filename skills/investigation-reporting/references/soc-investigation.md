# SOC investigation report

For a security investigation: a detection, alert, or suspected incident. The question is *"is this malicious, and how bad?"* Template: `assets/soc-investigation-template.html`.

## Structure

Numbers match the template's section markers (`<!-- 7. KEY QUESTIONS AND FINDINGS -->`), so a row here and the comment you edit carry the same number.

1. **Title / subtitle** — what was investigated, in one line.
2. **Verdict** — three cells: *Disposition* · *Confidence* · *Severity* — plus the evidence-ladder strip beneath it.
3. **Analyst Summary** — what happened, what it means, what to do. Stands alone.
4. **Key Numbers** — optional; delete the section when no figure earns a tile.
5. **Entities Involved** — hosts, users, IPs, domains, processes; each with role (`offender|target|infra|identity|external`) and criticality (domain controller, crown jewel, external).
6. **Scope and Timeline** — what was examined and the event sequence, UTC. Include the attack-chain flow when stages map to a kill chain. The flow shows **every stage considered**: one without evidence appears as *Not checked* or *Not observed*, not as a gap. Map every technique the evidence supports, not only the detection's.
7. **Key Questions and Findings** — Q&A. Each: one-line answer, why it mattered, findings tagged `[Observed]`/`[Assessed]`, evidence refs, confidence, MITRE ATT&CK ID(s) where applicable.
8. **Third-Party Enrichment** — material web research or external-tool findings, one source-attributed entry per lookup/finding. For web research, cite the original URL and local `research/` memo. For ReversingLabs, use `data-source="reversinglabs"` on every entry so its RL icon is shown; preserve the vendor verdict/scope and cite the local `reversinglabs/` artifact. Separate provider reports from investigator assessment and from ExtraHop observation. Delete this section when no useful enrichment was performed.
9. **Alternatives Considered** — other explanations that fit the evidence and why each was kept or ruled out. Narrative, not a scored matrix.
10. **Evidence Summary** — every supporting metric, record, packet with its provenance (source, exact `./excli-interface` call, UTC collection time, result pointer; sensor on a console). Keep external source artifacts in Third-Party Enrichment rather than presenting them as ExtraHop evidence.
10a. **Indicators** — every machine-usable value the evidence supports (IPs, domains/SNI, URIs, JA4/JA4S/HASSH, user agents, accounts), one per row, each with its evidence ID. **Required for a True Positive**; delete it otherwise when nothing is machine-usable.
11. **Limits and Open Questions** — checked-and-clean / could-not-determine / what ExtraHop can't see.
12. **Control Gaps Observed** — security controls absent, misconfigured or not yet deployed on the affected assets during the window: the control, the evidence it was absent, and the consequence for this incident. Distinct from the visibility limits in 11 — these are the customer's to fix — and a gap noticed while ruling an alternative out belongs here rather than in that paragraph. Delete the section only when none was observed.
13. **Recommended Next Steps** — *Contain/Respond* (now) · *Investigate further* (soon) · *Tune detection* (back-tested, with a measured false-positive rate and a deployment order — see the reporting skill).

## Disposition vocabulary

- **True Positive** — real malicious or unauthorized activity.
- **Benign True Positive** — fired correctly on real but authorized/expected activity.
- **False Positive** — the detection was wrong; no such activity occurred.
- **Inconclusive** — evidence insufficient to decide. Pair with specific open questions.

## Confidence vocabulary

- **High** — direct evidence; alternatives ruled out.
- **Moderate** — strong evidence with a small gap or unconfirmed assumption.
- **Low** — suggestive evidence; plausible alternatives remain.

## Done

- A reader gets disposition, confidence, and severity from the top alone.
- Every finding opens with a one-line answer, is tagged Observed/Assessed, and points to evidence.
- At least one alternative is addressed, or its absence justified.
- A True Positive carries an Indicators table; control gaps noticed anywhere in the work are promoted to their own section.
- Limits name what's clean, unknown, and unseeable.
- No template example content remains.
