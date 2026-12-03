# Aggregate device objects, including custom devices

Load this when a device object looks like it stands for **many hosts rather than one**, and when a figure you are about to report might include such an object.

**Do not gate that on `device_class: 'custom'`.** A user-defined custom device is the archetype, not the category: every off-cluster peer can be attributed to a single object carrying `device_class: "node"`, a **gateway** role and a null `ipaddr4`. The hazard is identical whatever the class says, and a check written against `custom` alone skips the case that actually bites. Everything below applies to any object that aggregates.

## What a custom device is

A **user-defined** device. Its traffic is matched by criteria — IP or CIDR, direction, peer IP, source and destination port ranges, VLAN — rather than discovered from the wire. It exists to give a single object to something the sensor cannot discover as one host: traffic outside the local network, a remote site, a cloud service, or several physical interfaces of one server aggregated so the server can be read as a whole.

Recognise one by any of these — no single field is decisive:

- **`device_class: 'custom'`** — conclusive when present, and absent on plenty of aggregates.
- A `~`-prefixed `discovery_id`, and a `default_name` of `"Custom <discovery_id>"`.
- **No `macaddr` and no `ipaddr4`** — consistent with an aggregate rather than a host, and the tell that travels furthest across classes.
- **A gateway, node or router role**, on a platform that collapses everything beyond a boundary into one object — container clusters and cloud environments do this routinely.
- **Implausibly many peers, protocols or roles for one host.** This is the behavioural tell, and it is the one to trust when the fields are ambiguous: if a single object talks to more addresses than any real host on the estate, it is standing for a population.

Otherwise it behaves like any other device: query it with `object_type: "device"` and its OID, and which metrics exist depends on what the sensor actually observed.

## Reading its metrics

**It is an aggregate you cannot break down by member device.** The platform's own wording: *"The metrics for a custom device are collected and displayed as if for a single device—you cannot view individual device metrics."* The members were never counted separately, so there is nothing to open.

This is the key difference from a **device group**, which aggregates metrics that were *already calculated per device* and does let you inspect any member (`list_devices_in_devicegroup`). A group is a view over devices; a custom device is a device in its own right.

**Its traffic is committed in addition to whatever discovered devices also carry it.** Custom devices *"increase the number of system objects to which metrics are committed."* So a total that mixes custom devices with discovered devices **double-counts**. Never sum across the two, and never compare a custom device's figure against a single host's — the comparison is an aggregate against a member.

## Seeing inside one

The **`custom_device`** metric category breaks the aggregate out by conversation, peer and address. Query it through `execute_metric_query` with `object_type: "device"` and the custom device's OID (confirm the stat names with `search_metric_catalog` first):

| Stat | Breaks out by |
|---|---|
| `conversation_bytes_in` / `_out` | address pair |
| `l7proto_conversation_bytes_in` / `_out` | L7 protocol, then address pair (nested) |
| `receiver_ipaddr_bytes_in` | receiving address |
| `sender_ipaddr_bytes_out` | sending address |
| `device_bytes` / `_in` / `_out` | peer device |
| `conversation_rtt`, `conversation_rto_in` / `_out`, `conversation_zwnd_in` / `_out` | address pair |
| `accepted`, `connected`, `closed` | address pair |

These are **keyed** values of mixed `vtype`; read `../keyed-metrics.md` before flattening any of them. Address-pair keys often carry a resolved `host1` / `host2`, which is the label to prefer over a bare IP.

Two caveats. These metrics depend on **remote-site collection being enabled**; and like any newly enabled metric they have **no history before the moment they were switched on**, so zeros in an earlier window mean "not collected," not "no traffic." Cross-check an established category such as `net:bytes` on the same object over the same window to tell the two apart.

## The same definition on several sensors

**Deploying one definition to N sensors creates N objects with N OIDs, and they will share a name because the definition is the same.** That is normal, not a duplicate — and a matching name is a property of how the definition was deployed, not evidence about the traffic.

This is the ordinary way to instrument something from more than one vantage point. A custom device for a remote site, defined on a sensor in each of two data centers, gives you each data center's traffic to that site — **complementary views, where the total is the sum.** The same two objects could equally sit on sensors fed overlapping traffic, where the sum double-counts. Nothing in the objects distinguishes those cases, and the criteria that might hint at it are not readable here.

So treat same-named custom devices on different sensors as **one logical thing observed from several places, with the relationship unresolved**: report each sensor's figure, say what an aggregate would mean under each reading, and ask. Never collapse them on the strength of the matching name. This is the same rule that applies to any cross-sensor match — see `../core/data-model.md`.

## Configuration is out of scope here

Creating and editing custom devices, and reading their criteria, is a configuration task with no excli tool (`GET /customdevices` is REST-only, and sensor-only at that). So you can see *that* a device is an aggregate, but not what it is an aggregate *of*. Say so, and ask the user or point them at the console's custom-device settings when the criteria matter.
