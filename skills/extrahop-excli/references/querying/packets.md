# Packets

Load before a packet search. Record and metric mechanics are in `../core/querying.md`; where `download_pcap` writes its files and how to invoke it are in `../../SKILL.md`, *PCAP Downloads*.

`download_pcap` retrieves raw PCAP for a **window** plus a **BPF**. Check `./excli-interface download_pcap -help` for the exact parameter names on this build.

- **Window:** epoch milliseconds. Pivoting from a **transaction** record, use its `_source.timestamp` with a small cushion (±1s) — that is the time of the one operation you want. Pivoting from a **`~flow`** record, `_source.first` / `_source.last` is the span of the whole *connection*, which may be hours or days wide: **check the span first, and only use it as a window when it is short.** A flow record's job in a packet pivot is to supply the endpoints and ports for the BPF, not the window. See `../architecture/records.md` under *Reading flow records*.
- **BPF:** standard Berkeley Packet Filter, e.g. `host 10.120.7.77 and host 10.140.0.7 and port 53`. Narrow to the specific flow. ⚠️ **`bpf` is top-level, and a misnested or misspelled `bpf` is silently ignored — you get a full unfiltered capture.** Verify the capture matches the filter you intended (`tshark -r <file> -q -z conv,ip`) before analysing it.
- **Match the filter to the layer.** `ip1`/`ip2` — and a `host` BPF — select at the **IP layer**, so neither can ever match ARP, broadcast or other non-IP traffic. A device's `net:bytes` counts those frames regardless, so metrics can show steady traffic while every IP-filtered search comes back empty. When the object is an L2 device (`is_l3: false`), or metrics disagree with an empty result, filter on the MAC instead: `bpf: "ether host <mac>"`.
- **Output:** `pcap`, or `pcapng` with stored decryption secrets included when available, for decrypting TLS in analysis tools.
- ⚠️ **What comes back is not deduplicated.** Dedup runs on the metric path only, so a capture holds every frame as many times as the feed delivered it — twice where two mirrors carry the same traffic, which makes each copy look like a retransmission and doubles any count taken from the file. See `../architecture/packets-and-packetstore.md`.

Never browse with packet search.

## Bounding a packet search

Two failure modes pull in opposite directions: an unbounded pull drags back far more than you can use, and an over-tightened one reports "no packets" for traffic that exists. Keeping both in view means treating the caps as doing *different jobs* rather than uniformly shrinking them.

**`limit_bytes` is a hint, not a cap.** It can be exceeded by orders of magnitude — the API's own wording only promises the result "might be larger than the specified size." It cannot protect you and must not be the thing standing between you and an unusable download. What actually governs response size is **window length × BPF selectivity × traffic rate**, and those are the knobs to reach for. Keep `limit_bytes` as a backstop; do not rely on it.

On a busy host, at a *constant* `limit_bytes`, a two-second window returns tens of kilobytes, ten seconds around 1 MB, and a minute or more plateaus in the low megabytes. Response size is driven by the window, not by `limit_bytes`. Do not depend on the exact ceiling: it varies with configuration.

**Retrieve, don't discover.** Establish that traffic existed, and its exact boundaries, from records or metrics first — then pull a flow whose window you already know. Packet search is for collecting evidence about a known flow, not for finding out whether something happened.

**Split existence from retrieval, and give them opposite budgets:**

| Question | Window | `limit_search_duration` | What to read |
|---|---|---|---|
| Do packets exist at all? | tight (±1s around a known flow) | **generous** | whether anything came back |
| Give me the evidence | sized from the answer above | moderate | the PCAP |

A tight *window* is what keeps the existence check cheap. A generous *search duration* is what keeps you from missing a sparse match. Shrinking both together is what manufactures a false negative.

**A short search budget can manufacture an empty result.** When you expected packets and got none, re-run with a generous `limit_search_duration`, then apply the interpretation rules in `../architecture/packets-and-packetstore.md` — an empty result has several possible meanings and only one of them is "nothing happened."

**An unexpectedly huge response is a failed query, not a result.** It means the BPF was too broad (or was silently dropped). Re-narrow and re-run rather than analyzing whatever came back.
