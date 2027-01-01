# Alert delivery

## Managed production profile

[Profile selection](notification_profile.py) reads the environment from the pinned state on initial rendering and from the independently approved policy during rotation or rollback. The exact names production and store-prod select the production route. The exact name staging keeps the isolated rehearsal. Unknown identifiers fail closed. For other deployment identifiers, review and explicitly extend the mapping before use.

1. Use a dedicated Compose project, independent private network and new secrets. A staging rehearsal must never reach the production destination. The production listener name is fv-ops-production, port 9443, path /v1/alerts, with a matching certificate SAN. Require TLS validation, authenticated receiver, restricted membership and an independently approved escalation destination. Block other ingress and egress. Preserve router history only within its environment.
2. [Render the route directory](CONTINUITY.md) on a controlled host using the pinned active state. This creates active.conf, monitor.yml and router.yml together. Preserve exact bytes in a new private directory, mount read-only and set FV_ROUTES to its absolute path. Set FV_EDGE_CONFIG to its active.conf and FV_ROUTE_MONITOR to its monitor.yml. Regenerate older route directories before commissioning, keep the prior directory for recovery and never edit a mounted file in place.
3. Merge compose.yaml, compose.gateway.yaml, [compose.production.yaml](compose.production.yaml), compose.routes.yaml and the approved [service overlays](SERVICES.md) in that order. Omit compose.alerts.yaml. Supply FV_PROD_PAGE_NET for the restricted receiver network and FV_PROD_DELIVERY_CA and FV_PROD_DELIVERY_TOKEN as absolute protected file paths. Base interpolation still requires FV_PAGE_NET. Use the same dedicated production network value there. Supply the other base settings per the continuity procedure. Never print expanded secrets. Confirm the dedicated production_notifications volume belongs only to this deployment and use Docker Compose config --quiet before launch.
4. Include --monitor MONITOR_CONTAINER_ID and --router ALERTMANAGER_CONTAINER_ID for traffic.py preflight and apply, including rollback. Use full immutable IDs from the selected private deployment. The controller compares the local files, rules and mounted content before changing traffic and before recording a switch. A file check cannot establish a loaded configuration, a valid downstream account or delivered pages. Check the running image digests and private readiness endpoints, reload success, network membership, delivery metrics, queue and independently acknowledged firing and recovery before opening access. Keep traffic held if any check fails. No public control port is needed.
5. The rehearsal commands below run against disposable networks and generated credentials. The integration fixture replaces the external network with an internal one and uses a test receiver and database. Do not supply real production settings to these commands.

~~~text
python -B release/test_monitor.py production
measurement\.venv\Scripts\python.exe -B release/test_stage.py IMAGE_ID --routed --production-alerts
~~~

To recover from a routing failure, keep independent escalation active. Restore the last reviewed directory and matched production receiver as a unit. Preserve notification history, reconcile open alerts and recheck receipt before restoring normal paging. Do not fall back to a staging destination.

## Staging alert delivery

[Compose](compose.yaml) normally uses an operator-managed Alertmanager at alertmanager:9093. Use [the optional overlay](compose.alerts.yaml) for a local router with [these rules](alertmanager.yml). Do not run both routers on the same network. Both modes use [Prometheus](prometheus.yml), with 11 outward-facing service alarms and two local alarms about delivery. The deployment label is staging. Never point a rehearsal at a real on-call destination.

## Prepare an isolated rehearsal

1. Follow the [release setup](README.md). Preload the approved digest of prom/alertmanager v0.35.1 from the overlay. The custom payload is required. Do not fall back to the default webhook or an older unverified binary.
2. In overlay mode FV_PAGE_NET must name a dedicated private network with only the router and a trusted receiver named fv-alert-sink. Deny public ingress and egress. The receiver must accept HTTPS POST on port 9443 at /v1/alerts, with that DNS name in the certificate SAN. The router also has an internal network with the monitor. Its HTTP control API is privileged on both networks. No port is published. Do not attach untrusted peers.
3. Set FV_DELIVERY_CA to an absolute path to the trusted PEM bundle and FV_DELIVERY_TOKEN to an independent, high-entropy bearer token file path. Keep both outside source, build context, logs and shell history. The container's unprivileged user needs read access. Never reuse the API scrape secret. Enforce receiver authentication and redact request headers and errors on the receiver. Redirects are disabled, TLS minimum 1.2, timeout 4 seconds.
4. From this directory validate with `docker compose -f compose.yaml -f compose.gateway.yaml -f compose.alerts.yaml config --quiet` using the reviewed staging environment. Never print expanded configuration. Use exactly these files, in this order, for the authorized rollout. Check the private readiness endpoint /-/ready on the router, the delivery scrape, the selected receiver and a synthetic firing and resolution before relying on it.
5. For an entirely local exercise run `python -B release/test_monitor.py` and `measurement\.venv\Scripts\python.exe -B release/test_stage.py <immutable-linux-image-id>` at the project root with the pinned images already present. Tests use disposable identities, internal networks and a test-only sink. They do not contact an on-call service.

## Receiver contract

An example grouped notification follows. Treat the two arrays as sets. Either one can be empty.

```json
{"schema":"fv.ops.v1","environment":"staging","severity":"warn","status":"firing","firing":["SlowRequests","NearCapacity"],"resolved":[]}
```

Only allowlisted names in staging with severity page or warn are routed. No request URL from a customer, annotations, instance, customer ID or credentials belong in the payload. The bearer header is required separately. A mixed update may contain both firing and resolved names. Apply explicit transitions by environment, severity and name within this installation. Never clear unrelated incidents from an absent name. Repeated updates must be idempotent. Acknowledge with 2xx only after durable acceptance. Return 503 on temporary failure. A permanent 4xx can end the attempt. Do not rely on exactly-once delivery, strict ordering or a guaranteed retry window. Reconcile with active alerts after downtime.

The first group waits 5 seconds. Changes are grouped every 15 seconds and unchanged active groups repeat after 4 hours. One router retains notification history for 120 hours in a named volume. This is neither an HA pair nor a durable event queue. The rule hold time and Prometheus scrape and evaluation intervals add latency.

## Incident and rollback

An independent supervisor must check Prometheus availability, active DeliveryUnavailable and DeliveryRequestsFailed alerts, the notifier queue and send errors, and an end-to-end heartbeat accepted by the real destination. Use a separate escalation channel. Delivery health alarms stay local to avoid alert loops. A recovered transient error remains visible for about five minutes. A silent destination returning 2xx while dropping messages needs receiver-side confirmation. Local scraping cannot prove a person received a page.

For rotation, provision overlapping credentials and trust at the receiver, replace the external files, recreate the router with the same volume, verify a synthetic transition, then revoke old access. On failure keep the independent channel active. Return the monitor to the previous reviewed network and external router configuration, stop the overlay router, retain its history and reconcile active incidents. Avoid two simultaneous delivery paths. Do not delete a shared volume during rollback.

The production profile still requires a real approved destination, independent monitoring and an authorized rehearsal with operator acknowledgement. This guide grants no deployment authorization.
