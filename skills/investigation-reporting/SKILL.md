---
name: investigation-reporting
description: "Writes clean, interrogatable HTML reports from ExtraHop work and routes among threat hunt, SOC/security, NOC/SRE operations, operational health, informational, and PQC TLS readiness report types. Use for threat hunts, security detection triage, detections/incidents, outages/latency/RCA/postmortems, health checks/performance/hygiene summaries, and post-quantum TLS/key-exchange readiness assessments. Trigger when the user asks for a report, writeup, findings, summary, RCA, or postmortem; when an investigation reaches a material conclusion; or when a question is better answered as a written deliverable. Also covers charts and figures for a report (trend, top-N, before/after) and the ExtraHop brand tokens. Reports are written into this skill's HTML templates, never as Markdown. If the user only asked a question and the answer is minor, answer in chat and offer a report instead of writing one unprompted."
---

# investigation-reporting

Turn finished ExtraHop work into a report a reader can audit: they can separate fact from inference and reproduce every number. That principle outranks every rule below.

**This skill formats an investigation; it does not conduct one.** When the request is to investigate *and* report, run the investigation with its own skill first — `extrahop-triage` for a threat, `extrahop-health-check` for a performance problem, `extrahop-discovery` for an application inventory — and come back here to write it up. The analytical bars live there: what a benign verdict has to show, which field carries an interaction's outcome, what a volume figure has to be cross-checked against. Formatting a conclusion that was never tested produces a report that is well structured and wrong, which is worse than an ugly one.

**Load with this skill:** `references/output-conventions.md` (conventions every deliverable and closing message shares) and `references/brand.md` (color, type, status palette). Figures are conditional — see *Visuals* under **Output**.

## Pick the report type

| Type | Use when | Reference | Template |
|------|----------|-----------|----------|
| Threat hunt | Proactive, hypothesis-driven sweep. "Is *anyone* doing X?" | `references/threat-hunting.md` | `assets/threat-hunting-template.html` |
| SOC investigation | A detection, alert, or suspected security incident. "Is this malicious?" | `references/soc-investigation.md` | `assets/soc-investigation-template.html` |
| NOC/SRE investigation | Outage, latency, degradation, capacity. Incident report, RCA, postmortem. | `references/noc-sre-investigation.md` | `assets/noc-sre-template.html` |
| Operational health | Health checks, service posture, protocol fleet reviews, critical-device baselines. | `references/operational-health-assessment.md` | `assets/operational-health-template.html` |
| Informational | Freeform: performance review, hygiene/risk ranking, periodic summary. | `references/informational-report.md` | `assets/informational-template.html` |
| PQC TLS readiness | Inventory internal TLS servers and assess post-quantum key exchange adoption. | `references/PQC-Readiness-Report.md` | `assets/pqc-readiness-report-template.html` |

Open the matching reference for that type's structure, vocabulary, and done criteria. When a task spans two (a hunt that turns up a live threat), pick the type that fits the *deliverable*, and borrow sections as needed.

For `extrahop-triage` work, do not create a separate triage report type by default. Use SOC investigation for detection/alert/incident outcomes and threat hunting for proactive sweeps or hypothesis-driven searches. Quick queue triage usually stays in chat as Detection Sets unless the user asks for a report or a material case deserves durable handoff.

## Report, or just answer?

A report is the right output when the user asks for one, or when the work reaches a **material** conclusion — a real threat, a real incident, a significant risk — that deserves a durable, auditable record. Write it then, even if they only asked a question.

When the user just asked a question and the answer is minor or negative ("Any major DHCP issues right now?" → "No"), answer in chat with the supporting detail and **offer** the report: *"Want me to write this up?"* Don't generate one unprompted.

When it's unclear which the user wants, ask.

## Shared discipline (all types)

- **Separate observation from inference.** State what the data shows, then what you conclude. Tag findings `[Observed]` or `[Assessed]`.
- **Every claim is traceable.** Each finding points to an evidence item; each evidence item names its source, the exact query, the UTC collection time, and a result pointer (workspace evidence file, count, or ID) so someone else could re-run it. On a console the source includes **which sensor** the data came from (`references/output-conventions.md`, *State the sensor scope on a console*).
- **It resolves.** End in a verdict/outcome/answer with calibrated confidence — even when that answer is *inconclusive* or *not determined*.
- **Show the evidence depth.** Fill the ladder strip under the verdict card: mark the rungs you actually reached (metrics → records → packets) with class `reached`, and — SOC reports only — the detection source. Keep it consistent with `evidence/verdict.json`; see the `evidence-ladder` skill.
- **Don't overclaim.** "Correlates with" is not "caused by."
- **Every derived number names its basis.** A rate, a mean, a bytes-per-packet figure states the record type and the arithmetic behind it. Flow-record `bytes`/`pkts` and pcap TCP-payload totals measure different quantities, and printed side by side they read as one measurement that does not reconcile. Compute any comparator the same way from the same source, and when a later sample supersedes an earlier one, say so rather than leaving both in the document.
- **Bound the claim, not just the limits section.** When a count came off a query that hit its `limit`, or off a window that starts at the retention edge, the sentence depending on it carries the bound: "the only client in the 1,000 rows returned", not "the only client ever". A caveat three sections away does not travel with the claim when a reader quotes it.
- **Two readers, one document.** The top (verdict + summary) stands alone for the 30-second reader; reasoning and provenance sit below for the auditor.
- **Name the blind spots.** Every report says what was checked-and-clean, what's unknown, and what the tool itself can't see (e.g. *What ExtraHop can't see*). *Could not determine* also holds **every observation the verdict does not explain**. Each *can't see* entry is itself a finding and cites the evidence item that probed it; a blind spot nobody queried goes under *could not determine* as "not examined" — stated as a structural limit, it ends the inquiry for every later reader.
- **Keep third-party enrichment distinct.** In threat-hunt and SOC reports, put material web research and vendor/tool findings in the **Third-Party Enrichment** section, separate from ExtraHop observations. Use the `security-research` skill for current external context. Cite the original URL and local `research/` memo for web claims; cite the local source artifact and collection UTC for every other provider. Never present an external claim as an ExtraHop observation. Keep the section only when enrichment materially informs identity, intent, severity, scope, or response; delete it otherwise. One card equals one source finding or lookup.
- **Preserve source semantics.** State what the provider reported, then label any synthesis as investigator assessment. A missing, empty, errored, or not-found response is *unknown* — not benign. Correlate external indicators back to ExtraHop before claiming they were observed in the environment.
- **Brand ReversingLabs entries consistently.** In the threat-hunt and SOC templates, every ReversingLabs item is an `<article class="enrichment" data-source="reversinglabs">` (copied from the inert `<template>` in that section); the template applies the bundled square RL icon to each item's source badge. Use `ReversingLabs reported` and `Investigator assessment` language, preserve the vendor verdict and scope, and cite the matching `reversinglabs/` artifact.

## Recommended detections must be back-tested

A proposed detection is a claim about the estate, so it carries the same evidence
burden as every other claim in the report. An untested rule is a guess with a number
on it, and it reads to the reader as a measurement.

Before a rule ships in *Tune detection* or its equivalent:

- **Run it.** Express the rule as a record or metric query and execute it over the retained window. Report the hit count, and split the hits into the activity under investigation versus everything else.
- **State the false-positive rate in the estate's own units** — per day or per week, naming the window it was measured over. "0 self-signed certificates in 414 sessions over 9 hours" is a threshold; "unusual certificates" is not.
- **Derive every number.** A threshold names the baseline it came from. If you did not measure it, say the rule needs tuning before deployment rather than inventing a figure.
- **Order the rules and justify the order.** Earliest reliable signal and lowest false-positive cost win, not severity. Say which to deploy first and why — a rule that fires on the opening handshake beats one that needs hours of cadence to accumulate.
- **Name the deployability constraint.** Does the rule need TLS decryption, a record type this estate retains, a field only populated on some firmware, or sensor placement this customer lacks? A rule that only fires inside the decryption footprint must say so.
- **Report the rules that failed the back-test.** A retired rule with measurements behind it is worth more than an untested suggestion — especially when the test shows it catches a benign comparator at or before the threat (a legitimate long-poll scoring *lower* on bytes-per-packet than the implant, say). Retiring it on the record stops the next analyst proposing it again.
- **Never propose suppressing the detection you just validated.**

If the deciding feature cannot be expressed as a rule — a cadence nested inside
another cadence, a jitter quantum — say so plainly and offer it as a hunt technique
rather than dressing it up as an alert.

## Output

- **Format:** one HTML file at the **workspace root**, named `report-<short-slug>.html`. Inline all report CSS; no external network assets. Keep the template's app-local Source Sans 3 stylesheet link (`/vendor/source-sans-3/source-sans-3.css`); never replace it with Google Fonts or an inlined font — the viewer only loads fonts from the app itself, and the PDF export resolves the local link. Never Markdown. If the runtime cannot write files, say so and deliver the same structure as Markdown, noting explicitly that it is a fallback, not the deliverable.
- **Start from the template.** Copy it byte-for-byte (`cp assets/<type>-template.html <workspace>/report-<slug>.html`), then fill it in. The `<style>` block ships unmodified — never re-type or "optimize" it; hand-transcribed CSS has dropped load-bearing declarations and broken rendering before. Each section is marked with an HTML comment (`<!-- 5. ENTITIES -->`); replace the example content, and duplicate or delete repeating components to fit the case.
- **Then delete the template's header comment** — the `<!-- ===… -->` block above `<title>`. Read it first: it lists the status tokens and the invented identifiers. It is guidance for you, not part of the report, and because it names the invented identifiers, the worked-example check below will find them in any file that ships it. Keep the footer line `Generated by the ExtraHop Investigation Agent` — the app uses it to recognize a report.
- **Wire findings to evidence.** Each finding's `<a class="evref" href="#E1">E1</a>` must point to a real Evidence Summary row (`id="E1"`). Renumber as needed. Every finding opens with its bold one-line `<p class="answer">`, so the report scans from question lines and answer lines alone.
- **Theme support is built in.** Templates default to light, support dark previews when a host adds `data-report-theme="dark"` to `<html>`, follow `prefers-color-scheme: dark` in normal browsers unless `data-report-theme="light"` is set, and force light tokens for print/PDF. Do not remove those theme rules.
- **Drive all status color through the data-attributes** documented at the top of each template (`data-sev`, `data-conf`, etc.). Never invent colors.
- **Remove all worked-example content** — the templates' hosts, users, IDs, and domains are invented. None may ship in a real report. Each template's header comment names its own invented identifiers, but those lists are hand-maintained and have drifted before; the rule that survives an edit is that **anything in the delivered file you did not put there yourself is worked-example content**. Before shipping, grep the file for `example`, `INC-`, `PD-`, `@`, and any hostname, IP or ticket id you cannot trace to this investigation.
- **Keep the source.** The HTML *is* the source. If asked for a PDF, point the user at the file viewer's PDF download (the app renders it server-side and resolves the app-local font) rather than rendering one yourself; don't delete the HTML without asking. The templates are sized for US Letter with page breaks planned — preserve that.
- **Visuals earn their place.** Include the timeline whenever there's more than one event. Use flows, cards, metrics, and tables where they tell the story faster than prose. **A figure earns its place when a finding rests on a value moving over time and the change is the point** — a step in response time, a spike, a recovery to baseline; a Key Numbers tile stating a before/after or vs-baseline value is the signal to ask. Most reports need none. When one earns it, follow `references/charts/charts.md` (pipeline), `references/charts/design.md` (form and palette) and `references/charts/embedding.md` (markup, caption, verification).
- A chat answer may summarize the report; it never replaces it.

## Done (all types)

- The report exists as an HTML file at the workspace root, not only as a chat answer, and its `<style>` block is identical to the template's.
- The verdict, status or answer and its confidence (and severity, where the type has one) are readable from the top of the page alone.
- Every finding opens with a one-line answer, is tagged Observed or Assessed, and points to an evidence item; every evidence item could be re-run by someone else from what is written.
- Investigation reports: at least one alternative or competing hypothesis is addressed, or its absence justified.
- Limits name what was checked-and-clean, what is unknown, and what the tool cannot see, each "cannot see" entry citing the probe behind it.
- **Investigation reports (threat hunt, SOC, NOC/SRE): every record type in the census of the main entity appears in the report** — as a finding, a ruled-out alternative with its evidence, or under *could not determine*. Record EQL (`| summarize count() by type`) is not available here, so take the census by paging `./excli-interface search_records` with `"types":["_all"]` and a `.ipaddr` (or discovery-ID `client`/`server`/`sender`/`receiver`) filter on the entity over the report's window, and list the types the returned rows carry. That census is partial: a type whose records fall outside the rows returned is missed, and nothing says so. Name it as partial under *could not determine*, with the number of rows it read.
- The closing chat message carries the verdict, the discriminating observations, the top action and the principal limits on its own (`references/output-conventions.md`).
- **No placeholder or example content from the template remains**, and the header comment is gone.

## The out

The template serves the report, not the other way around. If a section doesn't apply, delete it. If a structurally required section has no content, keep it and say why ("No alternatives survived scrutiny"). If a request genuinely doesn't fit any template — a one-number answer, a quick table — don't force one; answer directly. Skipping the template is allowed, but be ready to explain why it was the better call.
