# Packets and Packetstore

Feed design, packetstore coverage, the empirical availability probe, what an
empty or failed packet result can mean, and why a retrieved pcap can hold every
frame more than once. Load this **before asserting anything about whether
packets are available** — including that they are *not* — before concluding
anything from an empty or failed `download_pcap`, and **before counting
anything out of a pcap you did retrieve**. How to call `download_pcap` (where
files land, the evidence directory) is in `../../SKILL.md`, *PCAP Downloads*;
how to bound the search is `../querying/packets.md`.

## Packetstore architecture

The packetstore receives its own feed, usually parallel to a packet sensor from the same TAP or broker environment — it is not downstream of the packet sensor. Parallel feeds allow broker-level filtering, where one traffic subset goes to analysis and another to storage.

**So packetstore coverage need not match any sensor's coverage**, and need not be complete relative to the sensors it serves. A sensor can hold metrics and records for traffic the packetstore has no packets for — a filtered feed, a different feed, or simply a shorter packet retention window (packets are the shortest-lived layer and are FIFO). Treat sensor-data-without-packets as an **expected condition to report**, not an inconsistency to explain away or a fault to chase.

## Which packetstore serves which sensor

Conventionally a packetstore is paired with a particular sensor, and that pairing determines whether a pcap pivot can succeed. **It is not determinable through this app.** The only API routes to it are REST reads (`GET /appliances` asked of a sensor with that sensor's own key), and neither REST nor per-sensor credentials are available here; `download_pcap` has no sensor or packetstore selector either.

Two ways forward, in whichever order suits the task:

1. **Ask the user.** Feed and pairing design is an operator fact. Asking is cheaper and more reliable than inferring, and the answer covers filtering and retention too.
2. **Test it empirically** (below).

Say once that pairing is unconfirmed, then proceed. **Never report an inferred pairing as fact.**

The general rule: **when the API cannot express a topology fact, test it or ask — do not infer it and then reason on top of the inference.** This applies to feed overlap and coverage as much as to pairing.

## Empirical coverage probe

⚠️ **Never infer packet availability from a licence field, an appliance inventory or the topology — probe it.** How a deployment is *licensed and assembled* is not what is retrievable right now. A report that concludes no packetstore exists can be wrong while packets are being served with a retention boundary of a few hours. **Asserting that packets are unavailable is a claim like any other and needs the probe below**, and it is the more damaging direction of the error: it closes a line of investigation and tells the customer evidence does not exist.

The probe answers **"do packets exist for this traffic"** — not "which component holds them." `download_pcap` has no sensor or packetstore selector, so a hit cannot be attributed to any particular appliance. Do not read attribution into a result.

1. **Get a precise window.** Prefer a **transaction** record: its `timestamp` is the time of one operation. Where no record exists — ARP and broadcast never produce one — fall back to metrics: query `net:bytes` at `cycle: "30sec"` and take a non-zero bucket (remember the bucket's `time` is its *end*). Pick traffic seen by one sensor where you can, so there is a single sensor's metrics to cross-check in step 3.
2. **Match the filter to the layer.** `ip1`/`ip2` match only IP traffic. If the device is `is_l3: false`, or an IP-filtered probe comes back empty while metrics show bytes, re-probe with `bpf: "ether host <mac>"` before drawing any conclusion.
3. **Give the existence check a generous `limit_search_duration`**, then cross-check that sensor's own `net:bytes` for the same window.

Interpretation: no traffic in metrics makes an empty packet result uninformative. Traffic in metrics *and* no packets — after the layer check and a generous budget — means packets are unavailable for that flow, **cause undetermined**. From here you cannot separate a feed gap from a retention gap, so say "unavailable" rather than naming one.

## Reading an empty or failed packet result

**An empty result (HTTP 204 from the appliance) is ambiguous — it has five possible meanings, and only one is "nothing happened":**

1. No traffic in the window.
2. Packets aged out of retention. Check the window against the packet floor (`../interfaces/known-defects.md`, *Retention*) before calling it aged out, and re-run a narrow window as an hour or more — a short unfiltered window over older packets can come back empty when they are present.
3. The traffic was outside the packetstore's feed.
4. The search budget was exhausted before a sparse match was found.
5. **The filter was at the wrong layer for the traffic.**

Work down that list before reporting anything. The last one is the most dangerous, because the packets are present and an analyst concludes a deployment fault: on an L2 device (`is_l3: false`) metrics can show steady bytes while every IP-filtered search returns nothing (layer rule: `../querying/packets.md`). Re-probe with `bpf: "ether host <mac>"` or `bpf: "arp and ether host <mac>"`, and rule this out **before** concluding a feed or retention gap. Never report "no packets" as "nothing happened" without the metric cross-check, the layer check, *and* a re-run with a generous `limit_search_duration`.

**An error carrying a `cpc_error` (HTTP 422) is unambiguous** — for example `No packets are available. The sensor is not connected to a packetstore, and no packets are saved on the sensor.` That means the appliance you asked cannot serve packets at all, which is a different statement from "nothing matched." Some sensors are never paired with a packetstore by design; that is architecture, not misconfiguration. Report it as such and, if packets are genuinely needed, say the user must retrieve them from the console or an appliance that has one.

## Retrieval path

`download_pcap` works through a console — it federates to the packetstore and sensors (`../interfaces/operations.md`, `download_pcap`). See `../querying/packets.md` for how to bound a packet search without manufacturing false negatives.

## The packetstore is not deduplicated

Deduplication runs during metric collection and aggregation — it protects metrics and analysis, and does **not** filter what the packetstore stores. A pcap retrieved with `download_pcap` holds a frame as many times as the feed delivered it. On a deployment carrying two independent mirrors of the same traffic, every frame in a capture appears **twice**, a fraction of a millisecond apart; a console federating sensors with overlapping feeds duplicates once per sensor for the same reason. How many copies a capture carries is a property of that deployment's feed design and is stated nowhere in the file — so establish it before reading transport behaviour out of a capture. Byte and packet totals that come to a clean multiple of the sensor's own counters for the same window are the cheapest sign.

⚠️ **The frame-level flags will not tell you.** Wireshark/`tshark` marks every extra copy `tcp.analysis.retransmission` whatever produced it: a capture holding one original, two mirror copies and one genuine retransmission reports **three** retransmissions, with the same expert message on each. Inter-arrival time is what separates them — mirror copies arrive a fraction of a millisecond apart, a real retransmission hundreds of milliseconds later, and no RTO or fast retransmit arrives sub-millisecond. Copies also need not be byte-identical: they can differ in the IPv4 ID and the IP header checksum, consistent with one copy taken inside a hypervisor's virtual switch before the NIC applied offload and one on the wire after. A byte-for-byte or hash comparison therefore finds some of the duplication and misses the rest.

## Checking that a capture is complete

A successful pull with a valid pcap does not mean the capture is whole. Before drawing a conclusion about volume, session count, retransmissions or payload, compare it with what the records say. For the conversation, read `tshark -q -z conv,tcp` and set each direction's frames and bytes against the **latest** `~flow` record for that direction (never a sum across emissions: `records.md`, *Reading flow records*). Also compare the capture's last frame with the flow record's `last`.

- **Close to the flow record's counts, and ending where the flow ends:** complete.
- **A clean multiple, usually 2×:** feed duplication (above). It can affect **one direction only** — one direction doubled while the other matches — so compare the directions separately.
- **Short, or ending before the flow does:** a partial capture. Re-pull before analysing, with a window that runs several minutes past the flow's end, and with the other filter form (`ip1`/`ip2` against BPF). Note on the evidence row which pull was used and its frame counts against the flow record's.

The latest flow record is as of its emission, so for a flow still open it trails the capture. Compare closed flows, or expect the capture to run ahead.

⚠️ **A partial capture is silent.** A connection pulled with a BPF filter over a window ending seconds after its last packet can come back successfully with only part of its frames, stopping well short of the end, repeatably; the same window with `ip1`/`ip2`, or the BPF pull with a window extending several minutes further, returns all of them. Nothing in the response says frames are missing.
