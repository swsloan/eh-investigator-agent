# Security Triage Console Links

Use exact RevealX deep links to turn a Detection Set into an analyst launchpad:
each identifier links to its page in the console, so the reader jumps from the
conclusion to the evidence. Construct links only from verified metadata and keep
the conclusion readable without clicking them.

## Acquiring The FQDN

Call `get_appliance_metadata` through `./excli-interface` once and cache the
result.

| Field | Holds | Use for |
| --- | --- | --- |
| `display_host` | the console FQDN | **FQDN** — primary source |
| `external_hostname` | the FQDN when set; often null | **FQDN** — fallback |
| `hostname` | a 32-hex appliance UUID on RevealX 360; an FQDN or short name on self-managed | **UUID on 360 only**; never an FQDN source |
| `mgmt_ipaddr` | management IP | never use for URLs |

In order:

1. Read `display_host`, falling back to `external_hostname`.
2. Parse an FQDN out of a console URL the user pasted in this conversation
   (`https://<fqdn>/extrahop/#/...`).
3. Reuse an FQDN the user confirmed earlier in this conversation.
4. **No FQDN → no links.** Emit plain identifiers.

**Validate what you get.** A self-managed console can return a bare, dotless
short name with `external_hostname: null`; a value with no dots is unusable, so
fall through to step 2 or 3. **A dotted name can still be unreachable** for the
reader — a console can report an internal name while people reach it at a
different FQDN. The host this app connects to is not visible to the agent, so
state the FQDN the links use and ask the user to confirm it the first time you
link to a console.

## Acquiring The Appliance UUID (device pages only)

Device URLs need a 32-hex appliance UUID in the
`<appliance_uuid>.<discovery_id>` composite. Detection and investigation URLs do
**not** — they need only the FQDN.

- **RevealX 360:** `hostname` from `get_appliance_metadata` is the UUID.
- **Self-managed:** `hostname` is never the UUID. Use a device URL the appliance
  itself emitted — one the user pasted, or one embedded in a detection's own
  description — of the form `/metrics/devices/<32hex>.<16hex>/`; the 32-hex
  prefix is the UUID. (The upstream sensor-list lookup is REST-only and not
  available in this app.)

**The 32-hex check is the discriminator.** Use a candidate only if it is exactly
32 hexadecimal characters. If none is available, skip device links and keep the
identifier as plain text; detection and investigation links still work. Never
derail an investigation to chase a UUID.

## Never Fabricate

- Never invent an FQDN, UUID, discovery ID, detection ID, or investigation ID —
  a plausible domain can land on another customer's tenant.
- Never substitute `mgmt_ipaddr` or a non-32-hex `hostname` for either value.
- Never use an abbreviated console display ID.

**A correct unlinked Detection Set beats a fabricated link.**

## URL Forms

Base is always `https://<fqdn>/extrahop/#/`.

| Target | Path |
| --- | --- |
| Detection detail | `detections/detail/<detection_id>` |
| Investigation | `detections/investigations/<investigation_id>` |
| Device overview | `metrics/devices/<appliance_uuid>.<discovery_id>/overview/` |
| Device protocol page | `metrics/devices/<appliance_uuid>.<discovery_id>/<protocol-slug>` |

- `detection_id` — the full numeric API ID from `search_detections` /
  `get_detection`.
- `discovery_id` — 16 hex characters, `discovery_id` or `extrahop_id` from
  `get_device` (both carry the same value).
- `investigation_id` — only from an executed `create_investigation`, or an
  existing case read with `search_investigations` / `get_investigation`.

**Time parameters** are optional on detection links — a detection already pins
the reader to the moment. On a device link, scope to the detection's window
only when that adds something: relative `?from=1&interval_type=DAY&until=0`, or
absolute epoch **seconds** (`?from=<10 digits>&until=<10 digits>`, no
`interval_type`). Use one window across every link in a response. The full
relative-window table and protocol-slug table are in the health-check skill's
`../../extrahop-health-check/references/console-links.md`; default the slug to
`overview` unless the finding is about one protocol, and match the device's
client/server role in the finding.

## Formatting And Placement

Wrap a backticked name in the link — `` [`web-app-01`](https://…) `` — not the
other way round. Detection and investigation IDs are linked bare, with the full
ID kept as the label: `[#4294900101](https://…)`.

- Link detection IDs on a final Detection Set.
- Link offender/victim devices when every required component is available;
  IP-only participants with no device OID stay plain.
- Link a newly created investigation only after the write executed and returned
  its ID.
- Link similar historical detections when they materially support the verdict.
- Keep bulk `Closing (N)` lists plain; link excluded items individually.
- Keep internal escalation queues plain.

Link the first occurrence per Detection Set. Never substitute a link for the
evidence path, verdict rationale, or exact ID list: every finding must read
correctly unlinked.
