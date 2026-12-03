# Outcome Fields By Record Type

**Every protocol interaction you characterise — benign or malicious — gets its
outcome field read.** "The connection happened" is not a finding. "47 succeeded
and 3 faulted" is. Failed operations inside an interaction you are about to call
authorized are the most common thing a verdict overlooks, and they are one
summary away.

Each record type resolves outcome in its own field, under its own name, in its
own shape. Read the one that belongs to the type you queried with
`search_records`.

| Record type | Outcome field | Failure looks like | Read it with |
| --- | --- | --- | --- |
| `~http` | `statusCode` | 4xx / 5xx | `null` is **no response recorded**, not success; expect a substantial null share in ordinary traffic. A 2xx says the server answered, not that the client got the body: where delivery matters, check `isRspAborted` and `rspBytes` against the expected size |
| `~ldap_response` | `error` | a non-null name — `insufficientAccessRights`, `invalidDNSyntax` | `method` (`BindResponse`, `SearchResultReference`), `dn`. `saslBindInProgress` is a normal mid-handshake state, not a failure |
| `~kerberos_response` | `error` | a `KDC_ERR_*` name | `msgType`, `sNames`. Which errors are actionable and which are routine: `../../extrahop-health-check/references/playbooks.md` |
| `~cifs` | `statusCode` | non-zero | `method` for the operation (`SMB2_READ`, `SMB2_WRITE`), `share`, `resource` |
| `~wsman` | `rspAction` | the WS-Man **fault action URI** (`…/wsman/fault`) | `reqAction`, `commandLine`, `operationId`. A URI, not a status code — a fault will not match a numeric comparison |
| `~ssl_open` / `~ssl_close` | `isAborted` | `true` | **Not diagnostic alone.** Aborted sessions are a large minority of ordinary TLS — measure the base rate over a quiet window on the same objects first |
| `~rpc_request` / `~rpc_response` | **none** | — | No error or status field on either. See below |

Confirm any row against the deployment before leaning on it: query the type with
`limit: 1` and read the field names off the returned record
(`./unwrap <file> | jq -r '.records[0]._source | keys_unsorted'`).

## Where There Is No Outcome Field

`~rpc_*` records carry `interface`, `operation`, `user`, `authType` and
`encryptionProtocol` — and nothing that says whether the call returned
successfully. Reasoning "the error field is null, so it worked" reads a field
that does not exist, and the platform will not say so.

Establish RPC outcome from its neighbours instead:

- **The paired response.** Compare request and response counts grouped by
  `interface` and `operation`. They pair almost exactly, operation by operation,
  so a **material** gap is the observable failure; a delta of one or two is the
  window boundary.
- **The authentication records around it.** A `~kerberos_response` or
  `~ldap_response` error in the same window on the same pair is often why the
  call did not proceed.
- **What followed.** An operation that only makes sense after a successful one —
  a replication pull after a bind, a file read after a tree connect — is evidence
  the earlier one returned.

Say which of these you used. "The DRS bind succeeded" sourced from a paired
response count is a different claim from one sourced from a field, and only one
is checkable by the next analyst.

## Layered Protocols Give Two Independent Reads

WinRM rides HTTP, so a WS-Man fault has a matching 5xx on the same port, and any
401s are visible only at the HTTP layer. Prefer agreement across two layers over
a single field, and treat a mismatch as its own question rather than picking the
more convenient layer.

⚠️ **An interaction that fails authentication leaves no application-layer
record**, so absence of records is not evidence the protocol was never
attempted. The application-layer record is written when a session is
established; where authentication is refused, there is no session. HTTP 401s on
the remote-management port can appear with **zero** `~wsman` records.

Querying `~wsman` for lateral movement and finding nothing is consistent with
*no attempt*, *an attempt that was refused*, and *the record type not being
produced here at all*. **To ask whether a protocol was attempted, ask one layer
down:** HTTP for a refused login, and TCP metrics or packets for a refused or
unanswered connection — never `~flow`. A SYN answered with a reset, or not
answered, leaves no `~flow` record, while the `tcp_detail` metrics
`syn_unanswered_out` / `syn_out_no_conn` (keyed by peer) and
`syn_unanswered_out_by_port` count it (`search_metric_catalog`, then
`execute_metric_query`).

## An Empty Outcome Split Is Usually The Wrong Field

Reading an outcome field that does not belong to the queried type returns
**nothing, with no error** — the trap and its one-call defence are under
*Records* in `../../extrahop-excli/references/core/querying.md`. An empty
summary by an outcome field means *check the field name first*, never *every
operation succeeded*.
