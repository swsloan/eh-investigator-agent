# SNMP

What the native SNMP parser sees and what it misses, how its counts and records are oriented, and when `~snmp_*` records exist at all. Load this **before saying anything about SNMP traffic** — versions, managers and agents, counts or errors — or before writing an SNMP trigger.

---

## The native parser never sees SNMPv3

The built-in `snmp_client` / `snmp_server` metrics, the `SNMP_REQUEST` / `SNMP_RESPONSE` / `SNMP_MESSAGE` trigger events and the `~snmp_*` records carry **no SNMPv3 at all** — not discovery, not authNoPriv, not authPriv. So a zero for v3 there is a parser limit, not evidence that nobody uses v3, and a count of SNMP traffic from those sources is a count of v1 and v2c only. The Trigger API reference does not say so: its `SNMP` class has a `community` field and no v3 fields, and its events "run on every SNMP request".

SNMPv3 is visible only through a parser of your own on `UDP_PAYLOAD`, which still fires on traffic the native parser handles. That is trigger authoring — use the `extrahop-triggers` skill, and check how `UDP_PAYLOAD` assigns client and server roles before relying on them.

## `~snmp_*` records exist only when a trigger commits them

The `~snmp_request`, `~snmp_response` and `~snmp_message` types exist in the record catalogue, but nothing is stored until a trigger calls `SNMP.commitRecord()` on the native events — SNMP is not on the record-collection screen. An empty `~snmp_*` search therefore says nothing about the traffic until you know such a trigger is deployed (which this app cannot check — ask the user). When records do exist, they are a request/response pair: see `../../SKILL.md`, *Paired record types*.

## What the native counts and records get right, and wrong

- **v1 and v2c polls are exact.** Built-in request and response counts match the wire, and the records orient client (manager) and server (agent) correctly, with `version` as a string (`v2c`).
- **A trap counts on the sending agent**, as `snmp_server` `trap`: the agent is the "server" for notifications as well as for polls.
- **Informs are not counted** by the built-in metrics.
- **An error response can read as success:** a `notWritable` response can be reported as `noError`. Do not rule out failed sets from the native error field alone.
