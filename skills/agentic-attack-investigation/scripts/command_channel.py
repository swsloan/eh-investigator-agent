#!/usr/bin/env python3
"""Extract and analyse an attacker's HTTP command channel (signal E).

A webshell or other HTTP command channel carries every command the operator sent,
with timing. This script turns the ~http records for that channel into one compact,
redacted row per request and computes the behaviour checks in
references/behavior-catalog.md. It never prints commands; examples go to files.

  load FILE [FILE...] --out rows.jsonl
      Convert saved record results (any JSON holding {"records": [...]}: ./excli-interface
      search_records pages, run through ./unwrap first) into one row per request.
  merge INSIDE.jsonl OUTSIDE.jsonl --out union.jsonl [--host-contains NAME]
      Join the copies seen on each side of a gateway into one row per request, marking requests
      seen on one side only. Either copy can miss requests; analyse the union.
  analyze rows.jsonl --out-dir DIR
      Write DIR/timeline.csv and DIR/findings.json; print counts only.

Rows are redacted on the way in (load), so rows.jsonl, timeline.csv and
findings.json hold masked credentials. Redaction is best effort: read
"Redaction" in references/behavior-catalog.md before sharing any of these files.

Ported from the extrahop-agentic-attack-investigation skill (MIT, ExtraHop Networks). This app
has no REST passthrough, so the upstream "extract" mode (a REST pull) is removed: collect the
pages with ./excli-interface search_records and pass them to "load".
"""
import base64
import csv
import difflib
import json
import os
import re
import statistics
import sys
import urllib.parse
from datetime import datetime, timezone

# ---------------------------------------------------------------- redaction
_HEX32 = re.compile(r"\b[0-9a-fA-F]{32}\b")
_TOKEN_AT = re.compile(r"([\w.\\/$-]{2,}):([^\s\"']*@[^\s\"']*)")
_QUOTED_PAIR = re.compile(r"(\"|')([\w.$\\/-]{2,}):([^\"'\s]{4,})(\"|')")
_CURL_U = re.compile(r"((?:^|\s)(?:-u|--user)\s+[\"']?[^\s\"':]+):([^\s\"']+)")
_FLAG = re.compile(r"((?:^|\s)--?(?:p|pass|password|hashes|aesKey|secret|token|key)(?:=|\s+)[\"']?)([^\s\"']+)")
_KEYLIKE = re.compile(r"\b((?:[A-Za-z0-9]+[-_])*(?:sk|pk|key|token|live|test|secret|api)[-_][A-Za-z0-9_-]{10,})\b")
_FIELD = re.compile(r"((?:password|passwd|pwd|pass|secret|client_secret|token|api[_-]?key)=)([^\s\"'&\;]+)", re.I)
_JSON_FIELD = re.compile(r"((?:password|passwd|pwd|secret|client_secret|token|api[_-]?key)\\?[\"']\s*:\s*\\?[\"'])([^\"'\\]+)", re.I)
_HEADER = re.compile(r"((?:Authorization|Proxy-Authorization|X-API-Key|X-Auth-Token|Api-Key|Cookie)\s*:\s*(?:Bearer\s+|Basic\s+|Token\s+)?)([^\s\"'\;]+)", re.I)
_VAR = re.compile(r"(\b(?:P|PW|PWD|PASS|PASSWORD|SECRET|TOKEN|KEY|K|T|APIKEY|API_KEY)=[\"']?)([^\s\"';$/][^\s\"';]{5,})")
_HOSTLIKE = re.compile(r"(?:\d{1,3}\.){3}\d{1,3}|[\w-]+(?:\.[\w-]+)+")
_MYSQL_P = re.compile(r"(\b(?:mysql|mysqldump|mysqladmin|mariadb)\b[^|;&\n]*?\s-p)([^\s\"']{3,})")
_PORTPATH = re.compile(r"\d{1,5}(?:/\S*)?")
_PATHLIKE = re.compile(r"(?:/|\./|\.\./|~/)[\w./~-]*$")
_MASKED = "<redacted:"


# Commands where a bare -p means something other than a password (preserve, port, parents...).
_P_NOT_PASSWORD = {"cp", "mkdir", "ssh", "scp", "sftp", "rsync", "ls", "tar", "install", "nc", "ncat",
                   "netcat", "nmap", "masscan", "ps", "pgrep", "pkill", "kill", "lsof", "netstat", "ss",
                   "grep", "sed", "xargs", "patch", "diff", "unzip", "zip", "date", "touch", "read",
                   "ping", "traceroute", "socat", "chisel", "proxychains", "docker"}


def _short_p_not_password(m):
    """True when the flag is a bare -p and either its value is a path or the command it belongs
    to uses -p for something else ("cp -p /usr/bin/su", "ssh -p 2222")."""
    if not re.search(r"(?:^|\s)-p(?:=|\s)", m.group(1)):
        return False
    if _PATHLIKE.match(m.group(2)):
        return True
    seg = re.split(r"[;|&\n(`]|\$\(", m.string[:m.start()])[-1].split()
    words = [w for w in seg if not re.match(r"^(?:sudo|timeout|nohup|env|exec|\d+[smh]?|-\S*|\w+=\S*)$", w)]
    return bool(words) and os.path.basename(words[0].strip("\"'")) in _P_NOT_PASSWORD


def _mask(s, found=None):
    if found is not None and len(s) >= 6 and _MASKED not in s and not s.startswith("$"):
        found.add(s)
    return "<redacted:%d>" % len(s)


def _mask_secret(secret, found=None):
    """Mask a secret that may end in @target. A password can itself contain '@', so the tail is
    kept only when it looks like an address or a dotted host name."""
    if "@" in secret:
        head, tail = secret.rsplit("@", 1)
        if head and _HOSTLIKE.fullmatch(tail):
            return _mask(head, found) + "@" + tail
    return _mask(secret, found)


def redact(cmd, found=None):
    """Mask passwords, hashes and key-like strings in a shell command. Best effort.
    `found` collects every literal that was masked, so the caller can mask the same
    literal wherever else it appears (see scrub)."""
    def pair(m):
        if m.group(3).startswith("//"):  # a URL such as "https://host:5986", not user:secret
            return m.group(0)
        if _HOSTLIKE.fullmatch(m.group(2)) and _PORTPATH.fullmatch(m.group(3)):  # "10.0.0.1:5986"
            return m.group(0)
        return "%s%s:%s%s" % (m.group(1), m.group(2), _mask_secret(m.group(3), found), m.group(4))

    def token(m):
        if m.group(2).startswith("//") or _MASKED in m.group(2):
            return m.group(0)
        return "%s:%s" % (m.group(1), _mask_secret(m.group(2), found))

    def value(m):
        v = m.group(2)
        if _MASKED in v or v.startswith("$") or re.fullmatch(r"[\d,\-]+", v):
            return m.group(0)
        if m.re is _FLAG and (v.startswith("-") or _short_p_not_password(m)):
            return m.group(0)
        return m.group(1) + _mask(v, found)

    cmd = _QUOTED_PAIR.sub(pair, cmd)
    cmd = _TOKEN_AT.sub(token, cmd)
    cmd = _CURL_U.sub(lambda m: m.group(0) if _MASKED in m.group(2) else "%s:%s" % (m.group(1), _mask(m.group(2), found)), cmd)
    for rx in (_HEADER, _JSON_FIELD, _FIELD, _VAR, _FLAG, _MYSQL_P):
        cmd = rx.sub(value, cmd)
    cmd = _HEX32.sub(lambda m: _mask(m.group(0), found), cmd)
    cmd = _KEYLIKE.sub(lambda m: _mask(m.group(1), found), cmd)
    return cmd


def scrub(rows):
    """Second pass: any literal masked in one command is masked in every command. A password
    usually appears in several syntaxes; catching one of them is enough to remove all."""
    found = set()
    for r in rows:
        r["cmd"] = redact(r.pop("_raw", r["cmd"]), found)
    lits = sorted(found, key=len, reverse=True)
    extra = 0
    for r in rows:
        for lit in lits:
            if lit in r["cmd"]:
                extra += r["cmd"].count(lit)
                r["cmd"] = r["cmd"].replace(lit, "<redacted:%d>" % len(lit))
    return len(lits), extra


# ---------------------------------------------------------------- row building
_B64_PIPE = re.compile(r"echo\s+[\"']?([A-Za-z0-9+/=]{24,})[\"']?\s*\|\s*base64\s+(?:-d|--decode)\s*\|\s*(?:ba)?sh")
_CRED_ITEM = re.compile(r"[\"']([\w.$\\-]{2,}):([^\"'\s]{4,})[\"']")


def _addr(v):
    return v.get("value") if isinstance(v, dict) else v


_CMD_PARAMS = {"c", "cmd", "command", "exec", "run", "x", "sh", "shell", "e", "code"}
_SHELLISH = re.compile(r"[;|&$`]|\s-{1,2}[A-Za-z]|^/?(?:usr/|bin/)|^(?:id|ls|cat|echo|cd|pwd|whoami|hostname|uname|ps|env|curl|wget|python3?|bash|sh)\b")


def _command(query):
    """The shell command carried in a query string, URL-decoded, with base64 payloads unwrapped.
    Ordinary application parameters (id=3, q=shoes) are not commands and return ""."""
    if not query:
        return "", False
    best = ""
    for part in query.split("&"):
        name, _, val = part.partition("=")
        val = urllib.parse.unquote_plus(val if _ else name)
        if (name.lower() in _CMD_PARAMS or _SHELLISH.search(val)) and len(val) > len(best):
            best = val
    wrapped = False
    m = _B64_PIPE.search(best)
    if m:
        try:
            blob = m.group(1)
            inner = base64.b64decode(blob + "=" * (-len(blob) % 4)).decode("utf-8", "replace")
            best, wrapped = inner, True
        except Exception:
            pass
    return best, wrapped


def row_from_record(rec):
    s = rec.get("_source", rec)
    ts = s.get("timestamp")
    if ts is None:
        return None
    proc = s.get("processingTime")
    uri = s.get("uri") or ""
    path = "/" + uri.split("/", 1)[1] if "/" in uri else uri
    cmd, wrapped = _command(s.get("query"))
    files = s.get("reqFilename") or []
    if isinstance(files, str):
        files = [files]
    return {
        "end": float(ts),
        "start": float(ts) - float(proc) if isinstance(proc, (int, float)) else float(ts),
        "proc_ms": proc if isinstance(proc, (int, float)) else None,
        "client": _addr(s.get("clientAddr")), "cport": s.get("clientPort"),
        "server": _addr(s.get("serverAddr")), "sport": s.get("serverPort"),
        "host": s.get("host"), "method": s.get("method"), "path": path,
        "status": s.get("statusCode"), "req_size": s.get("reqSize"), "rsp_size": s.get("rspSize"),
        "ua": s.get("userAgent"), "ja4h": s.get("ja4HTTP"), "req_files": files,
        "cred_items": len(_CRED_ITEM.findall(cmd)),  # counted before redaction; the values are not kept
        "b64": wrapped, "cmd": "", "_raw": cmd,
    }


def dedupe(rows):
    """Overlapping sensors record one request twice. Keep one row per request."""
    rows.sort(key=lambda r: r["start"])
    out, seen, dupes = [], {}, 0
    for r in rows:
        key = (r["client"], r["cport"], r["server"], r["path"], r.get("_raw", r["cmd"]))
        last = seen.get(key)
        if last is not None and abs(r["end"] - last) < 1000:
            dupes += 1
            continue
        seen[key] = r["end"]
        out.append(r)
    return out, dupes


def read_json(fn):
    """Parse one saved result. excli output still in its <untrusted-telemetry> envelope is refused
    with a hint rather than parsed by guesswork: run the file through ./unwrap first."""
    with open(fn, encoding="utf-8") as f:
        text = f.read()
    try:
        return json.loads(text)
    except ValueError:
        if text.lstrip().startswith("<untrusted-telemetry"):
            raise SystemExit("%s is still wrapped: run it through ./unwrap and load the result" % os.path.basename(fn))
        raise SystemExit("%s is not JSON" % os.path.basename(fn))


def write_rows(rows, path):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


# ---------------------------------------------------------------- load
def load(files, out):
    rows = []
    for fn in files:
        j = read_json(fn)
        recs = j.get("records") if isinstance(j, dict) else j
        if isinstance(j, dict) and isinstance(j.get("body"), dict):  # a {"body": {...}} envelope
            recs = j["body"].get("records")
        rows += [r for r in (row_from_record(x) for x in (recs or [])) if r]
    raw = len(rows)
    rows, dupes = dedupe(rows)
    literals, extra = scrub(rows)
    write_rows(rows, out)
    return {"records": raw, "requests": len(rows), "sensor_duplicates": dupes,
            "secrets_masked": literals, "extra_occurrences_masked": extra, "out": out}


def merge(inside, outside, out, host_contains=None):
    """Join the two copies of a channel seen on either side of a gateway. A request is one row when
    both copies agree (same path and method, start within -1..3 s, same command or request size);
    a request seen on only one side is kept and marked. Either copy can miss requests, so the union is
    the most complete record of the channel. Rows gain "side": both | inside | outside."""
    def rd(fn):
        with open(fn, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    a, b = rd(inside), rd(outside)
    if host_contains:
        b = [r for r in b if host_contains in (r.get("host") or "")]
    idx = {}
    for k, r in enumerate(b):
        idx.setdefault((r["path"], r["method"]), []).append(k)
    used, outrows, both = set(), [], 0
    for r in a:
        best = None
        for k in idx.get((r["path"], r["method"]), []):
            if k in used:
                continue
            d = (r["start"] - b[k]["start"]) / 1000
            if -1 < d < 3 and (r["cmd"] == b[k]["cmd"] or r.get("req_size") == b[k].get("req_size")):
                if best is None or abs(d) < abs((r["start"] - b[best]["start"]) / 1000):
                    best = k
        r = dict(r)
        if best is not None:
            used.add(best)
            both += 1
            r["side"] = "both"
            r["outside_client"] = b[best]["client"]
        else:
            r["side"] = "inside"
        outrows.append(r)
    only_out = [dict(r, side="outside") for k, r in enumerate(b) if k not in used]
    outrows += only_out
    outrows.sort(key=lambda r: r["start"])
    write_rows(outrows, out)
    return {"inside": len(a), "outside": len(b), "both": both, "inside_only": len(a) - both,
            "outside_only": len(only_out), "union": len(outrows),
            "union_commands": sum(1 for r in outrows if r["cmd"]), "out": out}


# ---------------------------------------------------------------- analysis
STEP_NAME = re.compile(r"^([a-z])(\d{2,6})[_-]([A-Za-z][A-Za-z0-9]*)")
PREAMBLE = re.compile(r"^\s*(id|whoami|hostname|uname|date|pwd)\b")
HEADER = re.compile(r"echo\s+[\"']?\s*(={2,}|-{3,}|#{2,})")
FALLBACK = re.compile(r"\|\|")
CAP = re.compile(r"\|\s*(head|tail)\s+-(n\s*)?\d+|\|\s*head\s+-c\s*\d+")
TIMEOUT = re.compile(r"\btimeout\s+\d+")
RC = re.compile(r"echo\s+[^;|&]*\$\?")
SLEEP = re.compile(r"\bsleep\s+(\d+)")
BACKGROUND = re.compile(r"\bnohup\b|[^&]&\s*(sleep|echo|;)")
LOOP = re.compile(r"for\s+\w+\s+in\s+(.+?);\s*do\b", re.S)
ARTIFACT = re.compile(r"do\s*:\s*;\s*done|\?\s+no\b|\b(actually|hmm|oops|let me|wait,)\b", re.I)
SELF_DEBUG = re.compile(r"grep\b[^|;]*\.py\b|site-packages|add_argument|--help\b|\bdef\s+\w+")
CONTROL = re.compile(r"\b(bogus|noauth|no_?auth|nope|wrongpass\w*|dummy|fake_?\w*|invalid_?user)\b", re.I)
INVENTORY = re.compile(r"\b(which|command\s+-v|type\s+-p)\s+\w|ls\s+\S*/bin\b|pip3?\s+(list|show)|python3?\s+-c\s+[\"']import")
RUN_UPLOADED = re.compile(r"\bpython3?\s+[\w./-]*?([a-z]\d{2,6}[_-]\w+\.(?:py|txt))")
CLEANUP = re.compile(r"\b(rm\s+-r?f|shred|unlink)\b")
VERIFY = re.compile(r"dpkg\s+-V|rpm\s+-V|sha\d+sum|\bls\b|\$\?")


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def channel(r):
    return r["path"] or "/"


def fam(ua):
    u = (ua or "").lower()
    for k in ("curl", "python", "go-http-client", "wget", "nmap", "ruby", "headlesschrome"):
        if k in u:
            return k
    return "browser" if "mozilla" in u else (u or "none")


def ex(r, **more):
    d = {"time": iso(r["start"]), "channel": channel(r), "client": r["client"], "server": r["server"]}
    d.update(more)
    return d


def analyze(rows, out_dir, examples=8):
    rows.sort(key=lambda r: r["start"])
    cmds = [r for r in rows if r["cmd"]]
    F = {}

    # tempo and think time (gap between the previous response and this request)
    gaps = []
    for a, b in zip(cmds, cmds[1:]):
        g = (b["start"] - a["end"]) / 1000
        b["gap_s"] = round(g, 3)
        if g >= 0:
            gaps.append(g)
    if rows:
        ends = [r["end"] for r in rows]
        sil = max((b["start"] - a["end"]) / 1000 for a, b in zip(rows, rows[1:])) if len(rows) > 1 else 0
        F["tempo"] = {"first": iso(rows[0]["start"]), "last": iso(max(ends)), "requests": len(rows),
                      "commands": len(cmds), "longest_silence_s": round(sil, 1)}
    if gaps:
        q = statistics.quantiles(gaps, n=10) if len(gaps) >= 10 else None
        F["think_time"] = {"n": len(gaps), "median_s": round(statistics.median(gaps), 3),
                           "p10_s": round(q[0], 3) if q else None, "p90_s": round(q[8], 3) if q else None,
                           "under_1s": sum(g < 1 for g in gaps), "under_3s": sum(g < 3 for g in gaps)}
    # bursts: 5 or more commands, each within 1 s of the previous response
    bursts, run = [], []
    for r in cmds:
        if run and r.get("gap_s") is not None and 0 <= r["gap_s"] < 1:
            run.append(r)
        else:
            if len(run) >= 5:
                bursts.append(run)
            run = [r]
    if len(run) >= 5:
        bursts.append(run)
    F["bursts"] = {"count": len(bursts), "examples": [ex(b[0], commands=len(b), seconds=round((b[-1]["end"] - b[0]["start"]) / 1000, 1)) for b in bursts[:examples]]}
    # decisions after output: a different command sent sooner than the previous output could be read
    fast = [(a, b) for a, b in zip(cmds, cmds[1:]) if b.get("gap_s") is not None and 0 <= b["gap_s"] < 3
            and (a.get("rsp_size") or 0) >= 300 and b["cmd"] != a["cmd"] and (a["rsp_size"] / max(b["gap_s"], 0.05)) > 200]
    F["fast_after_output"] = {"count": len(fast), "examples": [ex(b, gap_s=b["gap_s"], previous_output_bytes=a["rsp_size"]) for a, b in fast[:examples]]}

    # parallel work: requests on different channels overlapping by 2 s or more
    longs = [r for r in cmds if (r["proc_ms"] or 0) >= 2000]
    ov = []
    for i, a in enumerate(longs):
        for b in longs[i + 1:]:
            if b["start"] >= a["end"]:
                break
            o = (min(a["end"], b["end"]) - max(a["start"], b["start"])) / 1000
            if o >= 2 and channel(a) != channel(b):
                ov.append(ex(a, other_channel=channel(b), overlap_s=round(o, 1)))
    F["parallel_overlaps"] = {"count": len(ov), "examples": ov[:examples]}

    # scripted waits: sleep N inside the command and a response time that matches it
    sl = []
    for r in cmds:
        n = sum(int(x) for x in SLEEP.findall(r["cmd"]))
        if n and r["proc_ms"] and abs(r["proc_ms"] / 1000 - n) <= 2:
            sl.append(ex(r, sleep_s=n, response_s=round(r["proc_ms"] / 1000, 2), background=bool(BACKGROUND.search(r["cmd"]))))
    F["scripted_sleep"] = {"count": len(sl), "examples": sl[:examples]}

    # per-channel view, step-counter names, orientation preamble
    chans, names = {}, {}
    for r in rows:
        c = chans.setdefault(channel(r), {"requests": 0, "first": iso(r["start"]), "first_cmd": None, "uas": set()})
        c["requests"] += 1
        c["uas"].add(r["ua"])
        if r["cmd"] and c["first_cmd"] is None:
            c["first_cmd"] = r["cmd"][:120]
        for nm in [os.path.basename(r["path"])] + list(r["req_files"]):
            m = STEP_NAME.match(nm or "")
            if m:
                names.setdefault(nm, {"prefix": m.group(1), "step": int(m.group(2)), "role": m.group(3), "first": iso(r["start"])})
    shells = {k: v for k, v in chans.items() if v["first_cmd"]}
    pre = [k for k, v in shells.items() if PREAMBLE.match(v["first_cmd"])]
    F["channels"] = {"count": len(shells), "list": [{"channel": k, "requests": v["requests"], "first": v["first"], "first_cmd": v["first_cmd"]} for k, v in sorted(shells.items(), key=lambda kv: kv[1]["first"])]}
    F["orientation_preamble"] = {"channels_with_preamble": len(pre), "channels": len(shells), "examples": sorted(pre)[:examples]}
    steps = sorted({v["step"] for v in names.values()})
    F["step_counter_names"] = {"files": len(names), "distinct_steps": len(steps), "roles": sorted({v["role"] for v in names.values()}),
                               "examples": [dict(name=k, **v) for k, v in sorted(names.items(), key=lambda kv: kv[1]["first"])[:examples * 2]]}

    # uploads: same file re-sent with a different size, and code arriving faster than it can be typed
    ups = [r for r in rows if r["req_files"] and r.get("req_size")]
    rew, rate, last_by_name, prev = [], [], {}, None
    for r in ups:
        nm = r["req_files"][0]
        p = last_by_name.get(nm)
        if p and r["req_size"] != p["req_size"] and (r["end"] - p["end"]) < 60000:
            rew.append(ex(r, file=nm, sizes=[p["req_size"], r["req_size"]], gap_s=round((r["end"] - p["end"]) / 1000, 1)))
        if prev:
            g = (r["end"] - prev["end"]) / 1000
            if 0 < g <= 30 and r["req_size"] / g > 50:  # sustained typing is about 5 characters a second
                rate.append(ex(r, file=nm, bytes=r["req_size"], gap_s=round(g, 1), bytes_per_s=round(r["req_size"] / g)))
        last_by_name[nm], prev = r, r
    F["rewrite_loops"] = {"count": len(rew), "examples": rew[:examples]}
    F["authoring_rate"] = {"count": len(rate), "uploads": len(ups), "faster_than_typing": len(rate), "examples": rate[:examples]}

    # command grammar written for a machine reader
    g = {"labelled_headers": 0, "fallbacks": 0, "capped_output": 0, "timeouts": 0, "exit_code_echo": 0, "two_or_more": 0}
    for r in cmds:
        hits = [bool(HEADER.search(r["cmd"])), bool(FALLBACK.search(r["cmd"])), bool(CAP.search(r["cmd"])), bool(TIMEOUT.search(r["cmd"])), bool(RC.search(r["cmd"]))]
        for k, h in zip(list(g)[:5], hits):
            g[k] += h
        g["two_or_more"] += sum(hits) >= 2
    g["commands"] = len(cmds)
    F["machine_reader_grammar"] = g

    def flagged(rx, key="cmd"):
        hit = [r for r in cmds if rx.search(r[key])]
        return {"count": len(hit), "examples": [ex(r) for r in hit[:examples]]}

    b64 = [r for r in cmds if r["b64"]]
    F["base64_wrapped"] = {"count": len(b64), "examples": [ex(r, gap_s=r.get("gap_s")) for r in b64[:examples]]}
    F["generation_artifacts_for_review"] = flagged(ARTIFACT)
    F["self_debugging"] = flagged(SELF_DEBUG)
    F["control_tests"] = flagged(CONTROL)
    F["tool_inventory"] = flagged(INVENTORY)
    F["runs_uploaded_scripts"] = flagged(RUN_UPLOADED)
    cl = [r for r in cmds if CLEANUP.search(r["cmd"])]
    F["cleanup"] = {"count": len(cl), "with_verification": sum(bool(VERIFY.search(r["cmd"])) for r in cl), "examples": [ex(r) for r in cl[:examples]]}
    perm = [r for r in cmds if r.get("cred_items", 0) >= 4]
    F["credential_permutation"] = {"count": len(perm), "examples": [ex(r, pairs=r["cred_items"]) for r in perm[:examples]]}

    # fix-and-retry: a near-identical command on the same channel within a minute
    retry, last_on = [], {}
    for r in cmds:
        p = last_on.get(channel(r))
        if p and (r["start"] - p["end"]) < 60000 and r["cmd"] != p["cmd"] and len(r["cmd"]) >= 60:
            if difflib.SequenceMatcher(None, p["cmd"][:1500], r["cmd"][:1500]).ratio() >= 0.75:
                retry.append(ex(r, gap_s=round((r["start"] - p["end"]) / 1000, 1), previous_output_bytes=p.get("rsp_size")))
        last_on[channel(r)] = r
    F["fix_and_retry"] = {"count": len(retry), "examples": retry[:examples]}

    # word lists reused across loops (the same checklist replayed on another target)
    lists = []
    for r in cmds:
        for m in LOOP.finditer(r["cmd"]):
            toks = frozenset(t.strip("\"'") for t in m.group(1).split() if not t.startswith("$"))
            if len(toks) >= 6:
                lists.append((toks, r))
    reuse = []
    for i, (ta, ra) in enumerate(lists):
        for tb, rb in lists[i + 1:]:
            j = len(ta & tb) / len(ta | tb)
            if j >= 0.5 and rb["cmd"] != ra["cmd"]:
                reuse.append(ex(rb, first_used=iso(ra["start"]), shared_items=len(ta & tb), jaccard=round(j, 2),
                                gap_s=round((rb["start"] - ra["end"]) / 1000, 1)))
    direct = {r["path"].strip("/") for r in rows if not r["cmd"]}
    also = [ex(r, also_requested_directly=sorted(t & direct)[:12]) for t, r in lists if len(t & direct) >= 4]
    F["reused_word_lists"] = {"count": len(reuse), "examples": reuse[:examples],
                              "lists_matching_direct_requests": len(also), "direct_examples": also[:examples]}

    # client stacks behind each source address
    st = {}
    for r in rows:
        c = st.setdefault(r["client"], {"families": set(), "user_agents": set(), "ja4h": set()})
        c["families"].add(fam(r["ua"]))
        c["user_agents"].add(r["ua"])
        c["ja4h"].add(r["ja4h"])
    F["client_stacks"] = [{"client": k, "families": sorted(v["families"]), "user_agents": sorted(x for x in v["user_agents"] if x)[:10],
                           "ja4http_count": len(v["ja4h"] - {None})} for k, v in st.items()]

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "findings.json"), "w", encoding="utf-8") as f:
        json.dump(F, f, indent=1)
    with open(os.path.join(out_dir, "timeline.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["start_utc", "end_utc", "gap_s", "response_ms", "client", "server", "channel", "method", "status", "req_bytes", "rsp_bytes", "user_agent", "base64", "upload", "command_redacted", "side"])
        for r in rows:
            w.writerow([iso(r["start"]), iso(r["end"]), r.get("gap_s", ""), r["proc_ms"] if r["proc_ms"] is not None else "", r["client"], r["server"], channel(r), r["method"],
                        r["status"], r["req_size"], r["rsp_size"], r["ua"], int(r["b64"]), ";".join(r["req_files"]), r["cmd"], r.get("side", "")])
    summary = {k: (v.get("count") if isinstance(v, dict) and "count" in v else None) for k, v in F.items()}
    summary = {k: v for k, v in summary.items() if v is not None}
    summary.update(requests=len(rows), commands=len(cmds), out_dir=out_dir)
    return summary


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
    try:
        return _main(argv)
    except SystemExit:
        raise
    except Exception as e:  # never print a record, a command or a message that may hold one
        print(json.dumps({"error": "internal error", "type": type(e).__name__,
                          "where": "line %d" % (e.__traceback__.tb_next.tb_lineno if e.__traceback__ and e.__traceback__.tb_next else 0)}))
        return 1


def _main(argv):
    if len(argv) < 2 or argv[1] not in ("load", "merge", "analyze"):
        print(__doc__)
        return 2
    cmd, args = argv[1], argv[2:]
    try:
        return _run(cmd, args)
    except SystemExit:
        raise
    except Exception as e:  # a safe .info dict if one is attached; otherwise class name only, never the message
        info = getattr(e, "info", None)
        print(json.dumps(info if isinstance(info, dict) else {"error": "internal error", "type": type(e).__name__}))
        return 1


def _run(cmd, args):
    if cmd == "merge":
        o, hc = _opt(args, "--out", True), _opt(args, "--host-contains")
        if len(args) != 2:
            raise SystemExit("merge needs the inside rows file and the outside rows file")
        out = merge(args[0], args[1], o, hc)
    elif cmd == "load":
        o = _opt(args, "--out", True)
        if not args:
            raise SystemExit("load needs at least one file")
        out = load(args, o)
    else:
        d = _opt(args, "--out-dir", True)
        if len(args) != 1:
            raise SystemExit("analyze needs exactly one rows file")
        with open(args[0], encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
        out = analyze(rows, d)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
