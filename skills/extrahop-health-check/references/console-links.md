# Health Check Console Links

Turn a finding into a launchpad: link each identifier to its exact page in the
RevealX console, at the assessment window, so the reader jumps from the
conclusion straight to the evidence. Construct links only from verified
metadata.

Everything here needs a console **FQDN**, and for device pages a **32-hex
appliance UUID**. Get them once per session and reuse them.

## Acquiring the FQDN

Call `./excli-interface get_appliance_metadata -json '{}'` once, save the
output under `evidence/`, and reuse it for the session.

| Field | Holds | Use for |
| --- | --- | --- |
| `display_host` | The console FQDN | **FQDN**, primary source |
| `external_hostname` | The FQDN when set; often null | **FQDN**, fallback |
| `hostname` | A 32-hex appliance UUID on RevealX 360; an FQDN or short name on self-managed | **UUID on 360 only**; never an FQDN source |
| `mgmt_ipaddr` | Management IP | Never use for URLs |

In order:

1. Read `display_host`, falling back to `external_hostname`.
2. Parse an FQDN out of a console URL the user pasted in this conversation
   (`https://<fqdn>/extrahop/#/...`).
3. Reuse an FQDN the user confirmed earlier in this environment.
4. **No FQDN, no links.** Emit plain backticked identifiers.

**Validate what you get.** `display_host` is not guaranteed to be a resolvable
FQDN: a self-managed console can return a bare, dotless short name with
`external_hostname: null`. If the value has no dots, treat it as unusable and
fall through to step 2 or 3.

**A dotted name can still be one the reader cannot reach.** A console can
report an internal name (such as `eca.example.lab`) while people reach it at a
different public FQDN. The broker hides the host it connects to, so the agent
cannot compare them: state the FQDN the links use, and ask the user to confirm
it the first time you link to that console.

## Acquiring the appliance UUID (device pages only)

Device overview and protocol URLs need a 32-hex appliance UUID inside the
`<appliance_uuid>.<discovery_id>` composite. Detection, investigation and
device-group URLs do **not**; they need only the FQDN.

- **RevealX 360:** `hostname` from `get_appliance_metadata` *is* the appliance
  UUID.
- **Self-managed:** `hostname` is an FQDN or short name, never the UUID.
  Upstream reads each sensor's `appliance_uuid` from `GET /networks`, which
  `./excli-interface` does not wrap. The remaining source is a device URL the
  appliance itself emitted (one the user pasted, or one embedded in a
  detection's description) of the form `/metrics/devices/<32hex>.<16hex>/`;
  the 32-hex prefix is the UUID. Match it to the device's sensor.

**The 32-hex check is the discriminator.** Use a candidate only if it is
exactly 32 hexadecimal characters. `console.example.com` and a bare short name
are hostnames, not UUIDs.

If no valid UUID is available, **skip the device-level link** and keep the
identifier plain. Detection, investigation and device-group links still work.
Never derail a health check to chase a UUID.

## Never fabricate

- **Never invent an FQDN, a UUID or a discovery id.** A plausible domain such as
  `acme.extrahop.com` can land on another customer's tenant.
- **Never substitute `mgmt_ipaddr`, or a non-32-hex `hostname`,** for either
  value.

**A correct unlinked report beats a fabricated link.**

## URL Syntax

Base is always `https://<fqdn>/extrahop/#/`.

| Target | Path |
| --- | --- |
| Detection detail | `detections/detail/<detection_id>` |
| Investigation | `detections/investigations/<investigation_id>` |
| Device overview | `metrics/devices/<appliance_uuid>.<discovery_id>/overview/` |
| Device protocol page | `metrics/devices/<appliance_uuid>.<discovery_id>/<protocol-slug>` |
| Device group | `metrics/devicegroups/<group_id>/<protocol-slug>` |

- `detection_id`: the **full numeric API id** from `search_detections` /
  `get_detection`, not the abbreviated short id the console displays.
- `discovery_id`: 16 hex characters, returned by `get_device` as
  `discovery_id` or `extrahop_id`; both carry the same value.
- `group_id`: the integer `id` from `search_devicegroups`.

### Time parameters

Append to device and device-group URLs. Two forms.

**Relative** (default; window ends now). `from` counts `interval_type` units
back:

| Window | `from` | `interval_type` |
| --- | --- | --- |
| Last 30 minutes | `30` | `MIN` |
| Last 1 hour | `1` | `HR` |
| Last 6 hours | `6` | `HR` |
| Last 24 hours | `1` | `DAY` |
| Last 7 days | `1` | `WK` |
| Last 30 days | `30` | `DAY` |

```text
?from=1&interval_type=DAY&until=0
```

**Absolute**: epoch **seconds** (10 digits), no `interval_type`:

```text
?from=1779260400&until=1779951599
```

Console URLs use seconds even though ExtraHop API calls use milliseconds.
Prefer relative; switch to absolute when the report header names a fixed
window, when a scheduled run may be opened long after the relative window has
drifted off the data, or for a post-incident review pinned to an outage.

**Match the URL window to the analysis window.** A report on "last 1 hour"
linked to a 7-day URL shows the reader different data than the report
described. Use one window across every link in a report. Time params are
required on health links and optional on detection links (a detection already
pins the reader to its moment).

### Protocol slugs

The slug is the metric category with underscores replaced by hyphens. TCP and
network are the exceptions.

| Finding is about | Metric category | Slug |
| --- | --- | --- |
| HTTP / web tier | `http_server` / `http_client` | `http-server` / `http-client` |
| DNS server | `dns_server` | `dns-server` |
| DNS client / recursive | `dns_client` | `dns-client` |
| SMB / CIFS | `cifs_server` | `cifs-server` |
| LDAP | `ldap_server` | `ldap-server` |
| Kerberos KDC | `kerberos_server` | `kerberos-server` |
| Database | `db_server` | `db-server` |
| SSL / TLS | `ssl_server` | `ssl-server` |
| Retransmissions, RTO, stalls, zero windows, RTT, setup time | `tcp` | `tcp` |
| Throughput, packet/byte volume, internal vs external | `net` | `network` |
| Mixed, unspecified, or overall device health | none | `overview` |

**Default to `overview`** whenever the finding isn't about one specific
protocol: mixed findings, overall health, and any "investigate this device"
action. **Client vs server:** match the device's role in the finding (a DC
flagged on Kerberos failures is `kerberos-server`; a workstation with slow
resolution is `dns-client`); when unclear, use the side the verdict came from.
**Two protocols in one finding:** link `overview` rather than picking one.

## Formatting

Wrap the backticked identifier in the link; the backticks carry the identifier
typography.

- Right: `` [`web-app-01`](https://…) ``
- Wrong: `` `[web-app-01](https://…)` `` renders as literal text in a code span.
- Wrong: `[web-app-01](https://…)` loses the typography.

Detection and investigation ids are linked bare: `[#412316860001](https://…)`.

Link the **first occurrence** of each identifier. Repeats stay plain, except in
skim-point sections (**What to do**, **Drill in further**), where a re-link is
worth it because the reader may not have read the body.

## Worked example

```markdown
- **Degraded (new)** — *SMB server.* [`smb-server-01`](https://revealx.example.com/extrahop/#/metrics/devices/a1b2c3d4e5f60718293a4b5c6d7e8f90.0a1b2c3d4e5f0000/cifs-server?from=1&interval_type=WK&until=0) is rejecting 8% of SMB requests with STATUS_ACCESS_DENIED, sustained across the window.
```

## Safeguards

- **Link identifiers, not values.** Devices, groups, detections,
  investigations, applications; never metric names or threshold numbers.
- **Don't substitute links for explanation.** Every finding must read correctly
  unlinked.
- **Skip links** in YAML footers, stale-data refusals (the console cannot show
  data that does not exist), quick-look replies, tagging summaries, and bulk id
  lists.
- Do not chase missing link metadata at the expense of the health assessment.
