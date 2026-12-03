# Detections

Which mechanism raises which detection, what each one depends on, and what cloud
connectivity supplies. Load this **when detections you expected are missing** —
an absent detection class can be an absent mechanism. How to read a detection's
source from the object itself (and how much to trust it) is the
`evidence-ladder` skill's §4; this file is about the mechanisms behind it.

## Detection object

Different mechanisms create detections, and their data sources and dependencies are not interchangeable.

## Rule-based detections

Rule-based detections run on-box in real time, using rule logic maintained by ExtraHop threat research and delivered through content updates. They do not require cloud ML scoring to fire.

## ML-based detections

ML detections are based on selected metrics streamed or tokenized to ExtraHop cloud for behavioral scoring — not on raw packets or recordstore scans. Cloud ML returns detection objects to the deployment; it does not autonomously change customer configuration.

## Automatic Retrospective Detection

ARD operates on stored records. When new IOC or threat data is available, ExtraHop can scan the recordstore and surface detections for historical activity. ARD requires a populated recordstore.

## IDS detections

IDS detections are signature-based and additive to NDR behavioral detections. A signature match alone lacks full transaction context; use records and packets to validate or contextualize when needed.

## Tuning

Detection tuning adds environment-specific knowledge to reduce noise: trusted domains, vulnerability scanners, known benign participants, or rules that hide specific detections or participants. Use tuning to suppress known noise, not to hide unresolved risk.

`search_detections` does not return what a tuning rule hides. Reading the rules in force, and the entries they hide, is in `../../SKILL.md`, *Suppressed detections*; creating one is a governed write (`../../SKILL.md`, *Tuning rules are write-class and destructive*).

## Threat intelligence and briefings

Threat intelligence feeds and threat briefings are cloud-delivered in connected deployments. They provide guided starting points, related detections, targeted record queries, and affected-device context.

## What cloud connectivity supplies, and what losing it removes

Connected deployments draw ML scoring and threat intelligence (above), model / signature / fingerprint updates, new detection content and firmware updates from ExtraHop Cloud Services. Where the exact data-sharing boundary matters, verify it against the deployment's configured policy rather than asserting one.

**Air-gapped deployments sever that surface**: no cloud ML, no cloud threat intelligence, no fingerprint or model or signature updates unless an approved offline update path exists. Local packet analysis, rule-based detections, and locally stored records and packets keep working, subject to deployed components and licensing.

⚠️ **Connected self-managed Enterprise deployments still use Cloud Services.** Do not describe Enterprise as air-gapped unless the deployment explicitly lacks cloud connectivity — the two are independent, and assuming otherwise will make you report a capability as absent when it is present.

**So when a detection you expected is missing, ask which mechanism would have produced it** and whether that mechanism is present at all: no populated recordstore means no retrospective detections; no cloud connectivity means no ML detections and stale threat intelligence. Whether an IOC feed is loaded at all (`GET /threatcollections`) and the cloud-connectivity status are REST-only reads this app does not broker, so "no IOC match" and "no IOC feed loaded" cannot be told apart from here — say which you could not rule out, and ask the user to check the console if the verdict turns on it.
