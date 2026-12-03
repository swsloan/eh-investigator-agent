# Health Check Reporting

Read this before writing the answer, every time. Three chat modes (Quick-look,
Default, Detailed) plus the durable HTML report. All of them are evidence-led
and reproducible, and all report only what `./excli-interface` returned.

**Default mode is correct for almost every interactive check.**

- **Quick-look**: "tldr", "is everything okay", "headline only", a bare "quick
  check". Title, verdict line, one sentence, an offer to elaborate.
- **Default**: interactive checks. One screen.
- **Detailed**: scheduled runs, audits, tagging, explicit request, or a
  programmatic consumer.
- **Durable report**: a writeup, RCA, postmortem or formal report, finished or
  inconclusive, goes through `investigation-reporting` (see *Durable HTML
  Report*), with verdict and confidence always and required sections kept even
  when empty.

---

## Shared output conventions

- **Lead with the conclusion.** A reader who stops after two sentences should
  still have the answer.
- **Report only what the interface returned.** No invented device, value,
  baseline, timestamp or URL. Example values in this skill are illustrative,
  never figures from the connected system.
- **State the window and resolution.** "Median 3 ms" means nothing without
  "over 330 half-hour samples."
- **State the sensor scope on a console.** Name the sensors that contributed
  and any that were offline or stale at query time; a figure from a subset reads
  as deployment-wide unless you say otherwise. Attribute device-level figures to
  their sensor. Do not present a cross-sensor total without addressing overlap:
  report per-sensor figures, or label the total an upper bound
  (`../../extrahop-excli/references/core/data-model.md`).
- **Pin down what a group figure covered.** Most device groups are dynamic.
  Record the member count (and for a small group, the members) as of the query
  alongside the number. Say explicitly when a figure comes from a custom device
  (`../../extrahop-excli/references/architecture/custom-devices.md`).
- **Say when the data is partial.** Truncated, sampled or paginated results are
  stated as such ("first 2,000 of more"), and every claim is scoped to what was
  seen.
- **The closing message is a deliverable, not a pointer to one.** Whatever a
  report file contains, the closing summary carries the verdict and confidence,
  the observations that most discriminate it from the leading alternative, the
  single highest-consequence action stated specifically enough to execute, and
  the principal limits.

---

## Default Mode

### Format

```markdown
## Health Check: <target>

**<Verdict>** · <Time window> · <scope qualifier if useful>

<one-sentence problem statement in plain English; for healthy reports, one sentence stating that>

**Findings**

- **<Verdict>** — *<Category>.* <one-sentence finding in plain English>
- **<Verdict>** — *<Category>.* <one-sentence finding>

**Key insight.** <one paragraph: what's happening, what was ruled out, what's still healthy.>

**What to do**

- <Operator action outside the chat>

**Drill in further**

- <Follow-up the user can paste back into chat>
```

### Rules

**Title.** `## Health Check: <target>`, H2, not H1. **Nothing follows
`<target>`**: no verdict, no estate, no scope, no appended clause.
`## DNS Health — Warning`, `## Health Check: DNS — whole environment` and
`## Health Check: Environment — estate prod/console` are all wrong.

**Verdict line.** `**<Verdict>** · <Time window>` directly under the title,
middle-dot separators. Scope, estate and coverage go here as qualifiers
(`· 3 sensors`, `· 19 servers`, `· estate prod/console`). When the request named
no window, the window here is how the reader learns you chose one
(`· Last 1 hour`). Include the verdict modifier when there is one:
`**Degraded (new)**`.

**Verdict vocabulary.** `Normal` · `Warning` · `Degraded` ·
`Insufficient Evidence`. Title case in visible output; uppercase in YAML.
Modifiers per *New vs Chronic*.

**Problem statement.** One sentence in plain English. Identifiers earn their
place; metric names and threshold values don't. For healthy reports: "All
sensors and protocols are within normal ranges."

**Findings bullets.** The core scannable element.

- Lead with the verdict word in bold. Non-negotiable.
- Italicize the category in sentence case (`*HTTP latency*`).
- Em dash, then the category and a period, then the finding:
  `- **Normal** — *DNS.* Resolution times normal.`
- One sentence per finding, with the one or two numbers that matter. Longer
  explanation goes in Key insight. Sub-bullets only for structured detail
  (per-server breakdowns), sparingly.
- Cap at 4-6 findings. Warning and Degraded always; Normal only when ruling it
  out is operationally useful or omitting it would mislead.
- **Order worst-first.** Degraded, then Warning, then Normal, and within a
  per-device list, lowest health first. A report that opens with `Normal` while
  a `Degraded` sits three bullets down buries its own headline.

**Key insight.** Short paragraph opening with `**Key insight.**` as a sentence
opener (period, not colon; not a heading). What's happening, what was ruled
out, what's still healthy, in three or four sentences. Numbers only when they
support the conclusion; no percentile tables, no threshold quotes, no metric
names (use display names: "server processing time", not `tprocess`; "flow
stalls", not `rto_multi_out`), no unexplained acronyms. Disclose any two-pass
reclassification here (excluded class, raw and actionable rate).

**What to do / Drill in further.** Bold inline labels, not headings. Plain
bullets, no emoji or icons.

- **What to do**: operator actions outside the chat.
- **Drill in further**: follow-up questions the user can paste back.

Omit **What to do** on healthy reports. Cap each section at 3-4 items.

### Detailed-mode elements, and where their content goes in default mode

These belong to Detailed mode. In default mode the *element* is omitted, but
what you wanted to say with it still has a home. **The usual default-mode
format failure is adding one of these, not omitting something required.**

| Element | Where the content goes in default mode |
| --- | --- |
| HSI percentage | Computed, not displayed. It informs the verdict word |
| **Confidence line** | **One clause inside `**Key insight.**`** ("…, and only 0.4% of flows were seen in one direction, so the transport numbers are trustworthy"). Applies to **High** as much as Medium or Low |
| Scope / time / HSI block under the title | The verdict line's scope qualifier |
| "What changed" / "What's steady" tables | The finding bullets already carry this |
| YAML footer | Nowhere: a default-mode report has no programmatic consumer |
| Structured fields under categories | The one-sentence finding |

**An observation the verdict does not explain has a destination too**: a
**Drill in further** item phrased as the question it raises ("one client made a
single write to the cache in this window and appears nowhere else: what is
it?"). Default mode has no Limits section, so this is where the closure rule in
`../SKILL.md` lands. A capability the broker lacked (a check that could not
run) is stated once in Key insight.

**A confidence line renamed is still a confidence line.**
`**Confidence: High.**`, `Scope and confidence notes: **High confidence** — …`
and a trailing `**Caveats.**` paragraph whose content is a confidence claim all
violate the rule. The test is whether you assert how much to trust the verdict
outside Key insight.

### Typography

- **Identifiers in backticks**: device names, hostnames, IPs, ids, metric
  names.
- **Link the first occurrence** of each device or group to its console page at
  the assessment window, backticks inside the link text:
  `` [`web-app-01`](https://...) ``. Re-link in **What to do** and **Drill in
  further**. Point at the *protocol* page when the finding is about one
  protocol, the overview otherwise. URL rules in `console-links.md`; never
  fabricate.
- **Magnitudes:** `1.4 s`, not `1400 ms`, once >= 1 s; `142 GB`, not bytes;
  `2.3%`, not `0.023`.
- **Time:** relative plus local timezone ("Last 24 hours"); UTC anchor only in
  YAML and the evidence index.
- Plain Markdown only: no box-drawing, decorative emoji or icons, no H2 inside
  the report, no whitespace alignment.

### Length target

One screen: title, verdict line, problem sentence, 4-6 findings, a 3-5
sentence Key insight, 3-5 next-step items. Anything longer moves to Key insight
prose, Detailed mode, or the durable report.

---

## Worked Examples (Default Mode)

Illustrative only: names, numbers and URLs are invented.

### Example 1: Device check with multi-tier root cause (Degraded, new)

```markdown
## Health Check: web-app-01

**Degraded (new)** · Last 1 hour

HTTP 5xx errors are elevated on [`web-app-01`](https://revealx.example.com/extrahop/#/metrics/devices/a1b2c3d4e5f60718293a4b5c6d7e8f90.0a1b2c3d4e5f0000/overview/?from=1&interval_type=HR&until=0), but the root cause is database latency on `db-prod-02`, not the web tier itself.

**Findings**

- **Degraded (new)** — *HTTP responses.* 2.3% of responses returning 5xx (baseline 0.3%), sustained across the full hour. Step change at 14:22 UTC.
- **Degraded (new)** — *Backend dependency.* Outbound TCP to [`db-prod-02`](https://revealx.example.com/extrahop/#/metrics/devices/a1b2c3d4e5f60718293a4b5c6d7e8f90.00aabbccdd030000/db-server?from=1&interval_type=HR&until=0) shows 4x the baseline RTO rate, and its database processing time p95 has risen from 80 ms to 1.2 s.
- **Warning (new)** — *HTTP latency.* Server processing time p95 climbed from 180 ms to 1.4 s, coincident with the 5xx rise.
- **Normal** — *TCP transport (local).* RTT and setup times normal; the issue is not at the network layer on `web-app-01` itself.

**Key insight.** The 5xx errors on `web-app-01` are real and impacting users, but the cause is one tier down: `db-prod-02` became slow at 14:22 and `web-app-01`'s responses are timing out waiting on it. Other web tier members are healthy because they balance onto `db-prod-01`. The web tier doesn't need attention; the database does.

**What to do**

- Page database on-call. Investigate [`db-prod-02`](https://revealx.example.com/extrahop/#/metrics/devices/a1b2c3d4e5f60718293a4b5c6d7e8f90.00aabbccdd030000/db-server?from=1&interval_type=HR&until=0) for long-running queries, replication lag, or storage I/O around 14:22 UTC.
- If `db-prod-02` must be removed from rotation, verify `db-prod-01` capacity headroom first.

**Drill in further**

- Run a full health check on `db-prod-02`
- Show database transactions on `db-prod-02` with response time > 1 second
```

### Example 2: Fleet check with bimodal distribution (Degraded, new)

```markdown
## Health Check: HTTP Fleet

**Degraded (new)** · Last 7 days · 19 servers

Most of the fleet is healthy, but 3 servers are newly degraded this week with material user impact. Zero HTTP errors fleet-wide: this is purely a latency problem.

**Findings**

- **Degraded (new)** — *HTTP latency.* Three servers newly degraded:
  - `17g-12400-03.sea`: response time p99 of 2.2 s
  - `16g-10300-02.sea`: p99 of 1.6 s
  - `16g-10300-03.sea`: p99 of 0.55 s, up from 53 ms last week
- **Warning (new)** — *TCP transport.* Clean on 18 of 19. `17g-12400-03` shows flow stalls on long-lived high-throughput connections; the per-packet retransmission rate is fine, so the workload pattern is the signal.
- **Warning (chronic)** — *Performance debt.* Four servers sit at p95 of about 290-400 ms, as they did last week and the week before.
- **Normal** — *HTTP errors.* Zero 5xx responses across all 19 servers and 647K responses.

**Key insight.** Twelve of 19 servers are healthy. The newly degraded servers split into two patterns: `17g-12400-03` tripled its traffic and its long-lived connections are congesting, while `16g-10300-02` and `16g-10300-03` have clean TCP but server-side latency regressions and share a naming pattern that suggests common infrastructure. The four chronically slow servers are performance debt, not new findings.

**What to do**

- Verify the traffic surge on `17g-12400-03` is intended; identify the workload causing flow stalls.
- Correlate deployment history of `16g-10300-02` and `16g-10300-03`.

**Drill in further**

- Show top HTTP URIs and methods on `17g-12400-03` over the last 24 hours
- Run a health check on `16g-10300-02` and `16g-10300-03` together
```

### Example 3: Healthy environment

```markdown
## Health Check: Environment

**Normal** · Last 24 hours · 3 sensors

All sensors and protocols are within normal ranges.

**Findings**

- **Normal** — *HTTP.* All web tier members healthy; per-server processing times within baseline.
- **Normal** — *DNS.* Resolution times normal. Some NXDOMAIN traffic from AD discovery (benign).
- **Normal** — *LDAP / Kerberos.* Domain controller authentication within normal latency.
- **Normal** — *TCP transport.* No flow stalls; retransmission rates negligible across all sensors.

**Key insight.** No protocol exceeded its warning threshold after error reclassification. The raw DNS error rate was 3.1% on `dc-west`, but 96% of those were NXDOMAIN (AD discovery and reverse lookups, unchanged from last week), leaving an actionable rate of 0.12%. Request volume is within 8% of last week's same day, so there are no silent outages.

**Drill in further**

- Show the busiest protocols by traffic volume over the last 24 hours
- Run a protocol fleet check on DNS to see per-server breakdowns
```

### Example 4: Silent outage (volume drop)

```markdown
## Health Check: DNS Recursive Servers

**Degraded (new)** · Last 1 hour · 2 servers

`dns-recursive-01` has effectively stopped serving traffic: request volume dropped 94% from baseline with no error increase, and `dns-recursive-02` is absorbing the load as a single point of failure.

**Findings**

- **Degraded (new)** — *`dns-recursive-01` volume.* 1,840 responses this hour versus 31,200 baseline (down 94%), sustained across every bucket.
- **Normal** — *`dns-recursive-02` volume.* Absorbed displaced load: 54,500 responses versus 29,400 baseline (up 85%).
- **Normal** — *DNS quality on responding traffic.* The residual traffic on `dns-recursive-01` has normal error and latency profiles: a quantity collapse, not a quality degradation.

**Key insight.** This is the failure an error-rate monitor misses entirely: `dns-recursive-01` didn't return bad answers, it returned almost none. Most clients appear to be failing over cleanly given the pickup on `dns-recursive-02`, which now carries 1.85x its baseline with no redundancy.

**What to do**

- Verify `dns-recursive-01` reachability and check for planned maintenance or change tickets.
- Monitor `dns-recursive-02` capacity.

**Drill in further**

- Check the health of `dns-recursive-01` directly
- Show TCP connection counts on `dns-recursive-01` over the last 4 hours
```

---

## Continuation Prompt

For a Warning, Degraded or Insufficient Evidence default-mode answer, optionally
end the turn by offering the top drill-downs as a follow-up choice. The report
stays self-contained. If the runtime exposes an interactive choice primitive,
use it; otherwise present a short numbered plain-text list.

Append only when **all four** hold: the verdict is not Normal; at least two
chat-actionable drill-downs exist; default mode; interactive session (not
headless, scheduled or tagging).

- 1-2 options mirror the top **Drill in further** items as short labels
  (about 40 characters).
- 1 escape hatch, non-negotiable ("I'll take it from here", "Stop here").
- Optionally 1 wildcard ("Run a different check").
- 2-4 options total, single-select. Drill-downs first, escape hatch last.
- Phrase the question orientationally ("Where would you like to investigate
  next?"), without restating the finding.

Skip it on stale-data refusals, low-activity Insufficient Evidence (the next
step, a longer window, is already in the bullets), and quick-look answers.

---

## New vs Chronic Verdict Modifier

After computing the current-window verdict, run the same assessment on the
baseline window:

- same as prior: **chronic**;
- worse than prior: **new**;
- better than prior: **recovered**.

Omit when prior-period data is unavailable, invalid or below the activity gate.
Apply in the verdict line and on individual findings that earn one.

**A modifier is single-valued.** `(new, recovered)` is not a modifier. If a
category has both a resolved burst and a live residue, those are two findings.

**For the overall status, take the modifier from the category that drives the
CURRENT verdict**, not the one with the largest numbers. A recovered category
never supplies the overall modifier while an active one is present. A headline
reading `**Warning (recovered)**` over a live, growing warning buries the thing
the reader needed first, the same defect as a findings list that opens with
`Normal` above a `Degraded`.

---

## Bimodal Fleet Presentation

When a fleet check has a wide spread, the average hides the shape.

**Detection.** Bimodal when per-device HSI standard deviation > 0.10, OR
MAD > 0.05 and at least one device is > 2 MAD below the median.

**Reporting.** Lead the problem statement with the shape ("Most of the fleet is
healthy, but 3 servers are newly degraded this week"), not the average ("Fleet
HSI: 84.9% (Fair)"). Separate new and chronic findings, using a synthetic
category such as *Performance debt* for chronic-high stable servers (Example
2). When unimodal, the average is meaningful and can be stated directly.

---

## Stale Data Handling

When the freshness gate shows data > 10 minutes old, the report **is** the
warning. Don't issue a verdict and bury staleness in a caveat, and don't emit
console links:

```markdown
## Health Check: <target>

**Insufficient Evidence** · Data stale

ExtraHop telemetry for this target is <X minutes> stale. A health verdict on stale data would be misleading because the assessment lacks current evidence for that window.

**What to do**

- Investigate sensor or appliance connectivity. Check ingestion pipelines.
- Verify the target device is still being observed (recent traffic on the relevant sensor).

**Drill in further**

- Rerun the health check once data freshness recovers
```

---

## Quick-look Mode

For "tldr", "is everything okay", "headline only", or a bare "quick check" /
"quick look". **A qualified "quick check on X" is not this mode**: it is how
people ask for a scoped Default-mode check of X.

```markdown
## Health Check: <target>

**<Verdict>** · <Time window>

<one-sentence problem statement, or "Healthy. All primary protocols within normal ranges.">

Ask me for the full report or to drill into a specific finding.
```

That's the whole output. The sentence names only what drives the verdict, even
when several things seem worth mentioning; secondary observations are what the
follow-up offer is for.

---

## Detailed Mode

For scheduled runs, audits, tagging, explicit request, or programmatic
consumers.

```markdown
**Overall status: <STATUS>.** <one-sentence summary>
**User impact:** <who is affected, how badly, blast radius>
**Likely cause:** <downstream root cause if known, else "appears localized" or "unclear">

**Scope:** <environment | device: name (role) | protocol: name>
**Time range:** <window, ending HH:MM local TZ>
**Sensors:** <contributing sensors; any stale or unreached>
**Confidence:** <High | Medium | Low> — <one-line reason>. *<the one check that would raise or lower it>*
**HSI:** <N>% (<Band>) — <bucket breakdown; "estimated from percentiles" when it was>

## Key Findings

<2-4 sentence analytical paragraph correlating findings.>

## What changed

| Category | Status | HSI | Current | Baseline | Delta | Pattern |
|---|---|---|---|---|---|---|

### <Category Name> — <STATUS>

<1-2 sentence explanation.>

- **HSI:** <N>% (<Band>) — <bucket breakdown>
- **Metric:** <current> (baseline: <baseline>, delta: <delta>)
- **Pattern:** <sustained | transient | intermittent | step-change at HH:MM>
- **Affected:** <devices, sensors, "fleet-wide">
- **Reclassification note:** <if applicable>

## What's steady

<one-line summary of Normal categories>

## Recommended next steps

**Drill deeper — paste back to continue:**
- Ask: "<follow-up>"

**Take action — human operator:**
- Do: <operator action>

<details>
<summary>Machine-readable summary</summary>

(YAML footer per the schema below)
</details>
```

---

## HSI

Computed internally for every assessment meeting the activity gate. Two roles:

1. **Verdict calibration.** HSI >= 0.94 supports Normal; 0.70-0.93 (Good and
   Fair) Warning; < 0.70 (Poor and Unacceptable) Degraded. It bounds the
   verdict against per-category threshold inconsistency.
2. **Trend tracking** across scheduled runs.

**Not displayed in default mode.** Appears in detailed mode and the YAML
footer.

Every response is classified into one bucket:

- **Satisfied**: no actionable error AND latency <= T;
- **Tolerating**: no actionable error AND T < latency <= 4T;
- **Frustrated**: actionable error of any kind, OR latency > 4T.

```text
HSI_category = (Satisfied + 0.5 * Tolerating) / Total
HSI_device   = sum(Satisfied_p + 0.5 * Tolerating_p) / sum(Total_p) across primary categories p
HSI_fleet    = same, across devices
```

Per-category `T` and `4T`, and how buckets are counted (usually estimated from
percentiles through `./excli-interface`), are in `domain-knowledge.md`, *HSI
Bucket Counts*. Secondary categories (role weighting) don't contribute to
HSI_device.

| HSI | Band |
| --- | --- |
| >= 94% | Excellent |
| 85-93% | Good |
| 70-84% | Fair |
| 50-69% | Poor |
| < 50% | Unacceptable |

**Activity gate.** HSI needs >= 100 samples for driving primary categories.
Below this, don't compute it: default mode says "Insufficient Evidence" with a
one-line reason; detailed mode shows bucket counts
(`12 Satisfied / 0 Tolerating / 0 Frustrated (insufficient samples)`).

---

## YAML Footer Schema (Detailed mode only)

```yaml
scope: <environment | device | protocol>
target: <string>
target_role: <string>
target_oids: [<int>]
sensors_observed: [<int>]
window: <duration string>
window_end_utc: <ISO timestamp>
overall_status: <NORMAL | WARNING | DEGRADED | INSUFFICIENT_EVIDENCE>
verdict_modifier: <new | chronic | recovered | null>
user_impact:
  affected_population: <string>
  affected_volume_estimate: <string>
  blast_radius: <string>
likely_root_cause:
  tier: <string>
  device: <string>
  evidence: <string>
hsi: <float 0..1>
hsi_band: <Excellent | Good | Fair | Poor | Unacceptable>
hsi_buckets: {satisfied: <int>, tolerating: <int>, frustrated: <int>, total: <int>}
hsi_estimated: <bool>     # true when buckets came from percentile interpolation
confidence: <high | medium | low>
data_freshness_seconds: <int>
baseline: <string>
screen: <capture | device_group>
checks_not_run: [<string>]  # e.g. asymmetric_routing when screening on device groups
volume_drop_check:
  performed: <bool>       # always true; populated even on clean checks
  anomalies: [<string>]
findings:
  - category: <string>
    status: <string>
    verdict_modifier: <new | chronic | recovered | null>
    hsi: <float>
    pattern: <string>
    affected: [<string>]
    reclassification: <string when applicable>
fleet_distribution:
  bimodal: <bool>
  hsi_mean: <float>
  hsi_median: <float>
  hsi_min: <float>
  hsi_max: <float>
  outlier_count: <int>
recommended_followups: [<string>]
recommended_actions: [<string>]
proposed_writes: [<string>]  # tag changes proposed via ./propose-action, still pending
caveats: [<string>]
evidence: [<workspace path>]
```

---

## Tagging Mode

Activates on "tag the results", "mark the unhealthy ones", or "persist as
tags". It persists conclusions as device tags the operator can filter on
between runs. It needs the tags `Health-Warning` and `Health-Degraded` to
already exist.

Tag changes are writes. `./excli-interface` refuses write-class tools, so each
assignment or removal goes through `./propose-action` and stays pending until a
person approves it in the UI:

```bash
./propose-action -json '{"capabilityId":"assign_devicetag_to_devices","params":{...per assign_devicetag_to_devices -help...},"label":"Tag 3 devices Health-Degraded after the 14:00 health check"}'
```

1. **Tags must already exist.** Confirm with `search_devicetags` (read). If a
   tag is missing, report it and skip; never claim to have created one.
2. **Clear stale state first.** Propose unassigning the managed tags from the
   devices in scope, so a recovered device does not keep yesterday's tag.
   `list_devicetags_for_device` shows current state.
3. **Propose the assignment** of the tag matching each conclusion to the member
   OIDs. One proposal per tag over a batch, with the exact device list.
4. **Report a tagging summary**: devices proposed for tagging, proposed for
   clearing, any errors, and that the changes are **pending approval**. Never
   report a proposed change as applied.

Only devices actually assessed get tagged, never ones that passed a screening
step unexamined. A device named explicitly in the request always gets tagged.
Report per-device errors and continue rather than aborting.

## Recurring Runs

The analysis is identical however it is invoked. Upstream recommends that
scheduled runs always enable tagging; here a scheduled run can only *propose*
tag changes, which wait for a person, so say so in the run summary.

- **Match the window to the cadence.** Hourly runs use an hour window; a
  morning run uses the overnight window.
- **Always produce a run summary**: what it found and what it proposed.
- **Stagger runs** against the same appliance; don't schedule environment
  checks and protocol sweeps at the top of the same hour.
- **Watch baseline boundary effects.** Prefer same-day-last-week for windows of
  a day or more.
- **Record which sensors contributed to each run**, and re-check the sensor set
  each run; a sensor dropping out otherwise reads as a trend.

---

## Durable HTML Report

Use the `investigation-reporting` skill and the operational health report type:

- reference: `../../investigation-reporting/references/operational-health-assessment.md`
- template: `../../investigation-reporting/assets/operational-health-template.html`
- output path: workspace root as `report-<short-slug>.html`

Use it for environment health assessments, periodic service health summaries,
protocol fleet reviews, critical-device health baselines, health checks with
material Warning or Degraded findings, and user-requested reports.

Use the NOC/SRE incident template
(`../../investigation-reporting/references/noc-sre-investigation.md`) instead
only when the health check has become an incident, RCA or postmortem with
duration, impact, root cause, and follow-up owners.

### Report Content Requirements

1. Title, scope, window, prepared time, and data sources.
2. Status strip: overall health, telemetry confidence, scope.
3. Executive health summary: answer first.
4. Key indicators: healthy/degraded categories, freshness, request volume,
   error or latency headline.
5. Health domains or fleet breakdown: Normal/Warning/Degraded/Insufficient
   Evidence per domain.
6. Findings: each tagged Observed or Assessed and tied to evidence ids.
   Load-bearing facts sit in a labelled row next to the verdict they support,
   not only in prose.
7. Baseline and change: new, chronic, recovered, or steady.
8. Recommendations: stabilize, investigate, tune, or monitor.
9. Scope, method, and limits, including what ExtraHop cannot see and which
   checks the broker could not run (for example the asymmetric-routing check
   under device-group screening).
10. Evidence index with exact query pointers and raw evidence paths.

If a section has no evidence-backed content, say why it is inapplicable rather
than leaving template example content.

### Evidence References

Every figure in a durable report points to an evidence row:

- source type: metrics, records, devices, appliance metadata, packet analysis,
  or an external artifact supplied by the user;
- exact `./excli-interface` command or request body file;
- collection time in UTC;
- workspace output path;
- concise result.

Preserve raw JSON. Calculations, grouping, and chart or table preparation
belong in `scratch/`.
