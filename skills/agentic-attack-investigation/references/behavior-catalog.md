# Operator behaviour in the command channel (signal E)

Source: one investigation of an ARTEX-style campaign on one console (firmware 26.4, December 2026). In that case every ARTEX-literal check in signals A and B returned nothing, and all confirmed indicators of autonomy came from the content and timing of the commands the operator sent. Examples below are invented. Thresholds are starting points; tune them per environment.

Signal E asks how the operator behaves, not which tool it used. An attacker can change a User-Agent in one line. It cannot easily change how fast it decides, how it formats commands for itself, or how it recovers from errors.

## 1. Find the command channel

A command channel is any path that carries the operator's instructions to a foothold host and returns output. Look for it in this order:

1. **Webshell over HTTP.** `~http` records to the foothold where one script path receives many requests with a `query`, or many POSTs, from one client. Typical lead-ins: a file-upload endpoint (`reqFilename` on a POST), then requests to the uploaded file. Read `query`: a parameter holding a shell command is the channel.
2. **Remote execution protocols.** `~rpc_request` with `commandLine` (WMI `ExecMethod`, service creation), `~wsman` with `commandLine`, the `command` property on `impacket_wmiexec`, `remote_service_launch_attempt_run_lolbas` and similar detection log entries.
3. **Interactive sessions** (SSH, RDP): no command content. Timing only: `~ssh_tick`, `~rdp_tick`, flow timing.

The executor is often outside the network and reaches the foothold through a gateway, reverse proxy or NAT. The same request then exists twice with different addresses: client = external IP on the outside (often the only side where TLS is decrypted), client = gateway on the inside. Resolve every address the gateway owns before querying, extract both sides, and say which side each figure comes from. Do not add the two together.

Look back at least seven days on the channel's path and on the foothold. Earlier sessions often exist, from other source addresses. A counter in file names that keeps increasing from one session to the next (in the source case i208 and i237 on one day, i266 to i340 the next, from a different address) ties the sessions to one running instance; record it, and do not count each session's copy of the same habit as a separate indicator.

## 2. Extract all of it

Sampling is the main way this signal is missed. In the source case a targeted sample of about 80 records out of several hundred missed client stacks and credential forms that a full read would have shown.

- **Collect every page through excli.** `./excli-interface search_records` with `types: ["~http"]`, the window, `limit: 1000`, and a filter on the foothold (`serverAddr = <foothold ip>`, plus `clientAddr` or `uri ~ <path>` to narrow), once per side of a gateway. Save each page raw under `evidence/records/agentic/`, unwrap it to `scratch/agentic/`, and keep going until a page comes back short. On RevealX 360 `offset` is refused and each query returns at most 1000 records, so when a page is full, split the window in half and query each half, until every slice fits in one page (records include both window ends, so start the second half 1 ms after the first ends). On Enterprise, page with `next_offset`. Then `python3 -I <skill>/scripts/command_channel.py load scratch/agentic/http-*.json --out scratch/agentic/rows.jsonl`. Its output gives `records`, `requests` and `sensor_duplicates`; compare `requests` with the device's `http_server` request count for the window and put the fraction in Coverage.
- **Reconcile the two sides of a gateway, host by host, then merge them.** Raw totals are not comparable: the outside copy also holds the executor's requests to every other site behind the same external address. In the source case the outside copy held 786 requests against 455 inside, but for the foothold's own host name it held 370. Filter both sides to the same `host`, then run `python3 -I <skill>/scripts/command_channel.py merge inside.jsonl outside.jsonl --host-contains <host> --out union.jsonl` and analyse the union. Each copy can miss requests the other has, so neither is the primary record: in the source case 295 requests were on both sides, 160 inside only and 75 outside only (530 in the union, 283 commands). Every row in the union is marked `side: both | inside | outside`.
- **Explain the misses before you believe either copy.** First check the device's own `http_server` request count for the window: if it equals the record count, the records are complete relative to what the sensor saw, and the misses are upstream of the sensor. Then pull packets for a short stretch where the two copies disagree and count, per direction, client SYNs against server SYN-ACKs. In the source case the outside leg was balanced (34 and 34) while the inside leg showed 11 client SYNs against 24 SYN-ACKs: the mirror feeding the inside leg dropped part of the gateway-to-foothold direction. A shortfall of that kind is feed loss, not a second source; a balanced capture with requests missing from the records points to decryption or parsing instead. Check for a second external source address as well before settling it.
- **Plaintext leg: rebuild it from packets too.** Where one leg is plaintext HTTP and the packetstore holds it, `python3 -I <skill>/scripts/pcap_http.py evidence/packets/<capture>.pcap --server-port 80 --out-dir scratch/agentic/pk/` rebuilds every request it can from the capture: method, path, body size, uploaded files (saved with mode 0600, with SHA-256) and response sizes. The packetstore has its own feed, so it misses different requests: in the source case it held 466 requests, 30 of them in neither record copy, and lacked 94 that the records had. It is also the only source for **POST bodies** (records carry none: two commands, of 26 KB and 2.6 KB of script, arrived as POST bodies and were invisible to the record extraction), **uploaded file contents**, and **command output**. With output, test what the operator did with it: count commands that use a path or address first seen in an earlier response and in no earlier command, and the delay from that response (source case: 18, median 2.6 s). Never print payloads into the conversation; they hold the operator's commands and the credentials it dumped.
- **Never read the channel into the conversation.** Records are about 1 KB each with no field selection. Count them with `jq` or the script, never by reading them; if a full collection cannot be finished (rate limits, a recordstore outage), read by time slice with a `query exists` filter, keep a count of records read against the `http_server` request count, and state that fraction in Coverage.
- Then: `python3 -I <skill>/scripts/command_channel.py analyze scratch/agentic/rows.jsonl --out-dir scratch/agentic/cc`. It writes `cc/timeline.csv` (one row per request: start, end, gap since the previous response, response time, channel, sizes, User-Agent, redacted command) and `cc/findings.json` (one block per behaviour below, with counts and examples).

`timestamp` on an `~http` record is the end of the transaction. The request was sent at `timestamp - processingTime`. The script uses that; do the same when working by hand, or a 45-second command looks as if it started 45 seconds late.

### Redaction

Commands carry passwords, hashes and API keys in clear text. The script masks them as `<redacted:N>` in two passes when it builds rows:

1. Patterns: `user:secret@host`, quoted `"user:secret"` pairs (but not `"host:port"`), `-u user:secret`, `-p` / `--password` / `-hashes` values (a bare `-p` only where the command uses it for a password, so `cp -p`, `mkdir -p` and `ssh -p` are left alone), MySQL's attached `-pSECRET`, `password=` form fields, `"password":"..."` JSON fields, `Authorization` and API-key headers, `K=` / `TOKEN=` style assignments, 32-hex strings and key-shaped tokens (`name_live_...`, `name_sk_...`).
2. Literals: every value masked in one command is then masked wherever else it appears in any command. A password usually shows up in several syntaxes, so catching one is enough.

This is best effort, and it has failed before: on its first run against real data the pattern pass missed form fields, JSON bodies, bearer headers and a key assigned to a one-letter variable. The output reports `secrets_masked`; a value of 0 on a channel that plainly uses credentials means the patterns missed. Before sharing `timeline.csv` or quoting a command, search it for the account names you know and read what follows them. Name the account, never the secret.

## 3. Behaviours to test

Each row is one candidate indicator. `findings.json` key in the last column; "manual" means read `timeline.csv`.

| Behaviour | What it looks like on the wire | Why a person does not do this | Check for a benign reading | Key |
|---|---|---|---|---|
| Decides faster than the output can be read | A different command arrives under 3 s after a response of several hundred bytes or more; runs of 5+ commands under 1 s apart | Reading the output and composing a multi-stage pipeline takes longer than the gap | A script replaying a fixed list. Tell them apart: later commands use values that only appeared in earlier output | `fast_after_output`, `bursts`, `think_time` |
| Parallel workstreams | Long-running requests on different shells overlap; different goals (mapping, privilege escalation) at once | One operator works one thread | Two human operators. Look for the same naming scheme and client stack on both | `parallel_overlaps` |
| Step-counter file names | Uploaded shells and scripts named `<letter><number>_<role>` with the number rising through the session; a new shell per sub-task | A person uploads one shell and reuses it | A toolkit with numbered payloads. Roles that track the task in progress point to an agent | `step_counter_names`, `channels` |
| Rewrite loops | The same file name uploaded again seconds later with a different size; new scripts arriving at tens to hundreds of bytes per second since the last upload | Sustained typing is about 5 characters per second | Files prepared in advance. Rates are computed only when uploads are under 30 s apart | `rewrite_loops`, `authoring_rate` |
| Commands written for a machine reader | Labelled section headers (`echo "== x =="`), `2>/dev/null \|\|` fallbacks to a second tool, output capped with `head`/`tail`, `timeout N` wrappers, exit code echoed | A person reads the terminal and does not need delimiters or a byte budget | Report-generating scripts. Look for the same grammar on ad-hoc one-off commands | `machine_reader_grammar` |
| Fixed-sleep launch and poll | `nohup ... & sleep N; head log` in one request; response time equals N | A person watches the job | Cron-style wrappers | `scripted_sleep` |
| Fix and retry | A near-identical command on the same shell within a minute of a short or error response, with one argument corrected | The diagnosis and rewrite are faster than a person troubleshooting | A typo corrected by hand: check the gap and the size of the change | `fix_and_retry` |
| Reads its tools' source or help | `grep` over a tool's `.py` source, `add_argument`, `--help`, shortly before using that tool with unusual arguments | Operators know their tools or read documentation off-host | An unfamiliar operator. Combine with the gap to the next use | `self_debugging` |
| Control tests | The same request repeated with deliberately invalid credentials or none, labelled as such | Operators read the status code and move on | Scanner auth checks | `control_tests` |
| Generation artifacts | A no-op loop, a half-finished word list, or words such as "? no" inside a command, followed at once by the corrected form | A person would delete the mistake before sending | Review each hit by hand; the pattern list is small | `generation_artifacts_for_review` |
| Base64-wrapped commands | `echo <blob> \| base64 -d \| bash`, appearing after commands with heavy quoting; a second, different blob seconds later | The wrapper solves a quoting problem that single-string tool calls have and terminals do not | Obfuscation by a human toolkit. The seconds-later corrected blob is the distinguishing part | `base64_wrapped` |
| Orientation preamble | The first command on each new shell is `id`, `hostname`, `whoami`, `uname` or `date`, although the host is already known | A person who has been on the host for an hour does not re-check it | Habit. Count shells with the preamble against all shells | `orientation_preamble` |
| Inventory, then self-written tools | Checks for installed tools, then uploads and runs its own script for a missing one (a protocol client, a port sweep) | Operators bring a toolkit or install a package | Restricted environments force this on humans too; speed of authoring separates them | `tool_inventory`, `runs_uploaded_scripts` |
| Templated lists replayed | The same list of paths, ports or names used in loops against different targets, or extended by a few items seconds later | A person explores each target | Wordlist tools. A short, hand-sized list reused verbatim is the pattern | `reused_word_lists` |
| Exhaustive recombination of secrets | One loop trying every harvested secret with every plausible account name, across systems the secrets do not belong to; the same hash tried in domain and local forms | A person tries the likely pair first | Password-spraying tools use large lists, not a cross-product of what was just found | `credential_permutation` |
| Cleanup with verification | Deletes its own files, echoes the exit code, then checks package or file integrity | Operators rarely verify teardown | Disciplined red teams do. Ask about authorization (Step 4) | `cleanup` |
| Mixed client stacks | One source address using curl, a scripting-language HTTP library, a Go client and a browser identity in the same minutes | One operator uses one or two tools at a time | NAT in front of several people | `client_stacks` |
| No dwell time | Time from first request to code execution, to first credential use, to domain admin; longest silence in the session | People pause to read, plan and rest | A rehearsed operator. Use with other rows, not alone | `tempo` |

## 4. Sweep the foothold's own traffic

After the foothold, the executor acts through that host. Pull all of it, not targeted lookups: collect every record type where the foothold is a participant with `./excli-interface search_records` filtered on `.ipaddr = <foothold>` (one or two record types per query, `~flow` separately, the window split as above), unwrap the pages, run `python3 -I <skill>/scripts/host_activity.py load scratch/agentic/host-*.json --ip <foothold> --out-dir scratch/agentic/host`, then `python3 -I <skill>/scripts/host_activity.py analyze scratch/agentic/host --commands scratch/agentic/union.jsonl` writes `host/timeline.csv` and `host/summary.json`: counts by type, peer and operation, errors, every account with its first and last use, per-peer pacing, fan-out per minute, and the first command naming each account against its first use on the wire. Run the window past the end of the command channel; what the foothold did afterwards is part of the answer.

Device-scope metrics answer what the records take longer to show: on each host the foothold touched, `net_detail` `bytes_in`/`bytes_out` keyed by peer carry the authenticated user, so one query per victim shows which accounts the foothold used against it and how many bytes the sensor counted. Bytes are not a transfer until the records say what carried them: in the source case about 29 MB counted from the file server to the foothold as `administrator` turned out to be some 108,000 SMB requests in three and a half minutes, half of them failed opens of a remote-execution output file, not a file copy. Sum `transfers_by_resource` from `host_activity.py` before you call it exfiltration. Compare `net` totals with the same hours seven days earlier, and look for a host that went quiet.

Then read each record type for the same habits:

- **LDAP** (`~ldap_request`): the same bind, root DSE read and schema read repeated on a new connection every few seconds means a library script launched once per step. Record the bind methods tried in sequence (anonymous, NTLM, simple) and `searchFilter` values.
- **SMB** (`~cifs`): `user`, `share`, `resource`, `method`. Which files were read, by which account, and how long until a credential found there was used elsewhere.
- **RPC and WMI** (`~rpc_request`): `interface`, `operation`, `user`, `commandLine`. Impacket's wmiexec writes output to a file named with an epoch timestamp; that gives the exact launch time of each command.
- **Kerberos, NTLM**: the count of failures before the first success. Few or none means harvested credentials, which is the usual agent profile.
- **DNS and TCP**: device-scope `dns_client` and `tcp` metrics at 30-second grain show scan and enumeration bursts; attribute each burst to the command that caused it in `timeline.csv`.
- **Databases** (`~db`): errors per request in a burst, and the account names tried.

The time between a secret appearing in one protocol (a file read, a config dump) and its first use in another is an indicator in its own right. Record it for every credential.

## 5. Read beyond this list

Section 3 is what one campaign looked like. Treat it as a floor. In the source case a fresh investigator following this file returned one indicator per row and one more; a person reading the same commands closely found several times as many. The difference was reading, not tooling.

After the checks in section 3, read `timeline.csv` in order (SKILL.md, signal E, step 5 gives the slices and the questions). Look for habits in four places the table does not cover well:

- **Sequence.** What always precedes or follows what. A person varies the order; a planner repeats it.
- **Self-management.** How the operator handles its own output, state and mistakes: saving and re-reading, counting matches before printing them, masking values, checking its own exit codes, verifying its own cleanup.
- **Omissions.** What never appears: typos and their corrections, editors, interactive prompts, tab-completion fragments, long pauses after long output.
- **Uniformity.** Identical timeouts, the same label wording, the same option order, names that follow a scheme, across hours and across hosts.

Record each recurring habit with three or more instances and its benign reading. Add confirmed ones to section 3 for the next investigation, with the date and firmware.

## 6. Writing an indicator

One behaviour per indicator. State: what was seen, the host and protocol, the timestamps or counts that let someone find it again, and why a person would not do it that way. Lead with the pattern, support it with two or three specific records. A list of single artifacts is weaker than one described habit that recurs.
