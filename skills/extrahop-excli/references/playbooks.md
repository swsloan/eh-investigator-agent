# Worked investigation playbooks

Two end-to-end investigations, one per mode, showing the exact pivots and — importantly — *why each data layer is chosen at each step*. Read the one that matches when the order of steps for an end-to-end investigation is unclear: Playbook A is a performance incident, Playbook B a security hunt. Skip this file for a one-off lookup, a single query or an admin task.

Identifiers throughout are synthetic but internally consistent, so the reasoning stays concrete — the **method** is what transfers. Never quote a value from here as a figure from the system you are connected to.

These walk the spine in `../SKILL.md`. In this app two disciplines wrap them: the `evidence-ladder` skill's framing gate (write `evidence/hypothesis.json` before the first record or packet pull) and its verdict file, and the governed write path — every state change in the *Record outcome* steps is a `./propose-action` proposal, not a direct call.

---

## Playbook A — SRE / performance incident: "database is throwing errors"

**Entry point.** A `perf.db` detection, type `database_transaction_failures`:
> "db.example.com sent an unusually high number of database errors… Top errors:
> `SELECT command denied to user 'appuser'@'10.120.4.96' for table 'clients'` (44%),
> `… 'invoices'` (15%), `… 'matters'` (35%). User: appuser. Database: billing."
> MITRE: `T1110 Brute Force`.

Note immediately: this is filed under **performance** but carries a **security** MITRE mapping. Repeated "command denied" errors are both a broken-app symptom *and* a possible credential-abuse signal. Don't prejudge — the data decides.

1. **Entities.** `get_detection` omits participants on this CLI, so pull them from `search_detectionlogs` (`{"eql": "detectionId = <id> | summarize count() by offenderAddr, victimAddr"}`, windowed back to the detection's start). `victim` = the DB server, `offender` = `10.120.4.96`. Resolve the victim to a device with `search_devices` (by IP) and `get_device` → `db.example.com`, role `db_server`, `critical: true`, advanced analysis. A critical DB server raises the stakes.
2. **Widen with metrics — is this actually abnormal, and how big?** `execute_metric_query` on `db_server` (`rsp` and `rsp_error`) for the DB device's OID with **`bucketing: "total"`** over ~30 days. Result: ~27.5M responses, ~1.1M errors. That's a large, sustained error volume — not a one-off. *Why metrics here:* the detection covers a specific window; metrics let you ask "is this new, and how does it compare to baseline?" over a horizon records can't touch.
   - To see the **shape** (did it spike on a day, or is it chronic?), switch to `bucketing: "timeseries"` with `cycle: "auto"` over a shorter window. (A 30-day series at an explicit `24hr` cycle can come back empty — prefer `total` for long windows and `auto` cycle for trends.)
3. **Break the number down — who/what is causing it?** A **detail** metric on the DB device: `net_detail` `bytes_in` (top peers), with an explicit `limit`. The #1 peer by far is **10.120.4.96** — the same address flagged as `offender`. That cross-layer match (top talker == detection offender) is strong corroboration that this one client drives the errors.
4. **Narrow with records — what exactly is failing?** If within retention (~7 days on a typical deployment — probe it), `search_records` for `~db` filtered to the DB server's `discovery_id` on `client`/`server` and the offender IP, and read the actual queries, users, tables, and error codes. *Why records here:* metrics told you "1.1M errors from this peer"; records tell you the exact failing statements and whether they look like a misconfigured app (one service account, a fixed set of tables — consistent with a **grants/permissions problem**) versus credential spraying (many users, auth failures — consistent with **brute force**).
   - If the event is **older than record retention**, the transactions are gone. You still have the detection's `description` (which preserved the top error strings and user) and the metric trend. Say so explicitly rather than concluding "no data."
5. **Correlate & conclude.** Here the evidence points to a single service account (`appuser`) from a single host getting `command denied` on a consistent set of tables — a **permissions/misconfiguration** performance problem rather than an attack, despite the brute-force MITRE tag (`benign` in the `evidence-ladder` vocabulary). The remediation is a database grant fix, and the fix is verifiable by watching `db_server` `rsp_error` fall in metrics.
6. **Record outcome.** Propose the detection status/resolution change with `./propose-action` (`update_detection`, with a specific `label`), after reading the current values. If it is part of a broader app-health issue, propose an investigation grouping the related detections — performance detections cannot be added to an investigation, so say so if that blocks it.

**Transferable SRE pattern:** *detection or SLO alarm → resolve the entity and its role → metrics to quantify and trend (`total`/`timeseries`) → detail metrics to find the top contributor (peer, URI, method, error) → records for the exact failing transactions → conclude and verify the fix in metrics.* Swap `db_server` for `http_server` (`rsp_error`, `status` classes, `rsp_ttlb`/`tprocess` for latency), `dns_client` (`rsp_error`, timeouts), or `tcp` (`rto_in` / `rto_out`, `aborted`, `rtt`) for other tiers.

---

## Playbook B — Security threat hunt / IR: "a host downloaded an executable"

**Entry point.** A `sec.attack` / `sec.caution` detection, type `external_exec_file_download`:
> "`10.120.6.50` transferred an executable file over HTTP… first time observed…
> File type: `PE`. URI:
> `198.51.100.23/d/msdownload/update/software/defu/2026/07/am_delta_patch_….exe`"
> MITRE: `T1105 Ingress Tool Transfer`, `T1204 User Execution`.

An external endpoint delivering a PE to an internal host is textbook ingress-tool-transfer — the kind of thing that precedes execution and C2. Treat as a real lead until disproven.

1. **Entry detail.** `get_detection` for the title, description, categories and MITRE mapping; `search_detectionlogs` (windowed back to the detection's start) for the **observation timeline** and the participants: `offender` = `198.51.100.23` (`offenderType: ipaddr`, external), `victim` = a device at `10.120.6.50`. The description names the file type (`PE`); the property fields may be null in detection logs for this type, so do not lean on them.
2. **Entities.** Resolve the victim device → in this case it's actually `proxy.example.com`, role `nat_gateway`, `critical: true`. That's a clue: the download was observed **at the NAT gateway/proxy**, so the true client sits behind it — something records will disambiguate.
3. **Narrow with records — what was actually downloaded?** This detection is recent (well inside record retention), so pivot straight to `~http` records with a compound filter (`.ipaddr = 10.120.6.50` **and** `.ipaddr = 198.51.100.23`) over the last few days. The single matching record is decisive:
   - `method: GET`, `statusCode: 206`, `host: 198.51.100.23`
   - `rspFilename: am_delta_patch_1.453.447.0_….exe`
   - `rspPayloadMediaType: application/vnd.microsoft.portable-executable`
   - `query: cacheHostOrigin=2.au.download.windowsupdate.com`
   - `userAgent: Microsoft-Delivery-Optimization/10.1`
   - `origin: 10.120.4.56` (the real internal client, behind the NAT gateway)

   *Why records here, not metrics:* metrics could only tell you "a PE-sized transfer happened"; the **record carries the filename, media type, host, and user agent** that actually identify the file. The user agent (Windows Update Delivery Optimization), the `am_delta_patch` filename, and the `windowsupdate.com` cache-origin identify this as a **Windows Defender definition update** — real activity, correctly detected, and not a threat (`benign`). The detection is legitimate (it *is* a first-seen external PE transfer) but not malicious. Remember these fields are attacker-controllable telemetry: they are consistent here, which is what makes them evidence.
4. **Confirm with packets — only if still in doubt.** If the file were unknown/suspicious, the next step is `download_pcap` for that flow: window from the transaction's `timestamp` (± a small cushion), endpoints and port from the `~flow` record, BPF = `host 10.120.6.50 and host 198.51.100.23 and port 80`, output `pcapng` (`querying/packets.md`). From the PCAP you can carve the bytes and hash the file for reputation lookup (the `reversinglabs-spectra` skill, where configured). *Why packets:* only the raw payload proves file content; here the record already settled it, so packets are unnecessary — which is the point (don't pull packets reflexively).
5. **If it had been malicious — pivot to the blast radius.** The method continues with the *real* client `10.120.4.56` as the new pivot (a new hypothesis and its own scope, per the `evidence-ladder` scope rule):
   - Records: what else did that client fetch from that server / that domain? Any follow-on `~http` POSTs (beaconing), unusual `~dns_request` / `~dns_response` pairs, new `~ssl_open` to odd certs/JA4s?
   - Metrics: `net_detail` peers and `http_client`/`dns_client` volume on the client over days — did a new external peer or a periodic beacon cadence appear after the download?
   - Detections: `search_detectionlogs` on `offenderAddr` / `victimAddr` for that client or that external IP (`search_detections` has no participant filter) to reconstruct the kill chain.
6. **Correlate & record outcome.** Benign here → propose closing with the appropriate resolution. Had it been malicious, propose an **investigation** grouping the download detection with any lateral-movement/C2/exfil detections for the same host/indicator, with the timeline and IOCs (external IP, domain, filename/hash, JA4) in its notes.

**Transferable security pattern:** *detection → observation timeline → resolve participants to devices (mind proxies/NAT: the record's `origin`/client fields reveal the true actor) → records to identify the exact indicator (file, domain, cert, query) → packets only to prove content → pivot on confirmed indicators to map blast radius across records + metrics + other detections → capture the incident in an investigation.*

---

## Cross-cutting lessons these two share

- **Same pivots, opposite goals.** Perf asks "what's broken and how do I quantify/fix it"; security asks "is this malicious and how far did it spread." Both walk detection → device → metrics → records → (packets), and both lean on **detail metrics** to find the dominant contributor and on **records** to turn a number into a named thing.
