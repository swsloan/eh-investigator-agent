# Detection Set Chat Output

A Detection Set is a compact chat block for one verdict over one detection or a
related group, plus a recommended action. Use it for actionable triage
conclusions. It is not an interactive app card; it is structured prose the user
can audit before any write is proposed.

## Template

```markdown
### Detection Set: <short title>

<One or two sentences describing what the detections represent.>

- **Verdict:** <False Positive | Benign True Positive | Malicious True Positive | Undetermined>
- **Confidence:** <Low | Medium | High>
- **AI disposition:** <false_positive | benign_true_positive | malicious_true_positive | indeterminate> (<proposed | verified | already set by a person>)
- **Recommended action:** <Close | Leave Open | Escalate to L2 | Create Investigation | Operator action in RevealX>
- **Missing evidence:** <Undetermined only — what would settle it, specifically enough to go and get: the record type and field, the host log, the window>
- **Detections:** #<full-id> <type>, #<full-id> <type>
- **Participants:**
  - Offender: <name or IP> (device/<OID> or ipaddr)
  - Victim: <name or IP> (device/<OID> or ipaddr)
- **Human outcome:** <existing human resolution or investigation assessment; flag disagreement with the AI read; omit when none>
- **Similar past detections:** #<full-id>, #<full-id> <omit when none>
- **Evidence:** <workspace evidence paths and the key fact each supports>
- **Open questions:** <omit if none>

**If Close:**
- Resolution: <no_action_taken | action_taken>
- Notes: <why close is justified; if action_taken, name the response action>

**If Create Investigation:**
- Suggested name: <concise investigation name>
- Risk / focus: <what to investigate first>
- Blast radius notes: <affected assets and scope>
```

**Undetermined** is a complete verdict, not a deferral: name the missing piece
and pair it with **Leave Open**. Use it in place of a benign or malicious verdict
the evidence does not support (`investigation-workflow.md` Step 5).

**Every verdict that makes an attribution or identification claim carries its
discriminators in a table, immediately after the verdict block and before any
prose.** One row per indicator: what was observed, its value, and why that value
discriminates this verdict from the leading alternative. A discriminator buried
in a paragraph or reachable only from an IOC appendix is not available to a
reader deciding whether to contain a host.

| Indicator | Observed value | Why it is diagnostic |
| --- | --- | --- |
| <field or fingerprint> | <exact value from tool output> | <what it rules out, not what it is> |

An IOC appendix may still ship as the machine-consumable export; it is never the
only place a load-bearing fact appears.

Formatting rules:

- Keep `Detections:` as a **single inline comma-separated list on one bullet**,
  not nested sub-bullets, so the IDs stay machine-readable for the proposals
  that follow. `Participants:` is the one block that uses sub-bullets.
- Always use the **full numeric API ID** (`id` from `search_detections` or
  `get_detection`) in `Detections:` and `Similar past detections`. Never
  abbreviate to the console's short display ID — proposals pass this value to
  the write directly.
- Render entity references as plain text with the identifier in parentheses,
  for example `web-prod-01 (device/12345)` or `10.140.0.7 (ipaddr)`.
- Omit fields that do not apply. Keep the synopsis and notes factual and
  grounded in tool results.
- If a human outcome exists, show it on **Human outcome** and flag any
  disagreement instead of overwriting it.

## Console Links

Load `console-links.md` when a verified console FQDN is available. Link final
Detection Set IDs to the detection detail page, device participants only when a
valid appliance UUID and discovery ID are also available, and a created
investigation only after the executed write returns its ID. The full ID stays in
the visible label — linking never abbreviates it, for example
`[#4294900101](https://<fqdn>/extrahop/#/detections/detail/4294900101) DCSync Activity`.
Keep bulk close lists and escalation queues unlinked (link only excluded
items). If the FQDN is unknown, leave identifiers as plain text. A correct
unlinked Detection Set is better than a fabricated link.

## Batch Close Summary

For a homogeneous safe-close group, present one batch summary and wait for the
user before proposing anything:

```markdown
### Close Batch: <short title>

<One or two sentences explaining why the batch is homogeneous.>

- **Verdict:** <False Positive | Benign True Positive> — **Confidence:** High
- **AI disposition:** <false_positive | benign_true_positive>
- **Resolution:** no_action_taken
- **Homogeneity:** <same type/shared participant/same benign explanation>
- **Sensors:** <single appliance_id, or the appliance_ids the batch spans>
- **Closing (<N>):** #<id>, #<id>, #<id>
- **Excluded (<N>):** #<id> - <why excluded>; #<id> - <why excluded>
- **Evidence:** <workspace evidence paths>
```

The `Closing (N)` line must **enumerate every full numeric ID inline**, and `N`
must equal the number listed. Do not abbreviate with a range, an ellipsis, or by
offloading the list to a file; there is no length cap. The count cross-checks
the enumeration, it does not replace it. After the user accepts, propose one
`update_detection` per listed ID (`triage-workflow.md` Step 6) — exactly the IDs
enumerated, nothing more.

## Escalation Queue

Malicious true positives and undetermined-but-suspicious detections go to L2 as
an **escalation queue** block, parallel to the Close Batch. Structure,
prioritization, grouping, and persistence are in `escalation.md`.

## Tuning Recommendations

When recurring benign history supports it, add a short tuning recommendation:

```markdown
**Tuning recommendation:** In RevealX, consider a tuning rule for
<detection type> scoped to <participant/scope>. Rationale: <why this is
recurring benign noise>. Supporting detections: #<id>, #<id>.
Previewed: <total_entries_hidden> log entries (control with offender Any:
<N>); <M> detection cards of these types in the same window. A rule created
through the API also hides existing detections; create it in the console for
forward-only suppression.
```

Frame tuning as an operator action. Propose `create_tuningrule` only when the
user asks for it, per **Tuning Rules** in `../SKILL.md`.

## After Approval

Present the Detection Set or batch summary, then wait for the user before
proposing any state change. Report each proposal's status as the
`<pending-actions>` block shows it; never describe a proposed change as done.
