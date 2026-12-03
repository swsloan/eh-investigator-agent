# Records

Record classes, and how `~flow` records actually behave. Load this **before
reading flow-record counts, timings or totals**. Query mechanics for
`search_records` are in `../core/querying.md`, *Records*.

## Main record classes

- Flow records (`~flow`): L3/L4 connection metadata — participants, ports, bytes, duration, timing, and connection context. **One record per direction, reporting cumulative totals for a connection.** See *Reading flow records* below; the semantics are unlike the other classes and are easy to misread.
- Mid-layer records: TLS handshake details, cipher suites, certificate metadata, and similar non-application context.
- L7 transaction records: protocol-specific transaction data. Some protocols split request and response records (the paired types in `../../SKILL.md`, *Paired record types*); others collapse a transaction into one record. Each describes **one operation**, carries a point-in-time `timestamp` (no `first`/`last`), and **many of them ride a single connection** — a busy SMB or NFS mount can put hundreds of thousands of transactions on one flow.

## Reading flow records

Everything in this section applies to **`~flow` records only**. Transaction and mid-layer records behave the way an analyst expects: a query window that means what it says, and a `timestamp` that is normally the time of the event. The exception is an aborted record (`isRspAborted` / `isReqAborted`): its timestamp is when the record was committed, at the flow's emission or close, which can be long after the request — an aborted streaming POST can be stamped many minutes after its packets were sent, at its `~flow` record's timestamp.

**Emission is periodic, not per-event.** A flow record is written when the connection closes, and every *N* seconds while it stays open. `N` is the publish interval — default 30 minutes, minimum 60 seconds, configurable per sensor. The authoritative description is the `FLOW_RECORD` section of the Flow class in the `extrahop-triggers` skill (`../../../extrahop-triggers/references/trigger-api/classes/general/flow.md`). Three consequences:

- **`first` is the connection start; `last` is "as of this emission"** — not the connection's end. So a record's `first`/`last` span grows without bound on a long-lived connection, and can reach hours or days.
- **`pkts` and `bytes` are running totals.** Several records share one `flowId` with a common `first` and an advancing `last`. **Never sum them** — that inflates by the number of emissions.
- **A query window selects on emission time, not on when the traffic happened.** A record returned for "the last 10 minutes" may describe a connection that started days earlier. For transaction records there is no such gap.

**One record per direction.** A normal bidirectional flow produces two records, and each carries only its own direction's totals. The directions are often wildly asymmetric, so reading a single record as the connection's traffic can be off by an order of magnitude — not merely by half.

**So the connection total is a two-step rule:** take the *latest* record for each direction, then add the two directions. Never sum across emissions, and never read one record as the whole connection.

**Flow-record counts are not a coverage signal.** Because the publish interval is per-sensor configurable, two sensors watching the same connection can emit a different number of records for it. Comparing record *counts* across sensors measures their intervals, not their visibility.

**A missing flow record does not mean missing traffic.** An active connection that has neither closed nor reached its publish interval has produced no record at all — up to the interval's length of live traffic with nothing written. Separately, traffic that is not a TCP/UDP connection (ARP, broadcast) never produces a flow record, though it does produce metrics and packets.

## Records on a console

**Record search federates, and each record carries its own sensor attribution.** The `appliance` field on a record holds the `appliance_uuid` of the sensor that produced it, so grouping rows by `appliance` gives per-sensor attribution with no extra call. Turning that uuid into a sensor *name* needs the console's sensor map (`GET /networks`), which is REST-only and not brokered by this app — report the uuid, or ask the user which sensor it is, rather than guessing a name.

**A search does not fail when a recordstore is unavailable** — it returns what the reachable ones hold, and the `search_records` envelope carries no completeness flag at all. Check a surprising zero with a broad unfiltered control: `../core/querying.md`, *Records*.

## Custom records

Triggers can emit custom records — useful when built-in protocol records miss a relevant field, or when retaining only a targeted subset reduces storage cost. Custom types have no `~` prefix.
