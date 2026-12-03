# Health Check Diagnostic Playbooks

Run these when a category is Warning or Degraded before finalizing the verdict.
The goal is to find whether the symptom is local, downstream, fleet-wide, or a
sensor/deployment artifact.

Run steps sequentially and let each result determine the next query. Stop when
a downstream cause is supported, when three relevant sequential checks are
clean, or when the next deciding evidence is clearly out of band. Preserve the
upstream user-impact finding even when the recommended remediation targets a
downstream tier. Prefer finalizing a verdict over endless exploration: the user
can ask follow-ups, and an answer that scopes its own limits beats an
unfinished one. Add the playbook to the investigation plan as one item when it
starts, and `pivot` when it promotes a downstream device.

Thresholds and breakdown names are in `domain-knowledge.md`. Records through
`./excli-interface` are filter-only and capped at a 7-day window; pull them
with an explicit `limit` and count client-side (`methodology.md`, *When to use
records*).

## HTTP 5xx or HTTP Latency

Starting signal: actionable HTTP 5xx rate > 1%, elevated HTTP latency, or a
volume anomaly on a web/app tier.

1. Check `http_server:tprocess` p50/p95 on the same web server or fleet, with
   baseline.
2. Compare the onset of processing latency and 5xx errors. Latency that rises
   at or before the errors supports saturation or a slow dependency: continue
   downstream. Fast 5xx with normal latency leans toward deploy, configuration,
   or a dependency failing quickly: skip to step 7.
3. If a cache sits in the path, check it **before** the database:
   `redis_server:rsp_error` and its breakdown (`caching.md`). A cache rejecting
   writes or missing wholesale presents nominal latency while driving app
   errors and pushing load onto the DB.
4. Check backend database latency (`db_server:tprocess` p50/p95 with baseline)
   for significant peers discovered from keyed `_detail` metrics or topology.
   DB p95 that rose at or before HTTP onset points to the DB: run **Database
   Latency** on it.
5. Check outbound dependency latency from the web server: `http_client:tprocess`
   and TLS handshake time toward APIs or internal services.
6. Check TCP transport to specific backends: `tcp:rto_out` to each significant
   peer (RTO, retransmission, setup time), plus `tcp:zwnd_in` on the web server
   (high zero-window there means its receive buffers are saturating: CPU or
   memory pressure on the web server).
7. Compare same-role peers. This server alone means a server-level fault
   (application logs, recent deploys); the whole tier means load balancer,
   shared dependency, deploy, or external load event.
8. If downstream cause is confirmed, keep the upstream user-impact verdict but
   target recommendations at the downstream device or tier. If none is found,
   the web tier is the originating fault.

## Active Directory / Domain Controller Health

Starting signal: Kerberos actionable errors, LDAP actionable errors, account
lockouts, or auth latency on a domain controller.

1. Query Kerberos, LDAP, and DNS on the same DC together.
2. Treat co-occurring Kerberos and LDAP degradation as one AD-services finding,
   not two independent failures.
3. For Kerberos:
   - account-lockout spike plus broad account distribution can indicate a
     password spray and should be handed to security triage;
   - `KDC_ERR_S_PRINCIPAL_UNKNOWN` points to SPN registration/migration issues;
   - `KDC_ERR_KEY_EXPIRED` points to password-policy or expiration waves;
   - `KDC_ERR_PREAUTH_FAILED` points to bad credentials, MFA fallback, or spray.
4. For LDAP:
   - `invalidCredentials` often means stale application service-account config;
   - `unavailable` or `busy` suggests DC overload;
   - `operationsError` can point to NTDS or replication issues.
5. Check `tcp:rto_out` from the DC to replication partners and `dns_server`
   on the same DC (DCs almost always serve DNS). High RTO to partners means a
   replication network issue, likely cascading; DNS also degraded on the same
   DC means DC-wide infrastructure (storage, NIC, virtualization host).

Consolidate Kerberos and LDAP on one DC into one AD-services finding at the
higher severity, weighted as primary. Do not double-count.

## Database Latency

Starting signal: `db_server:tprocess` p95 or p50 over threshold, sustained.

1. Classify workload as OLTP, OLAP, or mixed before applying thresholds.
2. Check TCP layer on the DB server: RTO, retransmission, zero-window, setup
   time, and RTT.
3. Check DB-to-DB replication peers if the environment has them.
4. Compare `db_server:rsp_ttlb` and `db_server:tprocess`:
   - both elevated: large result sets, missing index, or runaway queries;
   - processing elevated but time-to-last-byte normal: server CPU/locking;
   - TCP clean and DB latency high: likely DBA/storage/app issue out of band.
5. Compare peers. One DB points to instance fault; many DBs point to shared
   storage, virtualization, or network segment.

When TCP is clean but DB processing remains high, stop at a bounded network
conclusion and recommend DBA, storage, locking, plan, and host-resource checks.

## TCP Retransmissions or Flow Stalls

Starting signal: retransmission, RTO, multi-RTO, zero-window, or setup-time
degradation.

These are device-scope stats; capture scope has none of them
(`domain-knowledge.md`, *Capture-Level Categories*), so sum the segment's
devices rather than querying the capture.

1. Rule out sensor artifact with `tcp:unidirectional_flows`. This is the most
   common false positive for TCP findings: above 25% unidirectional, do not
   issue Warning or Degraded; recommend investigating sensor deployment or SPAN
   configuration. Where the check cannot run (device-group screening on a
   console), say so and cap confidence.
2. Localize direction: `rto_out` vs `rto_in`.
3. Rank top devices or peers by RTO/retrans count with `total_by_object`.
4. Decide concentrated vs distributed:
   - concentrated on one peer: NIC, path, PMTU, or host issue;
   - spread across many peers: segment/uplink/switch/mirroring issue.
5. Check PMTU signature: a few large packets repeatedly fail while small
   packets succeed, often on VPN or tunnel paths.
6. For zero-window, distinguish receiver backpressure from network loss.

Always state direction and concentration in the conclusion: entering versus
leaving the observed segment, and one peer versus a broadly distributed set.
Those facts determine where the operator should look next.

## SMB/CIFS File Server Slowness

Starting signal: `cifs_server:access_time` elevated, CIFS errors, or file-share
complaints.

1. Check TCP transport first: RTO and zero-window on the file server.
2. Break down read vs write volume with `bytes_read` and `bytes_write`.
3. Compare same-role file servers if possible.
4. Use `~cifs` records only after degradation is confirmed and the window is
   within record retention (and at most 7 days). Look for slow transactions,
   concentrated clients (large directory enumeration, AV scanning shares), and
   operation type; spread across clients means server side.
5. If TCP is clean and slowness is server-wide, recommend storage/host checks.

## DNS Degradation

Starting signal: SERVFAIL/FORMERR rate, DNS latency, request timeout, or DNS
volume drop.

1. Determine authoritative vs recursive/forwarding role and apply the right
   latency thresholds.
2. For SERVFAIL on recursive/forwarding servers, check upstream resolver or
   internet connectivity from the DNS server.
3. For latency with normal errors: on a recursive server, check upstream RTT
   (slow upstream means slow recursion, often transient routing or peering); on
   an authoritative server, which should answer in single-digit ms, check
   resource pressure (`tcp:zwnd_in`, CPU out of band) and TCP symptoms.
4. Compare the DNS fleet:
   - one resolver degraded: local config, forwarder, or host issue;
   - whole fleet degraded: upstream, shared infrastructure, or client-side load.
5. DNS Warning findings deserve follow-up because blast radius is often broad.

## Cache Tier (Redis)

Starting signal: actionable Redis errors, a cache in the path of an HTTP or
database finding, or a hit-rate question.

1. Confirm the decode (`caching.md`, *Confirm the decode*).
2. Two-pass classification on `redis_server_detail:rsp_error`; read
   `rsp_error_method` and `redis_server:method` alongside it.
3. `OOM` on TTL-bearing writes: a configuration finding (eviction policy), not
   capacity. Establish the TTL from `~redis_request` records.
4. `READONLY` / `MASTERDOWN`: check for a failover around onset on the cache's
   peers.
5. If the cache emptied, extend the window past recovery: the database peak
   often follows the cache fault.

## Silent Outage / Load Shift

Starting signal: request or response volume changes by more than 5x versus a
valid baseline.

1. Confirm the baseline meets activity gates and is comparable.
2. Check peers with the same role.
3. Interpret:
   - dropped member plus peer pickup: source is likely offline or bypassed; peer
     is now carrying redundancy risk;
   - dropped member with no peer pickup: client-side issue, routing, or broader
     service outage;
   - peer pickup plus peer latency/error rise: cascading capacity failure.
4. Do not dismiss the finding because error rate is normal; that is expected
   when little or no traffic reaches the service.

## Sensor / Visibility Artifact

Starting signal: stale data, high unidirectional flows, uniform volume collapse,
low protocol/device diversity, or sensor-wide TCP anomalies.

1. Compare freshness and volume across sensors.
2. Check whether all protocol/device diversity collapsed together.
3. Check for high `tcp:unidirectional_flows` broadly distributed.
4. If likely artifact, return Insufficient Evidence for affected categories and
   recommend sensor, SPAN, VPC mirror, overlay decapsulation, or appliance
   connectivity investigation.
