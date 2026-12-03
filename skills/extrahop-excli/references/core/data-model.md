# The data model

What ExtraHop observes, how it stores it, and how the pieces refer to each other. Read this before deciding what to pull. Query mechanics live in `querying.md`; which `./excli-interface` tool reaches each layer is in `../../SKILL.md`. (The `evidence-ladder` skill governs *how far* to climb these layers in a detection investigation; this file is about what each layer is.)

---

## One truth, three zoom levels

```
                 coarse / cheap / long retention
  METRICS      aggregated counters and timings      "how much, how fast, trending?"
               per object, per time bucket           weeks–months
  RECORDS      one row per transaction               "which exact requests? who, what, when?"
               (an HTTP req, a DNS lookup, …)        days–weeks
  PACKETS      the raw bytes on the wire             "prove it / decode the payload"
               (full PCAP)                           hours–days, storage-bound
                 fine / expensive / short retention
```

Retention figures are indicative only — they are deployment properties. Probe them (`../interfaces/known-defects.md`, *Retention*) rather than asserting them.

**Widen with metrics, narrow with records, confirm with packets.** Picking the wrong layer for a time span is the most common failure: it either buries you or times out.

Stored packets are never the source of metrics or records. The packetstore is an evidence and retrieval layer with its own feed, parallel to the sensor.

---

## Metrics

Counters and timing distributions rolled up per object, per time bucket. Every metric is a **(object_type, metric_category, stat_name)** triple.

- **`object_type`** — `device`, `device_group`, `application`, `capture` (all traffic the appliance sees), `vlan`, or `system` (appliance self-health, not traffic).
- **`metric_category`** — a protocol or area: `net`, `tcp`, `udp`, `http_server`, `dns_client`, `ssl_server`, `db_server`, `cifs_server`. Categories ending `_detail` break a base metric down by an inner dimension — peer IP, URI, method, error string.
- **`stat_name`** — the measure: `bytes`, `pkts`, `req`, `rsp`, `rsp_error`, `rtt`, `rto_in` / `rto_out`, `established`, `aborted`, `rsp_ttlb` (time to last byte), `tprocess` (server processing time).

The **metric catalog** lists valid combinations and each stat's type. Search it when you do not already know exact names. Custom metrics a trigger writes are in it too, with `origin: trigger` and category `custom` (scalar) or `custom_detail` (keyed); each appliance keeps its own catalog, so a name one appliance lists may be unknown to another.

**Good for:** how much, how many, how slow, over a long window, and how that compares to before — plus, via detail categories, which peers or URIs or errors dominate the number.

## Records

One structured row per observed transaction.

Type names carry a prefix: built-in types start with `~` (`~http`, `~dns_request`, `~dns_response`, `~ssl_open`, `~ssl_close`, `~db`, `~cifs`, `~ldap_request`, `~ldap_response`, `~kerberos_request`, `~kerberos_response`, `~rpc_request`, `~rpc_response`, `~wsman`, `~dhcp_request`, `~ntlm`, `~flow`). Cloud-delivered types start with `@`; custom types have no prefix. `_all` searches every type, which is rarely what you want.

**This list is illustrative, not the inventory.** Which types a deployment actually produces depends on the protocols on its wire and its record configuration — enumerate them for the entity and window in question rather than inferring from this list or from the protocol being present (`querying.md`).

Records carry the per-transaction detail metrics cannot. For `~http` that means `method`, `uri`, `host`, `statusCode`, `contentType`, `userAgent`, `rspFilename`, `query`, `reqBytes` / `rspBytes`, `processingTime`, `roundTripTime`, `ja4HTTP`, `isSQLi` / `isXSS`, plus client and server device references. Every type has its own field set — fetch one record of the type and inspect it rather than guessing.

**Devices on records are referenced by `discovery_id`**, in `client` / `server` for client-server protocols and in `sender` / `receiver` for the rest (`~flow`, `~icmp`).

**Good for:** the exact transactions — which URIs, which DNS names, which certificates, which queries, which failed logins — for known endpoints in a narrow window. Records are the bridge from a metric spike or a detection down to individual evidence.

**Not for:** sweeping across weeks. That is what metrics are for.

## Packets

The actual bytes, retrievable as PCAP — or PCAPNG, which can embed stored TLS decryption secrets when available. Ground truth for deep decode, extracting a transferred file, or proving exactly what was exchanged.

Retrieval is scoped by a time window and a BPF, with byte and duration caps; windows and filters are in `../querying/packets.md`.

**Good for:** one specific flow in one specific few seconds. Never for browsing.

---

## The analyst layer

Not new data — ways the platform surfaces and organizes the three layers.

| Feature | What it is | Role in an investigation |
|---|---|---|
| **Device** | An entity discovered on the network, tracked over time, with a role, criticality, and analysis level | The *noun*. Almost everything pivots around "which device" |
| **Detection** | A finding the platform raised, with title, category, MITRE mapping, participants and properties | The usual *starting point* — what, where, roughly when |
| **Investigation** | A container grouping related detections, with owner, status and assessment | Where conclusions are *recorded* and detections become one incident |
| **Device group** | A named set of devices — built-in by role or protocol, or user-defined; **static** (fixed membership) or **dynamic** (membership from criteria, re-evaluated over time) | Query a whole tier at once; scope a hunt |
| **Custom device** | A **user-defined device** whose traffic is matched by criteria (IP/CIDR, direction, peer, ports, VLAN) rather than discovered. `device_class: 'custom'`, a `~`-prefixed `discovery_id`, and no `macaddr` or `ipaddr4` | Track something the sensor cannot discover as one host — a remote site, a cloud service, or several interfaces of one server |
| **Tag** | A user-defined label on devices | Carve out asset scopes that role and criticality do not capture |

Device groups and tags are organizational overlays. They hold no traffic data of their own — they point at devices whose metrics and records you then query.

**Most device groups in practice are dynamic**, which matters for reproducibility: the same group can hold different members at different times, so a figure quoted for a dynamic group is only meaningful alongside when it was taken. Record when you read a group's membership (`list_devices_in_devicegroup`) alongside any figure you quote for it.

**A custom device is a device in its own right, not a view over others** — and that changes how its numbers may be used. It aggregates traffic matching criteria into one object, so there are no per-member metrics to open, and its traffic is committed **in addition** to whatever discovered devices also carry it. Two consequences worth knowing before you read one: a total mixing custom devices with discovered devices **double-counts**, and the same definition deployed to several sensors produces several objects sharing a name, which is normal rather than a duplicate.

If a device object looks like it stands for many hosts rather than one — `device_class: 'custom'`, but equally a gateway or node role, a null `ipaddr4`/`macaddr`, or more peers than any single host plausibly has — read `../architecture/custom-devices.md`. It covers recognition across classes, the aggregation rules, the `custom_device` metric category for seeing inside one, and the same-name-across-sensors case. **Do not gate that read on `device_class` alone**: the class is conclusive when it says `custom` and silent on every other aggregate.

### Devices

- **Identity:** `id` (the OID), `discovery_id` / `extrahop_id`, `ipaddr4` / `ipaddr6`, `macaddr`, `display_name`, `dns_name`, `default_name`.
- **Classification:** `role` (`db_server`, `domain_controller`, `nat_gateway`, `web_proxy`, `dns_server`, `firewall`, `load_balancer`, `pc`, …) and `auto_role` — what was inferred versus what a user overrode. **`device_class` is separate and answers a different question:** `role` is what the device *does*, `device_class` is what the object *is* — `node` (a discovered host), `remote` (an IP found by Remote L3 discovery), `gateway`, `vpn_client` (a remote-access client, named `VPN Client <ip>`), or `custom` (a user-defined aggregate, below). Check it before comparing two devices at all; a `custom` aggregate and a single host are not comparable figures. It is not identity-stable across sensors — use `is_l3` for that.
- **Importance:** `critical` (boolean), `custom_criticality`, `on_watchlist`. Note the asymmetry: device *search* filters on `is_critical`, while the returned object exposes `critical`.
- **Depth:** `analysis` / `analysis_level`. Advanced Analysis devices get the full metric set and the richest detections; Standard devices get less. Criticality drives promotion.
- **Context:** `vendor`, `model`, software/OS, `vlanid`, cloud fields, `discover_time`, and `activity` — which protocol activities it participates in.

**Role and criticality come first** because they say what a device *should* be doing. Plaintext credentials sent by a PC to a proxy is a different finding from the same credentials received by a database server. A spike on a critical domain controller outranks the same spike on an unknown workstation.

A known OID should be fetched directly rather than searched — search returns a paginated summary, `get_device` returns the full object.

### Detections

Sources: behavioral analytics and machine learning, an integrated IDS signature engine (Emerging Threats `ET …` / `ETPRO …` titles), retrospective detection against the recordstore, and hardening checks (configuration hygiene such as plaintext credentials).

Fields that drive the work:

- **`type`** — the machine key (`database_transaction_failures`, `external_exec_file_download`, `ids_attempted_admin`). Look up its type metadata for display name, MITRE technique IDs, categories, and the typed property definitions the activity entries will carry.
- **`categories`** — `sec.*` or `perf.*` (below).
- **`title`** / **`description`** — the description often embeds the key evidence in prose and a console deep-link. Read it; it is not filler.
- **`mitre_tactics`** / **`mitre_techniques`** — ATT&CK mapping.
- **`participants`** — each has `object_type` `device` (carrying `object_id`, the OID) or `ipaddr` (carrying `object_value`, often with `external: true`), plus a `role` of `offender` or `victim`. ⚠️ **On this CLI `get_detection` and `search_detections` omit `participants`**; recover them per observation from `search_detectionlogs` (`../interfaces/known-defects.md`).
- **`properties`** — typed, detection-specific evidence. Also omitted by this CLI, and only partly recoverable from detection logs.
- **Workflow:** `status` (`new`, `in_progress`, `acknowledged`, `closed`), `assignee`, `resolution`, `start_time` / `end_time`, `risk_score`.

**Detection activity** — the detection-log rows from `search_detectionlogs` (`{"eql": "detectionId = <id>"}`, windowed back to the detection's start) — is the timeline of individual observed events behind the aggregated detection, each with its own participants. One detection can sit on top of thousands of activity entries. Use it to see the *sequence* — a slow burn over hours reads very differently from a single burst.

**Categories split the world into two investigation modes:**

- `sec` / `sec.*` — security. Subtypes include `sec.attack`, `sec.lateral`, `sec.exfil`, `sec.command` (command and control — there is no `sec.c2`), `sec.ids`, `sec.hardening`, `sec.caution`. Read the live set off `get_detectiontypemetadata` rather than this list.
- `perf` / `perf.*` — IT operations. Subtypes include `perf.db`, `perf.web`, `perf.network`, `perf.storage`, `perf.auth`.

The same data and the same pivots serve both. The labels overlap in practice — a `perf` database-errors detection can carry a Brute Force ATT&CK mapping. Read the evidence, not the label.

`offender` and `victim` are descriptive, not verdicts. In a `perf` detection the client hammering a database is the "offender."

### Investigations

Fields: `name`, `event_ids` (the detections it contains), `assignee`, `status` (`open` / `in_progress` / `closed`), `assessment` (`malicious_true_positive`, `benign_true_positive`, `false_positive`, `undecided`), and `notes`. Creating or changing one is a write: propose it with `./propose-action`. Whether investigations can be read back or searched from here depends on the build (`connect.md`, section 2).

The ExtraHop `assessment` vocabulary is the platform's, not this app's verdict: the verdict in `evidence/verdict.json` uses the five dispositions defined in the `evidence-ladder` skill. Map between them when proposing an investigation update; do not substitute one for the other.

This is the *output* of an investigation — once several detections form one story, tie them together so the conclusion and evidence trail survive the session.

---

## Identity: the thing that trips everyone up

A device is referred to by **three different identifiers**, and correlating across data types means translating between them.

| Identifier | Shape | Used by |
|---|---|---|
| **OID** (device id) | integer, e.g. `4294967301` | Metric queries, device lookups. **Local to an appliance** — one host discovered by N sensors has N distinct OIDs |
| **discovery_id** / **extrahop_id** | usually a 16-hex string, e.g. `00aabbccdd010000` — but Kubernetes workloads carry `k8s-<32 hex>`, so do not validate on the shape | Records, in `client` / `server` / `sender` / `receiver`. This is the key for pulling a device's records; whether one is comparable across sensors is not documented, so do not build a cross-sensor join on it |
| **IP address** | dotted quad or v6 | Humans, `ipaddr` detection participants, `.ipaddr` record filters, BPFs. Correlates across sensors, but **only exists on L3 records** — an L2 device may carry no `ipaddr4` at all |
| **flowId** | 16-hex string, e.g. `1122334455667788` | Records only — identifies the **TCP/UDP connection** a record belongs to. Essentially a hash of the 5-tuple, so it does *not* distinguish the two directions of a conversation, nor separate connections that reuse a 5-tuple |

The standard translations:

- **Detection participant → device.** `object_id` is the OID for `object_type: device`; `object_value` is the IP for `object_type: ipaddr`.
- **OID → full device.** Look it up; the result carries `discovery_id` and the IPs.
- **Device → its records.** Filter on `client` / `server` (or `sender` / `receiver`) using the **discovery_id**, or on `.ipaddr` using an IP.
- **Device → its metrics.** Use the OID as the query object.
- **Identity *over time*.** "Has this IP stayed on the same machine?" and "what has this host been called?" are answered on the appliance by the device's IP-address and DNS-name history (`GET /devices/{id}/ipaddrs`, `/dnsnames`) — REST-only, not reachable from here. The fallback is records (`~dhcp_*` leases, `~dns_response` answers, `~flow` endpoints over time), which is costlier and bounded by record retention; say that the device history itself was not consulted.
- **Transaction → its connection.** Filter records on `flowId` to pull the `~flow` record(s) for the connection a transaction rode on — that is where the endpoints and ports live. It is a one-to-many relationship: a single connection can carry hundreds of thousands of transactions, and a busy SMB or NFS mount routinely does. Useful as a cheap prefilter for "did two sensors see this connection", but **not proof** on its own — a shared `flowId` can also be 5-tuple reuse, so require a matching `first` (the connection start) before calling it the same connection instance.
- **Record → packets. Take the window from a *transaction*, the endpoints from the *flow*** (join them on `flowId`); details in `../querying/packets.md`. See `../architecture/records.md` under *Reading flow records*.
- **Across sensors → match on the underlying attribute, within the same `is_l3`.** A host discovered by several sensors has a *separate device record* on each with its own OID, and **two standard sensors never share a device OID** — so an OID comparison between them always fails, and it fails silently, reading as "unrelated" rather than as a failed join.
  - For **L2 devices, match on the MAC**; for **L3 devices, match on the IP**. Match on the observable attribute itself rather than on an internal identifier.
  - **An IP match is weaker than a MAC match**: overlapping private address space on different segments can put the same IP on two genuinely different hosts. Where both records carry a MAC, prefer it.
  - **A match tells you it is the same system, not why it appears twice** — same traffic or different vantage points; never let a successful match imply duplication. Check `is_l3` first and read *One device, several vantage points* and *How feed design governs what the data can mean*, below.

**The dedicated-IDS exception.** A dedicated IDS sensor keeps no device table of its own (`metric_analysis: false`), so it cannot mint device OIDs. Its detections' participants are resolved instead to the device records of the **standard sensor it is paired with**. Two consequences:

- An IDS detection and a detection from its paired sensor **can** share a device OID, because both reference the same underlying record. This is the one case where cross-sensor OID matching legitimately works — it is not two sensors agreeing, it is one device table being referenced twice.
- That makes the **IDS-to-sensor pairing observable from a console**: check which sensor's namespace the IDS's participant OIDs decompose into (`oid >> 32`). They resolve to exactly one sensor, and that is the pairing. The appliance inventory does not expose this, so it is the only way to see it from here.

Do not generalize the exception. Between standard sensors the rule holds without qualification: different OIDs, so match on the MAC (or the IP for L3 records) at the same layer.

---

## One device, several vantage points

When several sensors discover the same host, you do not get one device with one description. You get **one device record per sensor**, and they can disagree about basic facts:

- **Metric totals can differ by orders of magnitude** — one sensor may account for nearly all of a host's traffic while another shows a sliver of it.
- **`role`, `display_name` and `device_class` can differ.** The same address can be classified as a gateway by one sensor and an application server by another; locality and Remote-L3 settings are per-sensor, so `device_class` legitimately varies too.

**Before reading anything into a difference, confirm the two records are the same kind of object.** A differing `is_l3` is not a conflict — it means one record is an **L2 parent** (MAC-keyed, counting every frame across that MAC, including broadcast and the traffic of every IP behind a gateway) and the other an **L3 child** (IP-keyed, counting only that address's own conversations). Those measure different things by design, so a large gap between them says nothing about either sensor. Pair them with `parent_id` and compare L2-to-L2 or L3-to-L3. A sensor is in one discovery mode deployment-wide, so an L2-mode sensor holds no L3 record at all and the only valid comparison against an L3-mode sensor is parent-to-parent. See `../architecture/device-discovery.md`.

Once you are comparing like with like, a remaining difference is real. Neither record is wrong and neither is authoritative: each is a truthful report of *what that sensor's feed carried*. So "the device's role" and "the device's traffic" are **per-sensor claims, not facts about the host** — and the most common serious error here is quietly adopting one sensor's answer as the host's answer. The second most common is reading an object-type difference as a feed difference.

**The procedure:**

1. Search by **MAC**, or by IP where the records are L3 — never by OID, which never matches across sensors. Expect more than one row.
2. Group the rows by `node_id`. Sensor *names* come from the console's sensor map, which is REST-only here — report the `node_id`, or ask the user which sensor it is.
3. **Check `is_l3` across the rows before comparing any figure.** If it differs, you have a parent and a child, not two views of one object — use `parent_id` to align them, or compare only the rows at the same layer.
4. Report **per-sensor** values, naming the sensor beside each.
5. If a single figure is genuinely required, say which sensor it came from and why that vantage point is the right one for the question.

**Do not silently pick one, sum them, or drop one.** Summing assumes the feeds are disjoint; picking the largest assumes one feed is complete. The API cannot tell you which is true — see the next section.

---

## How feed design governs what the data can mean

A sensor analyzes only the traffic its **feed** delivers — a TAP, a SPAN session, or a packet broker. Coverage is a property of that feed, not of the sensor and not of the network. This is the single idea behind most multi-sensor confusion, and it decides how results may be combined:

- **Overlapping feeds** → two sensors observe the same packets. Their derived devices, metrics and detections are *restatements of one event*, so adding them double-counts.
- **Disjoint feeds** → the same host appears on both, but each holds only part of its traffic. Neither is the whole picture, and reporting either alone understates it.

Brokers make this harder in two specific ways. They can **filter** — deliberately sending one subset of traffic to analysis and another to storage — and they can **buffer**, shifting when packets arrive relative to when they crossed the wire.

The consequences worth holding onto:

- **Near-simultaneous observations across sensors are a hint that feeds overlap, not proof.** Independent events can coincide, and a buffered path can separate observations of one event.
- **Absence of overlap is not proof feeds are disjoint.** It may only mean nothing detectable crossed both.
- **Identical values do not prove overlap and differing values do not prove disjointness.** Filtering alone can produce either.

Because none of this is expressible through the API, **feed design is an operator fact: ask about it, or test it, and scope conclusions to what you actually know.** Do not infer a feed topology and then reason on top of the inference as though it were established.

---

## Deployment shape

Components, and their historical names — which survive as model prefixes in inventories and old diagrams:

| Current term | Historical | Prefix | Does |
|---|---|---|---|
| Packet Sensor | Discover Appliance | EDA | Passive packet analysis; derives metrics and records in memory |
| Packetstore | Trace Appliance | ETA | Raw packet capture and retrieval |
| Recordstore | Explore Appliance | EXA | Faceted search over transaction records |
| Console | Command Appliance | ECA | Federation and management; does **not** process packets |
| Flow Sensor | Flow Collector | EFC | NetFlow/sFlow/IPFIX or cloud flow logs |

All-in-One and multifunction sensors are Packet Sensor variants. RevealX 360 and RevealX Enterprise are deployment tracks, not components — a hosting and operations distinction, not a different analysis engine.

**Flow-derived data is not wire data, and results drawn from it read differently.** A Flow Sensor ingests telemetry — NetFlow, sFlow, IPFIX, or cloud flow logs — rather than packets, so it yields basic L2–L4 metrics and flow records without the L7 reconstruction, timing precision, payload-derived fields or protocol-analyzer depth a Packet Sensor produces. It is complementary visibility where packet access is unavailable, not an equivalent source. Say which kind of sensor a figure came from when both are in a deployment. Use current names in new output; understand the old ones when reading input.

Connected Enterprise still uses ExtraHop Cloud Services; only air-gapped deployments lose cloud-fed capabilities such as ML.

---

## Pitfalls

- **Device-level protocol metrics need a `_server` / `_client` suffix, and a bare category does not imply a bare stat** (`tcp:bytes` does not exist) — see `querying.md`, *Metrics*.
- **Know what an aggregate is summing.** A device's `tcp` or `net` metrics total *every* peer it talked to — LAN, CDN and internet together — and a capture metric totals every device the sensor sees. Neither can show what one destination was doing, however convincing the resulting line looks. When the claim is specific, use a `_detail` category broken out by peer, or filter records. Nothing in the response tells you this happened.
- **A scary detection is a hypothesis.** A "New External Executable File Transfer" resolved, once the HTTP record showed the filename and user agent, to a Windows Defender definition update.
- **The same identifier across layers is signal.** If a victim device's top metric peer is also the offender IP on its detection, that corroboration outweighs either alone.
- **Missing L7 metrics on a TLS-heavy device means encryption, not idleness.** Verify decryption before concluding from absence.
