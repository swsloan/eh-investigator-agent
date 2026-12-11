# Metric hunting (network and application scope)

Upstream verified these against one console on 26.4 (1h and 24h windows); names and counts are examples, not guarantees. Check every name with `./excli-interface search_metric_catalog` (filter with `text`, `stat_name`, `metric_category`, `object_type`) before querying: catalogs differ by build and enabled protocols. Metric grammar, bucketing and empty-result handling are in `../../extrahop-excli/SKILL.md` (*Metrics Workflow*, *Empty Metric Responses*) and `../../extrahop-excli/references/core/querying.md`; this file only says which metrics answer which question here.

## Object types and IDs in this app

- **On a sensor**, capture-level metrics are `object_type: "capture"`, `object_ids: [0]`.
- **On a console**, `0` names nothing, and a built-in category fails with a misleading `invalid stat name 'extrahop.capture.<category>'`. Upstream lists the per-sensor network ids with `GET /networks`, which is unreachable here. Derive a candidate instead, as `../../extrahop-excli/references/interfaces/deployment.md` (*Capture-level metrics on a console*) describes: take a `node_id` from a device on that sensor (`search_devices` with `result_fields` including `node_id`), compute `node_id × 2^32`, and query it as the capture object. **Treat it as confirmed only if it returns data a device-level figure on the same sensor can corroborate.** Repeat per sensor; a console returns one result per sensor in `sensors[]`.
- **Application scope** ("All Activity" and other applications) needs application ids, which this app cannot list. If you have one from the user or an earlier result, use it; otherwise run the capture form above, and mark application-only items "not run (no application id)" in Coverage.
- If neither works, use the device-scope fallback at the end of this file.
- A bucket's `time` is the **end** of the bucket: an event at 21:02:51 is in the bucket labelled 21:03:00, and a window containing no label returns nothing.
- Before reading any 7-day baseline, check the sensor's metrics are current: compare the echoed `until` with the current time (`../../extrahop-excli/references/core/connect.md`). Stopped metrics return old buckets that look recent.

## Query shapes

- Scalar: one value per spec. Keyed (`_detail`, `topn`) metrics return `{key, value}` lists; read `../../extrahop-excli/references/keyed-metrics.md` before flattening them.
- `key1` filters keyed metrics: an exact string (`api.openai.com`) or a regex in slashes (`/api\.(openai|anthropic|mistral)\.(com|ai)/`).
- Time series: `5min` for baselines, `30sec` for the last few hours. `1sec` returned nothing upstream (retention).
- **There is no server-side record aggregation from this app** (upstream's `aggregations` and EQL `summarize` over records are REST-only). Where a row below says "record count", pull bounded, filtered `search_records` pages to `evidence/records/agentic/`, count with `jq` after `./unwrap`, and state the window and whether the last page was full. Prefer a keyed `_detail` metric whenever one carries the dimension: it is cheaper and complete.
- Never pull unfiltered `~http`, `~flow` or `~ssl_open` over 24h or more: filter by host, port, User-Agent list or subject IP. Get "is TLS decrypted" from the `ssl.decrypted` metric, not from records.

## Item by item

Status: **V** = ran and returned data, **C** = in the catalog but not run, **R** = no network/application metric, use records or detections.

| # | What to look for | Metric specs (category.name, scope) | Status | Fallback or note |
|---|---|---|---|---|
| 1 | Traffic volume spike | `net.bytes`, `net.pkts`, `net.external_bytes_out` (network); `net.connected`, `net.req_bytes`, `net.rsp_bytes` (application) | V (bytes, pkts, external_bytes_out, connected) | Series at 5min/30sec. Attribute with `net_client_addr_detail.connected` and `net_server_addr_detail.connected` (application, topn; V). Connection count: filtered `~flow` records counted with `jq` (count connections, not records: see `SKILL.md`, *Counting flows*). |
| 2 | HTTP/HTTPS client activity | `http.req` (application or network), `http.rsp_error`, `ssl.connected`, `ssl.decrypted` (application) | V | By client: `http_client_addr_detail.req` (V). By URI: `http_uri_detail.req` (V). `ssl.decrypted` of 0 means HTTP-level indicators are blind. |
| 3 | LLM provider egress | `ssl_sni_detail.connected`, `ssl_sni_detail.req_l2_bytes` (application, topn, with `key1` regex) | V | The regex query returned counts per provider host. SNI metrics have no client; get the client from filtered `~ssl_open` records (`host` in the provider list) counted by `clientAddr` with `jq`. For 429 bursts use `~http` records (`statusCode`); `http.status_code` (topn) is C. Also `dns_host_query_detail.req` with a host regex (V) to catch lookups that never connect. |
| 4 | Port/service fan-out | none at network/application scope | R | Records: filtered `~flow` pulls (by port list or subject), counted with `jq` as distinct `receiverPort` and `receiverAddr` per `senderAddr`, one connection per client port and server pair, focused on 22, 80, 135, 139, 389, 443, 445, 3389, 5985, 5986, 8082, 8787, 11434. `netflow_proto_port_detail.bytes/pkts` exist only for NetFlow sources. |
| 5 | TCP scan/failure shape | `net.connected`, `net.aborted`, `net.closed`, `net.expired`, `net.req_rto`, `net.rsp_rto` (application) | V (connected, aborted, expired, req_rto) | High `aborted` or `expired` relative to `connected` is the scan shape. No retransmit metric below device scope, so pair with `tcp_syn_scan_activity` and `tcp_syn_scan_attempt` detections. |
| 6 | DNS recon | `dns.req`, `dns.rsp_error` (application); `dns.rsp_rcode` (topn; `key1:'/NXDOMAIN/'` V, `'/SERVFAIL/'` C); `dns_host_query_detail.req` (topn names, V) | V | There is no NXDOMAIN metric by name; use `rsp_rcode` with a key filter. Client attribution: `dns_client_addr_detail` (C) or filtered `~dns_request` records counted by `clientAddr`. Reverse-lookup volume: `dns_internal_reverse_lookup_scan` detection. |
| 7 | Authentication error bursts | `kerberos.rsp_error` against `kerberos.req`; `ldap.rsp_error`, `ldap.error_msg_short` (topn); `ntlm.login_attempt` (network); `rdp.errors`, `rdp.opens` (application) | V | NTLM has no failure split below device scope; SMB auth failures have no metric. Use detections (`kerberos_brute_force`, `rdp_brute_force`, `ldap_invalid_credentials_error`, `ntlmv1_authentication_individual`) and `~cifs` records. Watch the inverse: few errors followed by successful lateral movement. |
| 8 | Windows lateral movement | `cifs.bytes_read`, `cifs.bytes_write` (network); `rpc.req`, `rpc.req_op` (topn); `rdp.opens`; `ssh.sessions` (application) | V (cifs, rpc.req, rdp.opens, ssh.sessions) | WSMan/WinRM has no metric below device scope (`wsman_*` are device-only): use records `method = "POST" and uri ~ "/wsman"` (a pattern match, so `/wsman?PSVersion=...` is included) or `http_uri_detail.req` with `key1:'/wsman/'` (mechanism V, no WSMan traffic on the test console). SMB request and file-transfer counts: `new_smb_cifs_file_transfer` detection or `~cifs` records. Client attribution: `rdp_client_addr_detail`, `rpc_client_addr_detail`, `ssh_client_addr_detail` (all C). Username grouping needs records or detection participants. |
| 9 | Tool/User-Agent diversity | no metric | R | Filtered `~http` pulls (by subject or port), counted with `jq` as distinct `userAgent` per `clientAddr`, then match against curl, Wget, python-requests, Nmap Scripting Engine, Ruby WinRM Client, Go-http-client/1.1. Four or more distinct tools in an hour from one source is the working threshold. Add the Impacket/NetExec detections. |
| 10 | ARTEX console/artifact traffic | `http_uri_detail.req` with `key1` regex for the ARTEX paths (mechanism V; ARTEX paths untested) | V (mechanism) | Needs decrypted HTTP. Ports 8787 and 8082: filtered `~flow` on `receiverPort` or `~http` on `serverPort`. User-Agents: as in item 9. |

## How to read the results

- Establish a baseline first: the same metric, same scope, same hour of day, previous 7 days (median). A bucket at more than about 3x the median, from a source that was quiet, is a candidate spike. Treat that as a starting point to tune per environment.
- A spike is not evidence by itself. It is a lead: attribute it to a source with the `*_addr_detail` metrics or records, then see whether detections (signal C) and LLM egress (signal B) line up on the same source and time.
- Volume rising together with fan-out across many destinations and ports, a TCP `aborted`/`expired` rise, a DNS NXDOMAIN rise, and LLM provider SNI from the same source is the metric profile of fast agent reconnaissance.
- Report which items were checked, which returned data, and which fell back to records or detections in the report's Coverage section. Never treat a failed or empty metric as "clear" without saying why.

## Device-scope fallback (no capture-level or application metrics)

Upstream saw this through exmcp 0.0.208 on firmware 26.4.4: network and application ids could not be discovered, so the sweep above could not run. In this app try the derived network id first; when it fails, device metrics still give the shape of the activity on a known subject:

- Resolve the subject to a device OID, then query at `cycle: "30sec"`, timeseries, over the window: `http_server` (`req`, `rsp_error`), `tcp` (`connected`, `aborted_in`, `aborted_out`), `dns_client` (`req`, `rsp_error`), `ldap_client` (`req`, `rsp_error`), `db_client` (`req`, `rsp_error`). Bursts in `tcp.connected` and `dns_client.req` mark scans and enumeration; `db_client` errors equal to requests mark failed logins.
- `http_server_detail` (`method`, `status_code`, keyed by client) gives the request count for the command channel. Use it as the denominator for "requests read" in signal E.
- A 30-second series over an hour is a large result. Ask for one category at a time, and use `total` bucketing when only a count is needed.
- This gives per-subject versions of sweep items 2, 5, 6 and 7 only. Mark the other items "not run (device scope only)" in Coverage. LLM egress, console-port and User-Agent checks fall back to filtered record searches.
