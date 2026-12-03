# Device Discovery

How the sensor turns traffic into device objects — and therefore what a device
record can and cannot be compared against. Load this **before comparing device
records across sensors**, when a device's metrics look absent, or when one host
resolves to more than one device object. (Conceptual background on discovery
modes is also in the `extrahop-architecture` skill; this file is the part that
changes how a query result must be read.)

## Discovery model

A sensor is configured for **either L2 discovery (the default) or L3 discovery** — this is a sensor-wide setting, not a per-range one. **Remote** discovery (below) is the separate, additional mode that is scoped to configured IP/CIDR ranges. Once discovered, a device collects metrics according to its analysis level (below).

Because the mode is sensor-wide, **two sensors in one deployment can produce structurally different inventories**, and an L2-mode sensor holds no L3 record for any IP. The mode is inferable from a sensor's device mix: L3 children alongside `l2_exempt` L2 parents means L3 mode; only L2 devices with no `parent_id` means L2 mode. Establish this before comparing device records across sensors.

## L2 discovery

L2 discovery creates a device entry for each local MAC address observed on the wire. IP addresses map to the MAC, so metrics stay with the device as IP addresses change.

Remote IPs outside monitored broadcast domains may aggregate at the incoming router. DHCP relay can preserve remote IP-to-MAC continuity; without it, Remote L3 discovery is usually needed.

## L3 discovery

L3 discovery creates linked entries for each local device:

- an L2 parent with MAC address;
- an L3 child with IP addresses and MAC address.

Proxy ARP can create an L3 device for each IP the router answers for and can unintentionally discover remote devices. L2 metrics that cannot map to a specific L3 child, such as broadcast traffic, stay with the L2 parent.

## Remote L3 discovery

An IP observed without associated ARP/NDP is remote. Remote devices are not discovered by default. Administrators can configure remote IP ranges; ExtraHop then creates one device entry per observed IP in those ranges. Remote devices have no L2 parent.

## VPN discovery

VPN discovery correlates private RFC1918 addresses assigned to VPN clients with their public external IPs. It requires a manually configured VPN gateway; it is not on by default.

## Analysis levels

Discovered devices are slotted into an analysis level by analysis priority rules and sensor capacity:

- Advanced: full L7 metrics.
- Standard: L4 and summary metrics only.
- Discovery: no metrics of its own.

Each sensor model has fixed Advanced and Standard capacity, and devices beyond capacity always fall into Discovery. Records are unaffected by analysis level — so a device with records and no L7 metrics may simply be a Standard or Discovery device, not a quiet one.

## Locality

Internal vs external is configured per deployment; the default classes RFC1918 space as internal. The locality definitions themselves are a REST-only read (`GET /networklocalities`) that this app does not broker — so you cannot read *why* an address was classed external. Records carry the result (`senderIsExternal` / `receiverIsExternal` on `~flow`, and similar per type); report those flags as the deployment's classification, and say the definitions were not inspected when a verdict turns on them.

## Software fingerprinting

ExtraHop passively matches observed network fields — HTTP Server headers, X.509 certificate subjects, DHCP vendors — against a curated fingerprint database. It never actively probes devices. Fingerprint updates are cloud-delivered where ExtraHop Cloud Services are available.

## Deduplication

ExtraHop removes duplicate L2 and L3 frames/packets by default during metric collection and aggregation.

L2 deduplication removes identical Ethernet frames when the header and payload match, the duplicate is the immediately previous packet, and it arrives within 1 ms.

L3 deduplication removes duplicate TCP or UDP IPv4 packets on the same flow when packet identity, direction, length, IP ID, timing, and relevant checksums match. It does not apply to IPv6.

**Dedup is metric-path only.** It corrects mirroring and broker duplicates for metrics and analysis; it does not filter what the packetstore stores, so a retrieved pcap can carry every frame more than once. See `packets-and-packetstore.md`.
