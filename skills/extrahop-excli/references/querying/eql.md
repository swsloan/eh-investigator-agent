# EQL

Load before writing an EQL query. The other query mechanics are in `../core/querying.md`; the excli-specific discovery commands (`get_eql_syntax`, `get_eql_schema`, `get_eql_fieldvalues`) are in `../../SKILL.md`, *Participants and properties now come from EQL*.

The ExtraHop Query Language is the platform's most capable query interface and the only way to group or summarize server-side. **Through `./excli-interface` it reaches two surfaces only: detection logs (`search_detectionlogs`) and network users (`search_networkusers`).** EQL over **records** and over **devices** is REST-only on the appliance (`POST /search/eql/records`, `POST /search/eql/devices`), and this app brokers no REST — `search_records` has no `eql` parameter. So a server-side record census (`| summarize count() by type`) is not available here: build record counts client-side from bounded `search_records` pulls (with `jq`), or answer the census question from keyed `_detail` metrics, which usually costs less (`../core/querying.md`). Say so when a figure would have come cheaper or more completely from records EQL.

## The two surfaces you have

| Surface | Tool | Notes |
|---|---|---|
| **Detection logs** | `search_detectionlogs` | The per-observation rows behind aggregated detections — and the only source of a detection's participants on this CLI. `summarize` works: the only server-side aggregation this app has. ⚠️ Read the window before quoting a count (below). |
| **Network users** | `search_networkusers` | User-centric view. **No `summarize`, no `select`** — both are rejected with `400 "The EQL query is invalid."`. Filter and `sort by` only; count client-side. Most of its fields are `microsoftEntra*` attributes, populated only where that integration is configured. |

`get_eql_schema` (`resource: "detectionlogs" | "networkusers"`) is the best machine-readable discovery surface the appliance offers — every queryable field with name, display name, type and sortability, plus the full operator list. ⚠️ **Some listed fields are filter-only**: flagged `is_filter_alias: true` (`application`, `device`, `hostname`, `ip`, `username`), they filter but `select` rejects them with `400 "Unknown field: <name>"`. `get_eql_fieldvalues` only accepts fields whose schema entry has a `values` object with source `api` (on detection logs that is `detectionType` alone). Use the schema instead of guessing field names.

**The request field is `eql`**, not `query` — `400 "You must specify the eql field."`. `limit` and `offset` are body parameters; the `limit` *statement* inside the query string is not supported (`400 "The specified EQL query is invalid."`).

## The window — read the tool help on this build

**Check `./excli-interface search_detectionlogs -help` for the window parameter names before the first call of a session.** The upstream skill (written against exmcp 0.0.208) says both EQL searches are windowed by `active_from` / `active_until`, **default to the last six hours** when neither is sent, and silently ignore `from` / `until`. This app pins excli **0.0.161**, whose response shape differs (`../../SKILL.md`, *Response shapes and limits*), so the help text on this build is the authority. Whatever the parameter names, the rules below hold for the windowed surfaces:

- **Read the echoed time range before reporting any count.** Nothing else in the reply hints that older entries exist.
- ⚠️ **A predicate cannot widen the window.** `startTime > <24h ago>` inside a six-hour default window returns no more than the window holds. Put the bound in the window parameter.
- ⚠️ **An end bound on its own can search all history** — with no start, the start defaults to the epoch, not to six hours earlier.
- ⚠️ **An unrecognised window key is silently ignored** and the default window is searched at HTTP 200.
- **The window matches entries *active* during it**, not entries that started in it. An observation that began days earlier and is still running is included.

## Query form

**A filter expression first, then optional statements:**

```
<filter expression> | summarize <fn>() by <field>[, <field>]
```

There is **no `filter` keyword** — writing one is a parse error ("mismatched input 'filter'"). On detection logs the expression opens with any bare field predicate: `detectionType exists | summarize count() by detectionType`.

**The filter expression is optional; the pipe is not.** `| summarize count() by detectionType` — nothing before the pipe — runs. Without the leading `|`, `summarize count() by …` is a parse error, and so is a bare word such as `http | …`.

**`<field> exists` is the match-everything predicate** — which makes a *control* query cheap, and worth one extra call before reporting any number as scoped. Run the same `summarize` with `detectionId exists` in place of your filter, over the same window, and compare: identical counts mean your filter narrowed nothing. ⚠️ **The control must carry the same window you meant to ask about** — leave it off and both queries silently cover the default window, agree with each other, and certify the wrong period.

Statements are `|`-separated in the fixed order `summarize | sort | limit`, with `select` **last** — out of order is a parse error. `select` cannot follow `summarize`. `select` works on detection logs; on network users it is rejected.

```bash
mkdir -p scratch evidence/detections
cat > scratch/dlog-participants.json <<'EOF'
{"eql": "detectionId = 12345 | summarize count() by offenderAddr, victimAddr", "limit": 1000}
EOF
./excli-interface search_detectionlogs -json "$(cat scratch/dlog-participants.json)" > evidence/detections/12345-participants.json
```

(Add the window parameter the `-help` output names, set to the detection's start.)

## Aggregation

**A `by` clause is mandatory.** Bare `summarize count()` fails — *"mismatched input 'end of query' expecting 'by'"*. Multiple group-by fields work.

**One function per query.** `count(), sum(x) by …` fails to parse. Detection logs support `count()`, `sum()` and `distinct_count()`; network users support none.

**`timestamp` is not aggregatable**, and the rejection reads like a typo (`invalid aggregation field 'timestamp'`). For ordering by time, drop the `summarize` and use `sort by <field> desc | limit N`. **There is no time-bucketing operator** — a time series comes from metrics with a `cycle`, or from rows bucketed client-side.

**You cannot sort by the computed column** (`Unknown field: count`). Sort aggregation output client-side. The detection-log result key is literally **`"count()"`**, parentheses included — `{"detectionType": "abnormal_s3_upload", "count()": 2}` — so `jq '.results[] | .["count()"]'`.

**What `total` counts depends on the query** (where the build returns one): on a plain query it is the matching row count regardless of `limit`; on a `summarize` query it is the number of **groups**, not matching rows.

## Operators

`=` `!=` (case-insensitive) · `==` `!==` (case-**sensitive** string) · `~` `!~` (contains) · `>` `<` `>=` `<=` · `in` `!in` `in=` `!in=` · `exists` / `!exists` (postfix: `uri !exists`, not `not exists`) · `startswith` · `endswith` · `matches` / `!matches` (regex) · `not (…)` · nested parens · CIDR operands (`offenderAddr = "10.0.0.0/24"`) · the `.ipaddr` special field. Address fields take CIDR and reject `~` with a 400.

⚠️ **There are no wildcards.** `"host*"` and `"*corp*"` match the `*` literally and return zero at HTTP 200 — a wildcard query reads as "no activity". Use `startswith`, `endswith`, `~` with a plain substring, `matches`, or CIDR.

**Not every operator has a `!` form.** `!startswith` and `!endswith` do not exist; on detection logs they return a bare `"The specified EQL query is invalid."`. Negate with `not (field endswith ".invalid")`.

**Bare `==` against a numeric needs a quoted operand** — `statusCode == "200"` — or use `=`. The `.any` full-text field rejects `=`.

## Reading the result

**Read the bottom of a `summarize`, not just the top.** In high-volume telemetry the interesting row is usually the smallest one. Each of these is a required follow-up rather than noise:

- a group of n = 1–3 where the rest of the distribution is orders of magnitude larger;
- an offender, victim, detection type or user present in the incident window and absent from the baseline window;
- a value you have not seen this object produce before.

A singleton that came back is real; a group cap can drop others, so the *absence* of one proves nothing.

⚠️ **Size the `null` group before quoting any share.** Rows whose grouped field is unset come back as a group with that field `null`, and it can be the largest group. A `by <field>` census covers only the rows that carry the field: read the null group and say what the denominator was.

⚠️ **A grouped or paged result can be capped without saying so.** Grouped EQL output is capped at 1000 groups on the appliance's EQL surfaces, with nothing in the response admitting it; treat exactly 1000 groups (or exactly your `limit` rows) as a ceiling, not a count, and use `distinct_count(<field>)` to measure the real cardinality in one call. A page exactly `limit` long means more may exist — page with `offset` (or `next_offset`, where this build returns it) until a short page proves the end. A share computed over capped groups is inflated; take the denominator from an ungrouped count.

⚠️ **`offenderId` is not a device id when `offenderType` is `ipaddr`** — see `../interfaces/known-defects.md`.
