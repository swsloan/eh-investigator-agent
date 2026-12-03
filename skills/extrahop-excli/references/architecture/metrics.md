# Metrics

What metrics are, what an L2 vs L3 object anchors to, and the packet cross-check
that separates a transfer from a retransmission. Load this before comparing
metrics across object types or sensors — and **before quoting any volume,
transfer or exfiltration figure**. Query mechanics for `execute_metric_query` are
in `../core/querying.md`, *Metrics*.

## What metrics are

Metrics are written to the packet sensor's local time-series datastore. Lookback depends on sensor sizing, traffic patterns, transaction rate, endpoint count, active protocols, and configuration. Per-device metric depth depends on the device's analysis level (see `device-discovery.md`).

## Limits

Metrics only answer dimensions that exist as metrics. If a metric exists by URI, method, status code, or client, those dimensions are not automatically recombinable into arbitrary facets such as `URI x client x method`. Use records when arbitrary field correlation matters.

Custom metrics can be emitted by triggers. ⚠️ `search_metric_catalog` never returns them (`../interfaces/operations.md`, `search_metric_catalog`), so an empty catalog search says nothing about a custom metric.

## Metric buckets

Metrics are associated with sensor-local buckets:

- Devices: discovered network entities. L2 devices anchor to MAC; L3 and Remote L3 devices anchor to IP.
- Applications: user-defined service or business buckets, created through UI definitions or triggers.
- Networks: aggregate monitored network views. Packet sensors commonly expose VLAN-oriented network structure; flow telemetry commonly exposes flow senders and child interfaces.

Do not assume one global cross-sensor device table.

## Rollups

Metric granularity rolls up over time, for example from 30-second cycles to 5-minute and 1-hour views. Under pressure or finite storage limits, older metric history can age out. Where a grain is unavailable for a metric family the series comes back **empty** rather than partial — read the echoed cycle and treat an empty fine-grained result as an answer about availability, not a zero (`../core/querying.md`).

## Bytes without packets is not a transfer

**Never quote a transfer or exfiltration volume from a byte counter alone.** Pull the packet counter for the same object, key and interval, and divide.

Bulk transfer climbs toward the path MTU without often reaching it — on multi-megabyte egress the ratio tops out around **1,200–1,350 bytes per packet**, and ordinary interactive and control-plane traffic sits between **50 and 100**. A multi-megabyte byte spike at a couple of hundred bytes per packet is retransmission, keep-alive churn or a stalled connection: high volume, no data movement.

**Read the ratio as an order of magnitude, not against a target.** A genuine transfer at 1,240 B/pkt is not "short of MTU", it is a transfer; the discriminating gap is the one between roughly 1,000 and roughly 200, which is wide and unambiguous. Establish what the ratio normally is for the object before calling any value anomalous, because bytes and packets are indistinguishable on volume alone and obvious on the ratio — which is what stops a fabricated breach figure.

`net_detail` carries both byte and packet counters keyed by peer at device scope, so a per-peer ratio costs two `execute_metric_query` calls and needs no records. It also carries an external-bulk-transfer byte counter keyed by peer: where bulk egress exists it populates, and it points at the same peer the ratio method puts top, so either can corroborate the other. Confirm the exact stat names with `search_metric_catalog` (`metric_category: "net_detail"`, `object_type: "device"`) rather than typing them from memory. Reading the keyed values: `../keyed-metrics.md`.

Cross-check the conclusion against two more things before quoting a figure: the **transaction count** over the same window, and the **largest individual request**. A real upload is a small number of large requests. More small requests at an unchanged payload size is the retransmission signature again, seen from the application layer.
