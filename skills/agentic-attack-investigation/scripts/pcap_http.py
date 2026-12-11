#!/usr/bin/env python3
"""Rebuild plaintext HTTP requests and responses from a classic pcap, with no third-party modules.

  pcap_http.py CAPTURE.pcap --server-port 80 --out-dir DIR

Writes DIR/requests.jsonl (one row per request: time, client, server, method, path, query length,
request body size, upload file names and SHA-256, response status and body size) and saves each
uploaded file under DIR/uploads/ with mode 0600. Prints counts only: the capture holds commands,
passwords and command output, so nothing from a payload goes to the terminal.
"""
import hashlib
import json
import os
import re
import struct
import sys
from collections import defaultdict
from datetime import datetime, timezone

MAX_GAP = 4 * 1024 * 1024


def frames(path):
    with open(path, "rb") as f:
        gh = f.read(24)
        magic = struct.unpack("<I", gh[:4])[0]
        if magic in (0xA1B2C3D4, 0xA1B23C4D):
            e = "<"
        else:
            e = ">"
        nano = magic in (0xA1B23C4D, 0x4D3CB2A1)
        link = struct.unpack(e + "I", gh[20:24])[0]
        while True:
            h = f.read(16)
            if len(h) < 16:
                return
            s, us, incl, _ = struct.unpack(e + "IIII", h)
            data = f.read(incl)
            yield s + us / (1e9 if nano else 1e6), link, data


def tcp(data, link):
    off = 14 if link == 1 else 0
    if link == 1:
        et = struct.unpack("!H", data[12:14])[0]
        while et == 0x8100:
            et = struct.unpack("!H", data[off + 2:off + 4])[0]
            off += 4
        if et != 0x0800:
            return None
    ip = data[off:]
    if len(ip) < 20 or ip[0] >> 4 != 4 or ip[9] != 6:
        return None
    ihl = (ip[0] & 15) * 4
    tot = struct.unpack("!H", ip[2:4])[0]
    src, dst = ".".join(map(str, ip[12:16])), ".".join(map(str, ip[16:20]))
    t = ip[ihl:tot]
    if len(t) < 20:
        return None
    sp, dp, seq = struct.unpack("!HHI", t[:8])
    doff = (t[12] >> 4) * 4
    flags = t[13]
    return src, sp, dst, dp, seq, flags, bytes(t[doff:])


def reassemble(segs):
    """segs: list of (seq, ts, payload). Returns (bytes, first_ts, gaps)."""
    segs = [s for s in segs if s[2]]
    if not segs:
        return b"", None, 0
    base = min(segs, key=lambda x: x[1])[0]  # sequence number of the earliest data segment in time
    rel_of = lambda q: ((q - base + 0x80000000) & 0xFFFFFFFF) - 0x80000000  # signed distance, wrap-safe
    segs = sorted(((rel_of(q), ts, p) for q, ts, p in segs), key=lambda x: x[0])
    shift = -segs[0][0] if segs[0][0] < 0 else 0
    out = bytearray()
    gaps = 0
    times = []
    for rel, ts, p in segs:
        rel += shift
        if rel > len(out):
            gaps += 1
            if rel - len(out) > MAX_GAP:  # a hole this big is not one stream: stop here
                break
            out += b"\x00" * (rel - len(out))
        if rel + len(p) > len(out):
            out[rel:rel + len(p)] = p
        times.append((rel, ts))
    return bytes(out), times, gaps


def ts_at(times, pos):
    best = times[0][1]
    for rel, ts in times:
        if rel <= pos:
            best = ts
        else:
            break
    return best


def parse_msgs(buf, is_req):
    i, out = 0, []
    while i < len(buf):
        j = buf.find(b"\r\n\r\n", i)
        if j < 0:
            break
        head = buf[i:j].decode("latin-1", "replace")
        lines = head.split("\r\n")
        first = lines[0]
        if is_req and not re.match(r"^[A-Z]+ \S+ HTTP/1\.[01]$", first):
            nxt = re.search(rb"(GET|POST|PUT|HEAD|OPTIONS|DELETE) /", buf[i + 1:])
            if not nxt:
                break
            i = i + 1 + nxt.start()
            continue
        if not is_req and not first.startswith("HTTP/"):
            nxt = buf.find(b"HTTP/1.", i + 1)
            if nxt < 0:
                break
            i = nxt
            continue
        hdr = {}
        for ln in lines[1:]:
            if ":" in ln:
                k, v = ln.split(":", 1)
                hdr[k.strip().lower()] = v.strip()
        body_start = j + 4
        if hdr.get("transfer-encoding", "").lower() == "chunked":
            k, body = body_start, bytearray()
            while True:
                e = buf.find(b"\r\n", k)
                if e < 0:
                    break
                try:
                    n = int(buf[k:e].split(b";")[0], 16)
                except ValueError:
                    break
                k = e + 2
                if n == 0:
                    k = buf.find(b"\r\n", k)
                    k = len(buf) if k < 0 else k + 2
                    break
                body += buf[k:k + n]
                k += n + 2
            end = k
        else:
            n = int(hdr.get("content-length", "0") or 0)
            body = buf[body_start:body_start + n]
            end = body_start + n
        out.append({"start": i, "first": first, "hdr": hdr, "body": bytes(body)})
        if end <= i:
            break
        i = end
    return out


def uploads(body, ctype):
    m = re.search(r"boundary=([^;]+)", ctype or "")
    if not m:
        return []
    b = ("--" + m.group(1).strip('"')).encode()
    res = []
    for part in body.split(b)[1:]:
        if part.startswith(b"--"):
            break
        h, _, data = part.partition(b"\r\n\r\n")
        fn = re.search(rb'filename="([^"]*)"', h)
        if fn:
            data = data[:-2] if data.endswith(b"\r\n") else data
            res.append((fn.group(1).decode("latin-1"), data))
    return res


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cap = argv[1]
    port = int(argv[argv.index("--server-port") + 1]) if "--server-port" in argv else 80
    out = argv[argv.index("--out-dir") + 1]
    os.makedirs(os.path.join(out, "uploads"), exist_ok=True)
    streams = defaultdict(lambda: {"c": [], "s": [], "syn": False, "synack": False, "first": None})
    nframes = 0
    for ts, link, data in frames(cap):
        p = tcp(data, link)
        if not p:
            continue
        nframes += 1
        src, sp, dst, dpt, seq, flags, pay = p
        if dpt == port:
            k, side = (src, sp, dst, dpt), "c"
        elif sp == port:
            k, side = (dst, dpt, src, sp), "s"
        else:
            continue
        st = streams[k]
        st["first"] = ts if st["first"] is None else min(st["first"], ts)
        if flags & 0x02 and side == "c" and not flags & 0x10:
            st["syn"] = True
        if flags & 0x12 == 0x12 and side == "s":
            st["synack"] = True
        st[side].append((seq, ts, pay))
    rows, saved, gaps_total = [], 0, 0
    for k, st in sorted(streams.items(), key=lambda x: x[1]["first"]):
        cbuf, ctimes, cg = reassemble(st["c"])
        sbuf, stimes, sg = reassemble(st["s"])
        gaps_total += cg + sg
        reqs = parse_msgs(cbuf, True) if cbuf else []
        rsps = parse_msgs(sbuf, False) if sbuf else []
        for n, rq in enumerate(reqs):
            method, target = rq["first"].split(" ")[:2]
            path, _, query = target.partition("?")
            rs = rsps[n] if n < len(rsps) else None
            ups = uploads(rq["body"], rq["hdr"].get("content-type")) if method == "POST" else []
            urows = []
            for fn, data in ups:
                h = hashlib.sha256(data).hexdigest()
                safe = re.sub(r"[^A-Za-z0-9._-]", "_", fn)[:80] or "unnamed"
                t = ts_at(ctimes, rq["start"])
                dest = os.path.join(out, "uploads", "%s_%s" % (datetime.fromtimestamp(t, tz=timezone.utc).strftime("%H%M%S"), safe))
                with open(dest, "wb") as f:
                    os.chmod(dest, 0o600)
                    f.write(data)
                saved += 1
                urows.append({"filename": fn, "bytes": len(data), "sha256": h})
            rows.append({
                "time": datetime.fromtimestamp(ts_at(ctimes, rq["start"]), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
                "t": ts_at(ctimes, rq["start"]), "client": k[0], "cport": k[1], "server": k[2],
                "method": method, "path": path, "query_len": len(query), "req_body": len(rq["body"]),
                "content_type": rq["hdr"].get("content-type", "")[:60], "user_agent": rq["hdr"].get("user-agent", "")[:80],
                "uploads": urows, "status": rs["first"].split(" ")[1] if rs and " " in rs["first"] else None,
                "rsp_body": len(rs["body"]) if rs else None, "handshake_seen": st["syn"] and st["synack"],
                "stream_gaps": cg + sg})
    with open(os.path.join(out, "requests.jsonl"), "w") as f:
        os.chmod(f.name, 0o600)
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(json.dumps({"frames": nframes, "connections": len(streams),
                      "connections_with_client_syn": sum(1 for s in streams.values() if s["syn"]),
                      "connections_with_server_synack": sum(1 for s in streams.values() if s["synack"]),
                      "connections_with_client_data": sum(1 for s in streams.values() if any(p for _, _, p in s["c"])),
                      "requests": len(rows), "posts": sum(1 for r in rows if r["method"] == "POST"),
                      "uploads_saved": saved, "reassembly_gaps": gaps_total, "out": out}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
