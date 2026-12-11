# excli queries for agentic-attack investigation

The upstream skill's `api-queries.md` is written for REST and an MCP server. This app reaches ExtraHop only through `./excli-interface`, with no REST passthrough, so this file restates the same queries in excli terms. Query mechanics (envelopes, default limits, silent failures) are owned by `extrahop-excli`; read `../../extrahop-excli/SKILL.md` and `../../extrahop-excli/references/core/querying.md` first. Where this file and those disagree on how the platform behaves, follow `extrahop-excli`.

Every response goes to `evidence/` (`workspace-organization`), and every saved file goes through `./unwrap` before `jq` or a script parses it. Run `./excli-interface TOOL -help` before the first use of a tool in a session.

## Capability probe

| Capability | Call | If it fails |
|---|---|---|
| Platform, firmware, sensors | `get_appliance_metadata`; `get_exmcp_version` if it exists | Record what is known. Firmware and build go in Coverage |
| Detections | `search_detections` with `from`, `until` at the top level and `limit: 1` | Stop and tell the user; nothing else is reliable |
| Detection logs (EQL) | `search_detectionlogs` with `eql: "detectionType exists \| summarize count() by detectionType"` and an explicit window | Participants cannot be recovered: state it, and work from records |
| Records | `search_records` with `types: ["~http"]`, a one-hour window and `limit: 1` | Records unavailable: hand the user the EQL at the end of this file |
| Metrics | `execute_metric_query` on a known device for `net` bytes over one hour | Skip the metric sweep and say so |
| TLS decryption | `ssl.decrypted` at the capture or device scope (`metrics.md`) | Unknown: treat HTTPS content as blind |

EQL over records, `GET /detections/formats`, `GET /networks`, `GET /applications`, the record cursor and every other REST route are unavailable. Say so where a step needs them; do not ask the user for API credentials.

## Detections

- `search_detections`: `from` / `until` are **top level**; `types`, `categories`, `status`, `risk_score_min` and the rest go **inside `filter`**. A filter key at the top level is silently ignored and returns every detection in the window. There is no participant filter.
- **The window selects on modification time, not start time.** Keep only detections whose `start_time` (or `end_time`, for ongoing ones) falls inside the window, and compute every signal C threshold from those times.
- `limit` defaults to 10. Set it explicitly, page with `offset` until a page comes back short, cap at 2000, and say "capped at N" in Coverage if you hit it.
- `get_detection` and `search_detections` return **no `participants` and no `properties`** in this app.

```bash
./excli-interface search_detections -json '{"from":-604800000,"until":0,"limit":200,
  "filter":{"types":["artex_scopeweaver_activity","ti_l7_c2_artex","ti_tcp_outgoing_c2_artex","suspicious_user_agent_non_scanner"]}}' \
  > evidence/detections/agentic-artex-types-7d.json
```

The chain types for signal C are the list in `SKILL.md` (Signal C). Search them in one call over the window and filter by `start_time` client-side.

### Participants and properties: detection logs

Get offenders and victims from `search_detectionlogs` (EQL over detection logs). Set the window explicitly: the default is about six hours, and an older detection then returns nothing. Check the window parameter names with `-help` (`../../extrahop-excli/references/querying/eql.md`, *The window*).

```bash
# who did what, by type, over the window
./excli-interface search_detectionlogs -json '{"eql":"detectionType exists | summarize count() by detectionType, offenderAddr, victimAddr", <window>, "limit":1000}' \
  > evidence/detections/agentic-logs-by-offender.json
# one detection, per observation
./excli-interface search_detectionlogs -json '{"eql":"detectionId = <id>", <window back to its start_time>, "limit":200}' \
  > evidence/detections/agentic-<id>-logs.json
```

- `offenderId` is not a device id when `offenderType` is `ipaddr`. External offenders behind an L2 sensor collapse onto the gateway; attribute them by address.
- **Properties are not reliable here.** Type-specific fields exist in the schema but can come back null for a given type. Try them (`| select detectionType, offenderAddr, software, command, uri` after checking names with `get_eql_schema`), and if they are null:
  - the detection's `title` and `description` may name the substance (for example the software);
  - the record evidence underneath is the fallback, and for ARTEX it is the stronger evidence anyway: the User-Agent and SNI searches below.
  Record in Coverage which properties were readable. Never write that a detection "did not name ARTEX" when the property was simply unreadable.
- **From a log row to its records:** `search_records` with `detection_log_entry_id` set to the row's `entryId`, and no `filter`, `from`, `types` or `until`. Use it to get the exact transactions behind a chain detection without guessing a window.

## Records

Rules that change what a result means (all in `../../extrahop-excli/references/core/querying.md`, *Records*, and `known-defects.md`):

- **Window and paging.** `limit` is clamped to 1000. On RevealX 360 `offset` is refused, although page one reports `has_more` and a `next_offset`, so a full page means: split the window in half and query each half until every slice fits. On Enterprise, page with `next_offset`. There is no `total`.
- **Pace.** On 360 record search is a bucket of about 10 queries refilling at about one per 10 s. A 429 means wait 10 s and retry, up to 3 times, then mark the item "rate-limited, not queried". Never record a 429 as zero.
- **A zero is not a clean result until a control says so.** A degraded recordstore returns a zero that looks complete. Before any "not found" feeds a verdict, run a broad control on the same record type over the same window (for example `~http` with `limit: 1` and no filter but a one-hour window): believe the zero only if the control returns a record. A field that belongs to a different record type also returns nothing silently (`~flow` has `senderAddr` / `receiverAddr`, not `clientAddr`), so check field names against one real record first.
- **Direction.** A `clientAddr` or `serverAddr` filter sees one direction only. Use `.ipaddr` or query the pair both ways before saying two hosts never talked.
- `operand` is always a string, even for numbers (`"8787"`). `in` takes objects (device group, locality), not string lists; for a list of values use an `or` of `=` (or `~`) rules.
- **No server-side aggregation.** Count with `jq` over the unwrapped pages, and say whether the last page was full.

### Signal A: tool artifacts (always run these)

```bash
# ARTEX/ScopeWeaver User-Agents, 7 days
./excli-interface search_records -json '{"types":["~http"],"from":-604800000,"until":0,"limit":1000,
  "filter":{"operator":"or","rules":[
    {"field":"userAgent","operator":"~","operand":"scopeweaver"},
    {"field":"userAgent","operator":"~","operand":"artex"},
    {"field":"userAgent","operator":"=","operand":"norma/0.4"},
    {"field":"userAgent","operator":"~","operand":"spa-api-recon"}]}}' > evidence/records/agentic/ua-artex-7d.json
# ScopeSentry host in TLS SNI, 7 days
./excli-interface search_records -json '{"types":["~ssl_open"],"from":-604800000,"until":0,"limit":1000,
  "filter":{"field":"host","operator":"~","operand":"scope-sentry.top"}}' > evidence/records/agentic/sni-scopesentry-7d.json
# console ports on HTTP, 24 hours (check uri for /api/intercept/, /api/exploration/, /api/tasks/, /mcp)
./excli-interface search_records -json '{"types":["~http"],"from":-86400000,"until":0,"limit":1000,
  "filter":{"operator":"or","rules":[{"field":"serverPort","operator":"=","operand":"8787"},{"field":"serverPort","operator":"=","operand":"8082"}]}}' \
  > evidence/records/agentic/http-console-ports-24h.json
```

`~` is a substring match, so `artex` also catches the OSINT variants (`artex-readonly/1.0`, `ARTEX-worker/1.0`, and so on). Check case behaviour on the target before relying on it, and add exact `=` rules for any variant the substring misses.

### Signal B: LLM API egress

Discover provider hosts first with the `ssl_sni_detail` metric and a broad provider regex (`metrics.md`, item 3). Then attribute clients from records:

```bash
./excli-interface search_records -json '{"types":["~ssl_open"],"from":-86400000,"until":0,"limit":1000,
  "filter":{"operator":"or","rules":[
    {"field":"host","operator":"=","operand":"api.anthropic.com"},
    {"field":"host","operator":"=","operand":"api.openai.com"},
    {"field":"host","operator":"=","operand":"api.mistral.ai"},
    {"field":"host","operator":"=","operand":"generativelanguage.googleapis.com"},
    {"field":"host","operator":"~","operand":"huggingface.co"},
    {"field":"host","operator":"~","operand":"bedrock-runtime"}]}}' > evidence/records/agentic/sni-llm-24h.json
./unwrap evidence/records/agentic/sni-llm-24h.json \
  | jq -r '.records[]._source | "\(.clientAddr.value // .clientAddr)\t\(.host)"' | sort | uniq -c | sort -rn
```

Add the hosts the metric discovered. On decrypted `~http`, add `statusCode = "429"` against those hosts for rate-limit bursts. On a busy network, split by hour instead of raising the window.

### Finding the operator

```bash
# inbound management sessions to the executor (both directions: .ipaddr, then read sender/receiver)
./excli-interface search_records -json '{"types":["~flow"],"from":-604800000,"until":0,"limit":1000,
  "filter":{"operator":"and","rules":[{"field":".ipaddr","operator":"=","operand":"<executor ip>"},
    {"operator":"or","rules":[{"field":"receiverPort","operator":"=","operand":"22"},{"field":"receiverPort","operator":"=","operand":"3389"},
      {"field":"receiverPort","operator":"=","operand":"5985"},{"field":"receiverPort","operator":"=","operand":"5986"}]}]}}' \
  > evidence/records/agentic/flow-mgmt-to-executor-7d.json
```

Count connections, not flow records (`SKILL.md`, *Counting flows*). Then check each candidate for LLM SNI with the signal B query filtered to that `clientAddr`.

### Command channel and whole-host pulls (signal E)

Collect every page, unwrap, and hand the files to the scripts. Never read the records into the conversation.

```bash
./excli-interface search_records -json '{"types":["~http"],"from":<ms>,"until":<ms>,"limit":1000,
  "sort":[{"field":"timestamp","direction":"asc"}],
  "filter":{"field":"serverAddr","operator":"=","operand":"<foothold ip>"}}' > evidence/records/agentic/http-channel-01.json
# ... split the window until no page is full, numbering the files ...
for f in evidence/records/agentic/http-channel-*.json; do ./unwrap "$f" > "scratch/agentic/$(basename "$f")"; done
python3 -I <skill>/scripts/command_channel.py load scratch/agentic/http-channel-*.json --out scratch/agentic/rows.jsonl
python3 -I <skill>/scripts/command_channel.py analyze scratch/agentic/rows.jsonl --out-dir scratch/agentic/cc
```

Fields used: `timestamp` (end of the transaction), `processingTime` (ms; request sent at `timestamp - processingTime`), `clientAddr`, `clientPort`, `serverAddr`, `host`, `method`, `uri`, `query`, `statusCode`, `reqSize`, `rspSize`, `reqFilename`, `userAgent`, `ja4HTTP`. Narrowing filters: `query exists`, `query ~ "<word>"`, `method = "POST"` with `uri ~ "<upload path>"`.

Remote execution without a webshell: `~rpc_request` with `operation = "ExecMethod"` carries `commandLine` and `user`; `~cifs` carries `user`, `share`, `resource`, `method`; `~ldap_request` carries `method`, `bindDN`, `saslMechanism`, `searchFilter`, `searchScope`.

Whole host: the same loop with `.ipaddr = <foothold>`, one or two record types per query and `~flow` on its own, then `host_activity.py load` and `analyze` (`behavior-catalog.md`, section 4).

## Packets for the plaintext leg

`download_pcap` with a narrow BPF and window (`../../extrahop-excli/SKILL.md`, *PCAP Downloads*; `../../extrahop-excli/references/querying/packets.md`). Probe a few seconds first, then the whole window. Then `python3 -I <skill>/scripts/pcap_http.py evidence/packets/<file>.pcap --server-port 80 --out-dir scratch/agentic/pk`.

- **A retrieved pcap can hold every frame more than once** (mirroring and broker duplicates are removed from metrics, not from the packetstore). The script rebuilds streams by sequence number, so request content is safe, but a frame count is not. Before you count SYNs and SYN-ACKs per direction to test for feed loss, check for duplicate frames (`tshark` is available) and count each frame once.
- Captures hold credentials and command output: keep them under `evidence/packets/`, never print payloads, never make one a root deliverable unless the user asks.

## EQL for the UI (when records cannot be queried here)

Give the user these for Records search in the RevealX console, with the time range set to the window, and say what each hit would mean. Ask them to paste back counts, not record contents with credentials.

```
userAgent in ("scopeweaver","scopeweaver-selfupdate","artex-enrich/1.0","norma/0.4","Mozilla/5.0 (spa-api-recon)","Mozilla/5.0 (spa-api-recon spider)")
```
Any hit: signal A, strong.

```
userAgent in ("artex-readonly/1.0","artex-pentest/1.0","artex-audit/1.0","artex-spawn/1","artex-verify/1.0","ARTEX-worker/1.0")
```
Any hit: signal A, strong (OSINT-reported UAs).

```
host in ("plugin.scope-sentry.top")
```
Any hit: signal A (ScopeSentry plugin host in TLS SNI); note `clientAddr`.

```
serverPort in (8787, 8082)
```
Ignore sources that touch many servers with about one connection each (sweeps). For sustained pairs on a host that is not a known ScopeSentry/ARTEX lab, look at `uri` for `/api/intercept/`, `/api/exploration/`, `/api/tasks/`: signal A. Check 172.18.x and 172.19.x addresses.

```
host in ("api.anthropic.com","api.openai.com","api.mistral.ai","generativelanguage.googleapis.com","api-inference.huggingface.co","router.huggingface.co")
```
Group by `clientAddr`. Sources outside the allowed list, servers, or domain controllers: signal B. A burst with `statusCode = 429` supports agent rate-limit exhaustion.

```
userAgent in ("Ruby WinRM Client","Go-http-client/1.1")
```
Weak alone; alongside the chain detections it supports signal C (evil-winrm and default Go clients).

```
method = "POST" and uri ~ "/wsman"
```
Repeated from one client alongside PsExec or Impacket detections: lateral movement over WinRM (signal C/D).
