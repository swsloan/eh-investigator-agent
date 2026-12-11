#!/usr/bin/env python3
"""Pull and summarise everything a host did on the wire, across every record type (signal E, step 4).

command_channel.py reads the operator's HTTP channel. This script reads the foothold's own
traffic: LDAP, SMB, RPC/WMI, WSMan, Kerberos, NTLM, DNS, database, outbound HTTP and TLS, and
flows. It keeps one compact, redacted row per record and never prints record contents.

  load FILE [FILE...] --ip IP --out-dir DIR
      Build one compact row per record from saved results (./excli-interface search_records pages
      filtered on .ipaddr = IP, run through ./unwrap first). A busy host can hold tens of thousands
      of records in an hour (one SMB file copy is thousands), so pull one record type at a time and
      page with next_offset. Writes DIR/rows.jsonl.
  analyze DIR [--commands rows.jsonl]
      Write DIR/timeline.csv and DIR/summary.json: counts by type, peer and operation, errors,
      accounts with first and last use, per-peer pacing, fan-out per minute, and (with the
      command channel rows from command_channel.py) the first command that names each account
      against its first use on the wire. Prints counts only.

Rows are redacted with command_channel.redact on the way in. Redaction is best effort: review
before sharing, as for command_channel.py output.

Ported from the extrahop-agentic-attack-investigation skill (MIT, ExtraHop Networks) with the
upstream REST "extract" mode removed: this app has no REST passthrough.
"""
import csv
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from command_channel import redact, read_json, _MASKED  # noqa: E402

# Fields that carry no meaning for this analysis, or only size and transport detail.
DROP = re.compile(r"(L2Bytes|Pkts|RTO|ZeroWnd|Ttl|ttl|ja4\w*|^ex$|^flowId$|^application$|TimeTo\w+|"
                  r"Version$|^vlan|^isPipelined$|Chunked|Compressed|^client$|^server$|^sender$|^receiver$)")
ACCOUNT_FIELD = re.compile(r"^(user|userName|clientPrincipalName|cname|account|accountName|login|bindDn|domainUser|ntlmUser|"
                           r"effectiveName|offenderUsername|victimUsername)$", re.I)
NOT_ACCOUNT = re.compile(r"^(NT-PRINCIPAL|NT-SRV-INST|NT-UNKNOWN|NT-ENTERPRISE|NTLM|<ROOT>)$", re.I)
OP_FIELD = ("method", "operation", "opcode", "procedure", "interface", "msgType", "messageType", "qtype",
            "action", "command", "statement")
ERR_FIELD = re.compile(r"(error|rcode|statusCode|status$|isRspAborted|isReqAborted|result)", re.I)
STR_MAX = 300


def _addr(v):
    return v.get("value") if isinstance(v, dict) else v


def row_from_record(rec, ip):
    src = rec.get("_source", rec)
    t = src.get("timestamp")
    if t is None:
        return None
    a = _addr(src.get("clientAddr") or src.get("senderAddr"))
    b = _addr(src.get("serverAddr") or src.get("receiverAddr"))
    ap = src.get("clientPort", src.get("senderPort"))
    bp = src.get("serverPort", src.get("receiverPort"))
    f = {}
    for k, v in src.items():
        if k in ("timestamp", "clientAddr", "serverAddr", "senderAddr", "receiverAddr", "clientPort",
                 "serverPort", "senderPort", "receiverPort") or DROP.search(k):
            continue
        if isinstance(v, dict) and "value" in v:
            v = v["value"]
        if isinstance(v, list):
            v = [x for x in v if isinstance(x, (str, int, float, bool))][:20]
            v = ", ".join(str(x) for x in v)
        if isinstance(v, str):
            v = redact(v)[:STR_MAX]
        if isinstance(v, (str, int, float, bool)) and v not in ("", None):
            f[k] = v
    role = "client" if a == ip else ("server" if b == ip else "other")
    return {"_id": rec.get("_id"), "type": rec.get("_type") or src.get("_type"), "t": float(t),
            "a": a, "ap": ap, "b": b, "bp": bp, "role": role, "f": f}


class _PullError(Exception):
    def __init__(self, info):
        Exception.__init__(self, "pull failed")
        self.detail = info


def load(files, ip, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    got = {}
    for fn in files:
        j = read_json(fn)
        recs = j.get("records") if isinstance(j, dict) else j
        if isinstance(j, dict) and isinstance(j.get("body"), dict):
            recs = j["body"].get("records")
        for x in recs or []:
            got.setdefault(x.get("_id") or "n%d" % len(got), x)
    rows = [r for r in (row_from_record(x, ip) for x in got.values()) if r]
    rows.sort(key=lambda r: r["t"])
    _write(rows, out_dir)
    return {"records": len(rows), "by_type": dict(Counter(r["type"] for r in rows).most_common()), "out_dir": out_dir}


def _write(rows, out_dir):
    with open(os.path.join(out_dir, "rows.jsonl"), "w", encoding="utf-8") as f:
        os.chmod(f.name, 0o600)
        for r in rows:
            f.write(json.dumps(r) + "\n")


# ---------------------------------------------------------------- analysis
def iso(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _op(r):
    for k in OP_FIELD:
        if k in r["f"]:
            return "%s=%s" % (k, str(r["f"][k])[:60])
    return ""


def _err(r):
    out = []
    for k, v in r["f"].items():
        if not ERR_FIELD.search(k):
            continue
        if k == "statusCode" and isinstance(v, (int, float)) and v < 400:
            continue
        if v in (0, False, "0", "NOERROR", "success", "Success", "STATUS_SUCCESS", "KDC_ERR_NONE", ""):
            continue
        if isinstance(v, str) and re.fullmatch(r"(?i)(ok|success\w*|noerror|none|0x0+)", v):
            continue
        out.append("%s=%s" % (k, str(v)[:60]))
    return out


def _accounts(r):
    acc = set()
    for k, v in r["f"].items():
        if ACCOUNT_FIELD.search(k) and isinstance(v, str) and v and _MASKED not in v:
            for part in v.split(", "):
                p = part.strip()
                if 1 < len(p) < 120 and not re.fullmatch(r"[\d.:]+", p) and not NOT_ACCOUNT.match(p):
                    acc.add(p)
    return acc


def _short(acc):
    s = acc.split("\\")[-1].split("@")[0]
    m = re.match(r"(?i)cn=([^,]+)", s)
    return (m.group(1) if m else s).lower()


def _summary_text(r):
    keys = ("method", "uri", "host", "query", "qname", "name", "filename", "file", "path", "dn",
            "searchFilter", "user", "userName", "clientPrincipalName", "serviceName", "sname", "interface",
            "operation", "procedure", "statement", "commandLine", "command", "statusCode", "error", "errorCode")
    parts = []
    for k in keys:
        if k in r["f"]:
            parts.append("%s=%s" % (k, str(r["f"][k])[:120]))
    return "; ".join(parts)[:400]


def analyze(out_dir, commands=None):
    rows = []
    with open(os.path.join(out_dir, "rows.jsonl"), encoding="utf-8") as f:
        rows = [json.loads(x) for x in f if x.strip()]
    rows.sort(key=lambda r: r["t"])
    with open(os.path.join(out_dir, "timeline.csv"), "w", newline="", encoding="utf-8") as f:
        os.chmod(f.name, 0o600)
        w = csv.writer(f)
        w.writerow(["time_utc", "type", "role", "client_or_sender", "port_a", "server_or_receiver", "port_b",
                    "operation", "errors", "accounts", "detail"])
        for r in rows:
            w.writerow([iso(r["t"]), r["type"], r["role"], r["a"], r["ap"], r["b"], r["bp"], _op(r),
                        " | ".join(_err(r)), " | ".join(sorted(_accounts(r))), _summary_text(r)])

    peer = lambda r: r["b"] if r["role"] == "client" else r["a"]
    by_type = Counter(r["type"] for r in rows)
    by_peer = defaultdict(lambda: {"records": 0, "types": Counter(), "first": None, "last": None})
    for r in rows:
        p = by_peer[(peer(r), r["role"])]
        p["records"] += 1
        p["types"][r["type"]] += 1
        p["first"] = p["first"] or r["t"]
        p["last"] = r["t"]
    peers = sorted(({"peer": k[0], "this_host_is": k[1], "records": v["records"],
                     "types": dict(v["types"].most_common()), "first": iso(v["first"]), "last": iso(v["last"])}
                    for k, v in by_peer.items()), key=lambda x: -x["records"])
    ops = Counter((r["type"], _op(r)) for r in rows if _op(r))
    errs = Counter((r["type"], e) for r in rows for e in _err(r))
    acc = {}
    for r in rows:
        for a in _accounts(r):
            d = acc.setdefault(a, {"first": r["t"], "last": r["t"], "records": 0, "types": Counter(), "peers": set()})
            d["last"] = r["t"]
            d["records"] += 1
            d["types"][r["type"]] += 1
            d["peers"].add(peer(r))
    # pacing per (type, peer) where this host is the client
    pacing = []
    seq = defaultdict(list)
    for r in rows:
        if r["role"] == "client" and r["type"] != "~flow":
            seq[(r["type"], r["b"])].append(r["t"])
    for (ty, p), ts in seq.items():
        if len(ts) < 5:
            continue
        gaps = [(b - a) / 1000 for a, b in zip(ts, ts[1:])]
        pacing.append({"type": ty, "peer": p, "requests": len(ts), "median_gap_s": round(statistics.median(gaps), 3),
                       "under_100ms": sum(1 for g in gaps if g < 0.1), "first": iso(ts[0]), "last": iso(ts[-1])})
    pacing.sort(key=lambda x: -x["requests"])
    # fan-out: distinct peers this host opened to, per minute
    fan = defaultdict(set)
    for r in rows:
        if r["role"] == "client":
            fan[int(r["t"] // 60000)].add((r["b"], r["bp"]))
    fanout = sorted(({"minute": iso(m * 60000)[:16] + "Z", "distinct_peer_ports": len(s)} for m, s in fan.items()),
                    key=lambda x: -x["distinct_peer_ports"])[:15]
    # data moved per resource: which files or shares carried the bytes, by which account
    xfer = defaultdict(lambda: {"records": 0, "read_bytes": 0, "write_bytes": 0, "first": None, "last": None})
    for r in rows:
        f = r["f"]
        res = f.get("resource") or f.get("share")
        if not res:
            continue
        k = (peer(r), f.get("user", ""), str(res)[:160])
        d = xfer[k]
        d["records"] += 1
        size_in = f.get("rspSize") or f.get("rspBytes") or 0
        size_out = f.get("reqSize") or f.get("reqBytes") or 0
        if r["role"] == "client":
            d["read_bytes"] += size_in if isinstance(size_in, (int, float)) else 0
            d["write_bytes"] += size_out if isinstance(size_out, (int, float)) else 0
        else:
            d["read_bytes"] += size_out if isinstance(size_out, (int, float)) else 0
            d["write_bytes"] += size_in if isinstance(size_in, (int, float)) else 0
        d["first"] = d["first"] or r["t"]
        d["last"] = r["t"]
    transfers = sorted(({"peer": k[0], "account": k[1], "resource": k[2], "records": v["records"],
                         "bytes_to_this_host": int(v["read_bytes"]), "bytes_from_this_host": int(v["write_bytes"]),
                         "first": iso(v["first"]), "last": iso(v["last"])} for k, v in xfer.items()),
                       key=lambda x: -(x["bytes_to_this_host"] + x["bytes_from_this_host"]))[:40]
    per_min = Counter((r["type"], int(r["t"] // 60000)) for r in rows)
    busiest = [{"type": k[0], "minute": iso(k[1] * 60000)[:16] + "Z", "records": n} for k, n in per_min.most_common(15)]
    summary = {"records": len(rows), "window": [iso(rows[0]["t"]), iso(rows[-1]["t"])] if rows else None,
               "by_type": dict(by_type.most_common()), "peers": peers[:60],
               "operations": [{"type": k[0], "op": k[1], "count": n} for k, n in ops.most_common(80)],
               "errors": [{"type": k[0], "error": k[1], "count": n} for k, n in errs.most_common(60)],
               "accounts": sorted(({"account": a, "first": iso(d["first"]), "last": iso(d["last"]),
                                    "records": d["records"], "types": dict(d["types"]),
                                    "peers": sorted(x for x in d["peers"] if x)[:20]} for a, d in acc.items()),
                                  key=lambda x: x["first"]),
               "pacing": pacing[:40], "fanout_top_minutes": fanout, "transfers_by_resource": transfers,
               "busiest_minutes": busiest}
    if commands:
        with open(commands, encoding="utf-8") as f:
            crow = [json.loads(x) for x in f if x.strip()]
        for r in crow:
            r.setdefault("t", r.get("start", 0))  # command_channel.py rows carry start/end, not t
        crow.sort(key=lambda r: r["t"])
        names = {}
        for a, d in acc.items():
            names.setdefault(_short(a), d["first"])
            names[_short(a)] = min(names[_short(a)], d["first"])
        cmp_ = []
        for n, wire in sorted(names.items(), key=lambda x: x[1]):
            if len(n) < 4 or n.endswith("$"):
                continue
            hit = next((r for r in crow if n in (r.get("cmd") or "").lower()), None)
            cmp_.append({"account": n, "first_on_wire": iso(wire),
                         "first_named_in_a_command": iso(hit["t"]) if hit else None,
                         "command_before_wire_s": round((wire - hit["t"]) / 1000, 1) if hit else None})
        summary["accounts_vs_commands"] = cmp_
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        os.chmod(f.name, 0o600)
        json.dump(summary, f, indent=1)
    return {"records": len(rows), "types": len(by_type), "peers": len(peers), "accounts": len(acc),
            "errors": sum(errs.values()), "out": [os.path.join(out_dir, "timeline.csv"), os.path.join(out_dir, "summary.json")]}


# ---------------------------------------------------------------- cli
def _opt(args, name, required=False, default=None):
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            raise SystemExit("%s needs a value" % name)
        v = args[i + 1]
        del args[i:i + 2]
        return v
    if required:
        raise SystemExit("%s is required" % name)
    return default


def main(argv):
    if len(argv) < 2 or argv[1] not in ("load", "analyze"):
        print(__doc__)
        return 2
    cmd, args = argv[1], argv[2:]
    try:
        if cmd == "load":
            ip, d = _opt(args, "--ip", True), _opt(args, "--out-dir", True)
            if not args:
                raise SystemExit("load needs at least one file")
            out = load(args, ip, d)
        else:
            c = _opt(args, "--commands")
            if len(args) != 1:
                raise SystemExit("analyze needs exactly one directory")
            out = analyze(args[0], c)
        print(json.dumps(out))
        return 0
    except SystemExit:
        raise
    except Exception as e:  # never print a record or a message that may hold one
        info = getattr(e, "info", None)
        print(json.dumps(info if isinstance(info, dict) else {"error": "internal error", "type": type(e).__name__}))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
