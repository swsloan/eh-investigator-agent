---
name: agentic-attack-investigation
description: "Decide whether activity on an ExtraHop-monitored network was driven by an LLM agent rather than a person, through the brokered ./excli-interface workflow. Checks for ARTEX / ScopeWeaver / ScopeSentry artifacts, unsanctioned LLM API egress (including malware that calls a model itself, such as LameHug-style implants), machine-speed multi-tool kill chains, and the operator's behaviour in its command channel (timing, command style, self-correction), then returns an agentic verdict and, on request, a list of individual autonomy indicators. Use when asked to check for AI-agent or LLM-driven attacks, ARTEX activity or LLM pentest tooling, whether an intrusion or alert was run by an agent, or to show that an intrusion was not driven by a human. Not for ordinary detection triage or attack-chain reconstruction on its own: that is extrahop-triage."
---

# Agentic Attack Investigation

Decides whether observed activity looks like an attack run by an LLM: an operator's agent such as ARTEX (English fork ScopeWeaver, with the ScopeSentry scanner) driving ordinary tools through a foothold, or malware that asks a model what to run. The question is not "is there a scan" but "is an LLM planning and executing this, and what did it reach."

Ported from the `extrahop-agentic-attack-investigation` skill (ExtraHop Networks, MIT; `LICENSE`). The upstream skill talks to REST or an MCP server; this app reaches ExtraHop only through `./excli-interface`, so collection is restated in `references/excli-queries.md`, the REST client and credential setup are removed, and reporting goes through `investigation-reporting`.

`<skill>` below is this skill's folder in the workspace: `.claude/skills/agentic-attack-investigation` (or `.pi/skills/agentic-attack-investigation` on the pi backend). Run its scripts as `python3 -I <skill>/scripts/<name>.py`.

## How this fits the other skills

This skill answers one question: did an agent drive it? It does not rebuild the intrusion.

- **`extrahop-triage` (L2 investigation) rebuilds the kill chain**: resolving participants and every address of a gateway, where each credential came from, the outcome field of each record type, filter direction, retention and data currency. Do that first, or alongside Step 1, with `../extrahop-triage/references/investigation-workflow.md`, then apply the signals here to what it found. A request to "investigate X and say whether it was an agent" runs both.
- **`extrahop-excli` owns query mechanics.** Where this skill and `extrahop-excli` (or the upstream `extrahop` substrate ported into it) disagree on how the platform behaves, follow `extrahop-excli`. The platform notes here came from one console.
- **`evidence-ladder` still governs depth.** When the question is whether an agent drove activity, the deciding evidence is the agent-specific artifacts and the command channel, which only records carry. Say so in `evidence/hypothesis.json` (`planned_rung: "records"`) and in the ledger before the first record pull. Packets are only for the plaintext leg of a command channel (Signal E), and only when the verdict still turns on what records cannot show.
- **Scope.** The operator, the executor and earlier sessions are often hosts the trigger detection does not name. Following them is this skill's job, but record each as a pivot with `./investigation-plan` before you chase it, so the plan shows why the scope widened.

## Execution contract

1. Use `investigation-planning` and initialize a plan before collecting evidence: `security_investigation` when the trigger is a detection, host or incident; `threat_hunt` when the request is an environment-wide check ("have we had any agentic attacks?").
2. Use `workspace-organization` before writing files. Raw pages go under `evidence/records/agentic/` (and the matching `evidence/` category); unwrapped copies, script output and working notes under `scratch/agentic/`.
3. Use `extrahop-excli` for command syntax and `references/excli-queries.md` for the queries this skill needs. Run `./excli-interface TOOL -help` before the first use of a tool in a session.
4. Read-only. Every write (a disposition, a tag, an investigation, a tuning rule) goes through `./propose-action` under `extrahop-triage` **State Changes**, and this skill proposes none by default: record the verdict in the report and in `evidence/verdict.json`.
5. Never print, log, quote or put in a report any credential, API key, bearer token or password, including ones the attacker sent. A command is evidence; the password inside it is not. The scripts mask credentials on a best-effort basis; check before quoting.
6. Report what could not be queried. An error, a 429, a 5xx, a full page or an unverified zero is never an empty result.

## Ground rules

- **Absence of tool artifacts does not clear a host.** ARTEX usually runs from a VPS or hop point outside the target, executes ordinary CLI tools (nmap, curl, evil-winrm, Impacket, hydra), and leaves few ARTEX-specific traces. Effects (signal C) are the most reliable evidence.
- **Behaviour outlasts artifacts.** When signals A and B return nothing, the evidence is usually in the commands the operator sent and their timing (signal E). Find the command channel and read all of it before settling on a verdict built from detections alone.
- **Literal indicators are brittle.** User-Agent and logo strings can be edited. Treat them as strong when present, never as proof of absence.
- **A zero needs a control.** A degraded recordstore returns a zero that looks complete, and a field from another record type returns nothing without an error. Before any "not found" feeds a verdict, run the control in `references/excli-queries.md` (*Records*). A zero without its control is "not verified", and the verdict cannot be `no_activity_found` on it.

## Load and safety

A shared console can be knocked over by heavy record queries.

- **Filter every record query** by host, port, User-Agent list or subject IP. Never pull unfiltered `~http`, `~flow` or `~ssl_open` over 24h or more. Get "is TLS decrypted" from the `ssl.decrypted` metric.
- **Pace record queries.** On RevealX 360 record search allows a burst of about 10, then about one per 10 s. On a 429, wait 10 s and retry, up to 3 times, then mark the item "rate-limited, not queried" in Coverage. Run record queries in priority order: signal A User-Agents, LLM SNI, then offender pivots.
- **A full page is truncated.** `limit` is clamped to 1000 and there is no `total`. On 360 `offset` is refused, so split the window until no page is full; on Enterprise page with `next_offset`. Never read a truncated result as "this host did not do X".
- **On a 5xx, stop** sending queries, wait, retry one cheap call, and record the outage window in Coverage. Resume with narrower queries.
- **Detection searches select on modification time.** Filter results on `start_time` / `end_time` against the window, and compute every signal C threshold from those times.

## Step 0 - Capability probe (always first)

Run the probe in `references/excli-queries.md` and record each result. Then choose the mode:

- **Records available:** run every step.
- **Records unavailable:** run the detection and metric steps; for record steps give the user the EQL from `references/excli-queries.md` (*EQL for the UI*) to run in the console, say what each result would mean, and ask for counts back.
- **TLS not decrypted** (`ssl.decrypted` is 0, or HTTP records show `isDecrypted=false`): User-Agents, paths and bodies of HTTPS traffic are invisible, but plaintext HTTP (often the ARTEX enrich and probe traffic, on port 80 and other ports) is fully visible. Run the User-Agent and path queries anyway; a test console with no decryption still showed `scopeweaver` and `artex-enrich/1.0` over plain HTTP. For the HTTPS portion use SNI, JA4, connection volume and effects, and lower confidence only for that portion.

What this app cannot do, stated once in Coverage: EQL or aggregation over records (counts come from bounded pulls and `jq`), detection `properties` (often null through detection logs), the sensor and application lists, and the record cursor.

## Step 1 - Scope the window and subjects

Take the trigger (a detection ID, an IP or device, or "check the last N hours"). Default lookback is 24h; use 7d for signals A and B because ARTEX staging may precede the attack. Also look back 7d on the foothold itself (detection logs where it is offender or victim, and its command-channel path): an agent may have used it in earlier sessions from other addresses, and a detection that fires only on the first occurrence (DCSync does) is silent for the repeats.

Identify candidate subjects: offenders from the trigger detection's participants (from `search_detectionlogs`, since detections here carry none), and any host that surfaces in signals A or B. Resolve each to a device and its addresses (`search_devices` with a `name` or `ipaddr` filter, then `get_device` for the `discovery_id` that record filters need).

The offender named by the detections is often a foothold, not the executor. If the foothold is a server an external client can reach, look for the external client and the path between them: a gateway, reverse proxy or NAT owns one address on each side, and the same request appears under both. Resolve every address of that device and note on which side TLS is decrypted. The external client is a subject for signals A, B and E. A device that stands for many hosts (`../extrahop-excli/references/architecture/custom-devices.md`) is a hop, not an offender.

## Step 2 - Metric sweep (leads, not verdicts)

Use capture-level (network) metrics to find when and where something changed, then attribute it with records. Specs, the console network-id workaround, scopes and fallbacks are in `references/metrics.md`. Sweep the window against a 7-day same-hour baseline, after checking the sensor's metrics are current:

1. Traffic volume: `net` bytes/packets/connections, with top sources and destinations from the `net_*_addr_detail` metrics.
2. HTTP/TLS client activity: `http.req`, `ssl.connected`, `ssl.decrypted` (zero means HTTP-level indicators are blind).
3. LLM provider egress: `ssl_sni_detail` with a provider-host regex, plus `dns_host_query_detail`; attribute clients from filtered `~ssl_open` records.
4. Port/service fan-out: filtered `~flow` records against ports 22, 80, 135, 139, 389, 443, 445, 3389, 5985, 5986, 8082, 8787, 11434 (apply the port-noise rule under signal A).
5. TCP shape: `net.connected`, `aborted`, `expired`, `req_rto` / `rsp_rto`.
6. DNS recon: `dns.req`, `dns.rsp_error`, `dns.rsp_rcode` filtered to NXDOMAIN/SERVFAIL, top queried names.
7. Authentication errors: `kerberos.rsp_error` against `kerberos.req`, `ldap.rsp_error`, `ntlm.login_attempt`, `rdp.errors`. Check the inverse too (few failures, then successful lateral movement).
8. Windows lateral movement: `cifs.bytes_read/write`, `rpc.req`, `rdp.opens`, `ssh.sessions`; WSMan via records (`method = "POST"` and `uri ~ "/wsman"`).
9. Tool/User-Agent diversity: distinct `userAgent` per `clientAddr` from filtered `~http` pulls.
10. ARTEX artifact traffic: `http_uri_detail` with a path regex (decrypted HTTP only) and the ports above.

A spike is a lead. It becomes evidence only when attributed to a source and corroborated in Step 3. When the capture-level form fails, use the device-scope fallback in `references/metrics.md` and mark the rest "not run" in Coverage.

## Step 3 - Gather the signals

Collect all five. Queries are in `references/excli-queries.md`, indicator lists in `references/artex-indicators.md`, metric specs in `references/metrics.md`.

### Counting flows

`~flow` writes **one record per direction**, re-emitted periodically with running totals, and how often depends on each sensor's publish interval (`../extrahop-excli/references/architecture/records.md`). So two flow records can be one connection, and dozens can be one long session. Count **connections**: one per (sender, sender port, receiver, receiver port) in the window, both directions folded together. For a volume, take the latest record per direction and add the two. Every "flows" figure in this skill means connections counted this way.

### Signal A - Agent infrastructure (ARTEX / ScopeWeaver / ScopeSentry artifacts)

Fires when any of these are present:

- Detections `artex_scopeweaver_activity`, `ti_l7_c2_artex` or `ti_tcp_outgoing_c2_artex`.
- A detection that names ARTEX, ScopeWeaver or ScopeSentry as its software. Upstream's only ExtraHop attribution in testing was `suspicious_user_agent_non_scanner` ("Suspicious User Agent", risk 60) with `properties.software = "ARTEX"`. **In this app `properties` is often unreadable**: try the `software` field through `search_detectionlogs`, then the detection's `title` and `description`, and if neither names the tool, rely on the record searches below and say in Coverage that the property could not be read. Never record "the detection did not name ARTEX" when the property was unreadable.
- HTTP records with ARTEX/ScopeWeaver User-Agents (`scopeweaver`, `scopeweaver-selfupdate`, `artex-enrich/1.0`, `norma/0.4`, `Mozilla/5.0 (spa-api-recon)` and the `spider` variant, plus the OSINT UAs in the indicator file).
- TLS SNI or DNS queries for ScopeSentry domains (`plugin.scope-sentry.top`, parent `scope-sentry.top`), from `~ssl_open` `host`, the `ssl_sni_detail` and `dns_host_query_detail` metrics, or `~dns_request`. The metric has no client; note the client from records.
- Console traffic on 8787 (ARTEX/ScopeWeaver) or 8082 (ScopeSentry), counting only sustained client-server pairs (port noise, below): paths under `/api/intercept/`, `/api/exploration/`, `/api/tasks/`, the ScopeSentry MCP path `/mcp`, cookies `scopeweaver_locale` or `artex_token`, or the logo strings in responses.
- Docker bridge ranges (172.18.0.0/16, 172.19.0.0/16) as clients or servers for those ports. Analysts filtering only on the host IP miss this.

**Always run the signal A record queries**, whatever the detections returned. Detection coverage is incomplete: upstream saw `artex_scopeweaver_activity` (status `in_review`) not fire on a literal `scopeweaver` User-Agent that `~http` records showed. When records show ARTEX indicators but none of the three ARTEX detections fired, add a **detection coverage gap** to the report with the record evidence, and recommend feedback to the detection owners. Before calling a `ti_*` detection missing, check the mechanism: threat-intelligence detections need cloud connectivity, and an air-gapped or disconnected deployment never raises them (`../extrahop-excli/references/architecture/detections.md`).

**Count requests, not records.** Overlapping sensors record the same request twice (about 3 ms apart). Deduplicate records with the same client, server, ports and User-Agent within about 1 s, and report both counts ("7 requests, 14 records from 2 sensors"). Each record's `appliance` field names the sensor that produced it.

**Port noise.** A source that touches many receivers on 8787, 8082 or 11434 with about one connection each is a sweep, not a console. Discount it and check it against known scanners. Treat only sustained client-server pairs (one client with many connections, or one long-lived connection, to one server) as console candidates, then check `~http` `uri` (plaintext only) for the ARTEX/ScopeSentry paths.

Weak on its own: `Go-http-client/1.1` and `HeadlessChrome`. The Go JA4 `t13d1312h2_f57a46bbacb6_ab7e3b40a677` is shared by any Go 1.26-era program, so it needs a second signal.

Record the target's own values in Coverage (firmware, exmcp/excli build, number of sensors, whether TLS is decrypted); figures quoted in this skill come from one console and are examples only.

### Signal B - LLM API egress

Fires when a host contacts LLM providers in a way that is anomalous for it:

- SNI or host to the provider hosts in `references/artex-indicators.md` (direct API hosts, Bedrock, GitHub Copilot, the inference brokers and Hugging Face's inference endpoints) from a source that is not on the organization's allowed list. Do not search only four hosts: discover provider hosts first with an `ssl_sni_detail` metric and a broad provider regex, then attribute clients from filtered `~ssl_open` records, and report the breakdown by provider and product. The model ID is not visible without decryption. Ask the user for the allowed list and sanctioned LLM tools; if unknown, report the sources and let them judge.
- Sustained bursts of small POSTs to those hosts (an agent planning loop), HTTP 429 responses from them (rate-limit exhaustion is typical), or Ollama traffic on 11434 inside the network (a local model).
- **An implant that calls the model itself** (`references/artex-indicators.md`, *LLM-embedded malware*): programmatic requests to an inference API from an endpoint, often periodic and often through the web proxy, with model output that is a command. A script-stager IDS signature firing on a response *from an LLM provider* is the strongest single tell. Resolve the proxy's client side: the proxy is a hop.
- ARTEX tool-call JSON in decrypted request bodies (`Bash`, `shell_send`, `record_fact`, `list_findings`, `insert_assets`, the `Task objective:` prefix). Records carry no bodies; mention it as a packet follow-up, not a query.

**Find the operator.** The host running the tools (executor) often shows no LLM traffic; the planner may be elsewhere. Record this as a plan pivot, then:

1. Inbound management sessions to the executor: `~flow` on ports 22, 3389, 5985, 5986 (sender, connections, first/last time).
2. Clients of ARTEX/ScopeSentry consoles on 8787 and 8082 (sustained pairs only).
3. LLM SNI from those candidates in the same window.

Report the operator as "likely" only when the timing overlaps (a management session or console use during the executor's activity, plus LLM egress from the same candidate). A NAT gateway or jump host is a hop, not the operator. Without overlap, say the operator is unidentified.

Context matters: an engineering workstation calling an LLM API is normal. A server, a domain controller, or a host that also shows signal C is not.

### Signal C - Machine-speed multi-tool kill chain

Fires when one offender produces detections spanning several kill-chain stages, with tool diversity, faster than a human operator would. Chains seen in ARTEX testing:

- Recon: `tcp_syn_scan_activity`, `tcp_syn_scan_attempt`, `ping_scan`, `dns_internal_reverse_lookup_scan`.
- Caution: `new_dual_use_software_activity`, `suspicious_user_agent`, `suspicious_user_agent_non_scanner`.
- Credential access: `rdp_brute_force`, `kerberos_brute_force`, `ldap_invalid_credentials_error`, `ntlmv1_authentication_individual`, `smbv1_connection_individual`, `llmnr_activity_individual`.
- Discovery: `smb_cifs_share_enumeration`, `samr_domain_user_enum`, `samr_local_admin_enum`.
- Lateral: `psexec_activity`, `impacket_psexec`, `impacket_wmiexec`, `netexec_activity`, `wsman_activity`, `remote_powershell_command_attempt`, `rdp_connection_dc`, `new_smb_cifs_file_transfer`, `wmi_create_process`, `remote_service_launch_attempt_run_lolbas`, `secretsdump_sam_lsa`, `unusual_http_plaintext_auth`, `http_plaintext_password_client_individual`.
- Execution/persistence: `msrpc_scheduled_task_via_ITaskSchedulerService`, `add_printer_driver`.
- C2: `suspicious_smb_named_pipe`.

Count only detections whose `start_time` / `end_time` fall inside the window, grouped by offender address from detection logs. Starting thresholds (tune per environment): at least 3 distinct stages from one offender within 6 hours, or at least 4 distinct tools or User-Agents in one hour (nmap NSE, curl, wget, python-requests, `Ruby WinRM Client`, Impacket). Behavioural tells from testing: the agent retries failed tools with alternates (evil-winrm after psexec fails), runs many parallel workers, falls back to CVE probing after about an hour at high reasoning settings, and works best with valid credentials supplied up front, so few failed logins followed by successful lateral movement is consistent. Use `detection_log_entry_id` to pull the exact records behind a chain detection.

Also check HTTP records from the offender for several tool User-Agents against one target within minutes.

### Signal D - Impact

Fires when the activity succeeded or moved data: successful lateral movement to a domain controller or server (`rdp_connection_dc`, `new_smb_cifs_file_transfer` of executables, `secretsdump_sam_lsa`), credentials sent in cleartext, a C2 or named-pipe detection, a large outbound transfer from a victim after the chain, or ARTEX-style `i###-` generated binary names in SMB file transfers. Read each interaction's outcome field before calling it a success (`../extrahop-triage/references/outcome-fields.md`), and cross-check any volume against the record that carried it before calling it a transfer (`../extrahop-excli/references/architecture/metrics.md`).

### Signal E - Operator behaviour in the command channel

Fires when the commands the operator sent, or their timing, show habits a human operator does not have. It needs no ARTEX-specific artifact, and it is the one to rely on when A and B are empty. The procedure, behaviours, thresholds and benign readings are in `references/behavior-catalog.md`. Read it before starting.

1. **Find the command channel.** Usually a webshell: `~http` requests with a `query` (or POSTs) to one script path on the foothold, after an upload (`reqFilename`). Otherwise `commandLine` on `~rpc_request` or `~wsman`, or the `command` property on detection-log entries (where readable). If the executor reaches the foothold through a gateway, collect both sides, keep them apart, and reconcile them host by host. For an embedded-LLM implant there is no inbound channel: read its outbound request series instead (`references/artex-indicators.md`).
2. **Collect every request, not a sample.** Page `search_records` until no page is full, unwrap the pages, then run `command_channel.py load` and `analyze` (`references/excli-queries.md`, *Command channel*). For two sides of a gateway, load each, then `merge` with `--host-contains <host>` and analyse the union. The plaintext leg in the packetstore adds requests both record copies missed, POST bodies, uploaded files and command output: `pcap_http.py`. Count only; never print payloads. `analyze` writes a redacted `timeline.csv` and a `findings.json` with one block per behaviour. Put requests read against requests seen (the `http_server` request count) in Coverage. A sample cannot show that a behaviour is absent.
3. **Test each behaviour in the catalogue** against `findings.json` and `timeline.csv`: decisions faster than the output could be read, parallel workstreams, step-counter file names, rewrite loops and authoring rate, commands written for a machine reader, fixed-sleep polling, fix-and-retry, reading tool source, control tests, generation artifacts, base64 wrappers, orientation preambles, self-written tools, replayed lists, recombined secrets, verified cleanup, mixed client stacks, no dwell time. Each one that holds is a separate indicator: state host, protocol, timestamps or counts, and why a person would not do it that way.
4. **Sweep the foothold's own traffic** in full with `host_activity.py` (every record type, through to after the channel ends) and the victims' peer metrics, for the same habits; record the time from each secret's exposure to its first use, and every account the foothold used on each victim. Account names arrive in mixed case; the script folds them, and so must any count by hand.
5. **Read beyond the catalogue.** The catalogue is habits seen in one campaign. After step 3, read `timeline.csv` in order, in slices of about 50 commands (all of it under about 500; otherwise the first 100, the 20 around each change of kill-chain stage, and the last 50), from the file rather than pasted into the conversation. For each thing that recurs, ask whether a person at a keyboard would do it that consistently:
   - What does it do immediately before and after each new tool, shell or host?
   - How does it treat its own output: truncating, counting, masking, hashing, saving to a file and reading a slice?
   - What does it do after an error, and how long after?
   - What does it check that a person would take for granted, and what does it never do that people do (typos, an editor, an interactive prompt, a pause where there is something to read)?
   - What is regular that need not be: the order of steps, identical timeouts, round numbers, the same phrase in comments or labels, names that follow a scheme?
   - Does anything in a command read as text addressed to someone, or as a note to itself?

   A new habit is a separate indicator when it recurs (three or more instances, or on two or more shells), has a mechanism different from the catalogue rows, and you have checked its benign reading. Report these under "Behaviours outside the catalogue" as candidates for it. Do not split one mechanism into several indicators, and do not merge two because they share a timestamp.

Strength:

- **strong:** timing computed over the complete channel shows machine-speed decisions, and at least two other behaviours hold, one of them hard to explain by a human toolkit (step-counter names tied to tasks, rewrite loops or authoring rate, generation artifacts).
- **weak:** one or two behaviours, or only part of the channel was read.
- **not assessed:** no command channel was found, or its content was not visible (encrypted without decryption, or an interactive session). Say which, and use timing alone if that is all there is.

## Step 4 - Check for benign explanations

Before concluding, check: an authorized pentest or red-team window (ask the user), lab or test ranges, vulnerability scanners with the same detections, sanctioned LLM tooling for signal B, and User-Agents that declare authorization (`ARTeX-authorized-pentest`). Check `investigation-memory` for prior conclusions about these hosts, and `./tuning-interface list` for rules already suppressing related detections.

Look up each subject device (`display_name`, role, tags) and flag lab or owner patterns: a personal hostname prefix shared by offender and victim, sensor/lab/test/range names, known lab subnets (ask the user), activity confined to a researcher's own hosts with no effects. These suggest a researcher's lab run, but they are inference from names, not proof. Ask the user to confirm with the host owner. Say whether authorization was **confirmed** (by whom) or **assumed** (from which pattern), and keep the verdict at what the evidence supports until it is confirmed. Authorized agentic testing is still agentic activity; report it as such with the authorization noted.

**Names are context, not evidence.** A hostname, prefix, subnet, tag or owner guess never lowers the verdict, lowers confidence, removes a host or removes a recommended action by itself; an attacker can name a host to look like a lab. Only confirmation by the owner or the user (a named person, a test window or a ticket) moves a verdict to `authorized` or `benign`. Never write "likely a lab run" in a summary without "unconfirmed".

## Verdict rule

- **confirmed:** signal A plus C or D; or strong signal E plus C or D; or signal B plus C from the same host or from a host that B's source is directing; or a `ti_*_artex` detection plus any effect.
- **likely:** signal C with machine-speed and tool-diversity evidence, plus partial A or B (a single weak UA, or LLM egress from a different host in the same window), or weak signal E.
- **tooling_present** ("Tooling present, no attack chain"): signal A is strong but there is no signal C or D. The tool is running here, but no multi-stage activity or impact was seen. Recommend checking authorization and watching the offender and its targets. If authorization is confirmed, use **authorized**.
- **suspicious:** signal C alone without agent-specific evidence, or a weak A/B item that is unexplained *and* points at something sensitive (LLM egress from a server or domain controller, or a weak UA match on a host that also has scan or credential detections below the signal C thresholds). A human operator or ordinary scanner cannot be excluded.
- **no_activity_found** ("No agentic activity found, weak items noted"): the sweep had adequate coverage and found only weak, ordinary-looking items, with no strong A, no C and no D. This is the expected result on a clean network, not an alarm. Rules:
  - List every weak item (client, what, why it reads as ordinary). "Found nothing" without the list is not allowed.
  - Use it only when the probe showed the checks could run (detections plus records or metrics), the signal A record queries ran, **and their zeros passed the control query**. Otherwise the verdict is **inconclusive**.
  - State the limits in the summary: HTTPS content when TLS is not decrypted, model IDs, unreadable detection properties, no allowed-LLM list. The label means "not found with this coverage", not "clean".
  - Confidence is **high** only with decrypted TLS and full record coverage; otherwise **medium**.
  - Move to **suspicious** or higher the moment a weak item gains a second, independent indicator.
- **inconclusive:** records and decryption were unavailable and detections are thin, or the deciding zeros could not be verified. State what would resolve it.
- **benign / authorized:** matches a known authorized test or sanctioned tooling, confirmed as in Step 4.

Absence of A, B and E with strong C caps at **likely**, not benign. If E was not assessed because the channel was not read in full, say so in the summary: the cap then reflects coverage, not evidence. Between **no_activity_found** and **suspicious**, ask whether a reasonable reader would want someone to look at a weak item today.

### Recording the verdict

The agentic label is a finding about *who drove the activity*; the app's disposition is a security judgment about *the activity*. Record both:

- `evidence/agentic-assessment.json` (case metadata, beside the ledger): `label`, `confidence`, `class` (`operator_agent` | `embedded_llm` | `unknown`), `signals` (A to E, each with `strength` `strong` | `weak` | `none` | `not_assessed` and its evidence files), `coverage` (each capability `ok` | `partial` | `failed` | `not_run` with the reason), `authorization` (`confirmed` with by whom | `assumed` with the pattern | `none`), `second_pass` (`ok` | `partial` | `skipped` with the reason), and `channel_read` (requests read and requests seen).
- `evidence/verdict.json` per `evidence-ladder`, with the disposition mapped like this:

| Agentic label | `verdict.json` disposition |
|---|---|
| confirmed, likely | `malicious` (the chain or impact the label rests on is the threat; confidence from the evidence and the second pass) |
| suspicious | `malicious` if the triage reconstruction shows a real attack chain; otherwise `inconclusive` |
| tooling_present | `inconclusive` until authorization is confirmed; `malicious` if the tool's own traffic is itself an attack (for example it reached a victim) |
| authorized | `benign-authorized` |
| benign | `benign`, or `false-positive` when the trigger detection misfired |
| no_activity_found | `benign`, confidence capped as in the verdict rule, blind spots in `residual_uncertainty` |
| inconclusive | `inconclusive` |

Put the agentic label, class and confidence in the first `evidence_chain` claim so the verdict reads correctly on its own.

## Second-pass review (required for confirmed and likely)

A verdict of **confirmed** or **likely**, or any report that unconditionally recommends isolating or blocking a host, must be re-derived before delivery. The agent that built a conclusion is the worst judge of it, and this app has no reviewer agent, so do it as a deliberately fresh pass:

1. Make sure every deciding fact rests on a saved file (detection logs, record pages, metric values, `findings.json`, `timeline.csv`). No secrets or tokens in them.
2. Starting from those files and the window only, not from your draft: re-derive the deduplicated request counts, the connection counts, the window filter by `start_time` / `end_time`, signal E from `findings.json` and `timeline.csv` (not from your list of indicators), which signals fire and how strongly, the stage and tool thresholds, and the benign explanations. State the verdict that pass reaches.
3. Compare. Where the two disagree on a signal, a count or the verdict, resolve it from the raw evidence or report the disagreement and use the lower-confidence reading. Do not average.
4. Record it as `second_pass` (`ok`, `partial` or `skipped` with the reason). A skipped pass on a confirmed or likely verdict caps confidence at **medium**, stated in the summary.

Recommended, not required, for other verdicts.

## Output

Write the report with `investigation-reporting`: the **SOC investigation** template when the trigger was a detection, host or incident, and the **threat hunt** template for an environment-wide check (its outcome vocabulary maps `no_activity_found` to *No Evidence Found*). Fill the template's sections from the assessment, adding these where the template has no slot:

1. **Agentic verdict** beside the security verdict: label, class, confidence, and the signals that decided it.
2. **Coverage**: platform, firmware and build, which capabilities worked, whether TLS was decrypted, the window, unreadable detection properties, zeros that could not be verified, rate-limited or truncated queries, requests read against requests seen, and the second pass.
3. **Evidence by signal**: per signal, the detections (ID, type, time, offender/victim), record hits (counts, deduplicated), and metrics, with one timeline across signals.
4. **Affected hosts**: offenders, victims, and the likely operator host or hop point.
5. **Recommended actions** (when not benign): isolate or block the offender and its LLM API egress, rotate credentials it could have used (valid credentials are the main enabler), review victims for the persistence and lateral artifacts found, hunt the same indicators across the rest of the environment, and keep the capture for the security team. Any change on the console is a separate `./propose-action` the user approves.
6. **Gaps and next queries**: the console EQL for the user to run where this app could not query, and what each outcome would change.
7. **Autonomy indicators**, when the request is to list the evidence that an attack was autonomous or to find as many indicators as possible: one entry per distinct behaviour from signal E (and any A to D item), each with what was seen, host and protocol, the timestamps or counts that locate it, why a human operator would not do it that way, and the benign reading that was checked. One behaviour per entry; several records supporting the same habit are one indicator. Lead with patterns and timing, not single artifacts. State how much of the channel was read.

**Handling.** The report names real hosts, addresses and detections and says where the organization is exposed. Put a classification line at the top (ask the user for their label; otherwise "Sensitive - do not share outside the security team"). Say in the reply that it is sensitive and that host owners should be contacted by the security team, not by forwarding the report. `timeline.csv`, `findings.json` and packet captures hold attacker commands with credentials masked on a best-effort basis: keep them under `scratch/` and `evidence/`, never copy them to the workspace root, and review them before anyone shares them.

In the chat answer, give the agentic verdict, the security disposition, the confidence, and the two or three facts that decided it, in a few sentences. Do not repeat the report.
