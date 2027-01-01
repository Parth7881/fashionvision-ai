# P7 · Customer HTTPS gateway

## Audience and boundaries

Use a dedicated customer DNS name. The [overlay](compose.gateway.yaml) removes the API's loopback port from [the base stack](compose.yaml). It exposes only the first-hop TLS listener at 127.0.0.1:18443 on the rehearsal host. The API and NGINX share an internal network. Keep the application-to-database, API-to-monitor and monitor-to-pager networks private. The gateway has no database credentials, provider tokens, metrics key or API environment file. The [policy](gateway.py) has two explicit modes.

| Mode | Guest pages and calls | Account pages and calls | Store, operator and internal paths |
| --- | --- | --- | --- |
| guest | 7 method/path pairs | denied | denied |
| account | 7 method/path pairs | 14 more method/path pairs | denied |

[Guest issuance and approval](../backend/GUEST.md) still use the separate private store connection. POST to save one reservation is an account operation. A browser can never approve the reservation through this gateway. Keep device enrollment, staff access, stock, metrics and readiness on their respective private origins. Do not use a catch-all public prefix. Do not use the base stack alone as a public entry point.

## Assemble on an isolated host

1. Pin the official Linux image by the digest in the overlay. Load and review it before the rehearsal. The release bundle carries the configuration and digest, not the image or a signing approval. Use Compose with support for the [reset merge directive](https://docs.docker.com/reference/compose-file/merge/). Require no unexpected API port in the merged model.
2. Choose a canonical lowercase HTTPS origin and one mode. Generate a new config outside the checkout. Example for an isolated DNS name, using the release directory as the working directory.

   ```powershell
   python -B gateway.py --origin https://shop.example.invalid --mode guest --output $env:FV_EDGE_CONFIG
   ```

   The generator refuses to replace an existing file. Use a fresh path for each revision. Match FV_GUEST_ORIGIN in the private API environment exactly, including a non-default port if used. Keep FV_CUSTOMER settings absent in guest mode. For account mode complete the [pinned identity setup](../backend/CUSTOMER.md) and restrict outbound provider access. The gateway does not read any credentials from the API file. A test provider is never a production fallback.
3. Supply FV_EDGE_CONFIG, FV_EDGE_CHAIN and FV_EDGE_KEY as distinct protected absolute file paths. The chain includes the server certificate followed by intermediates. The dedicated key must be readable by the unprivileged gateway UID 101 and inaccessible to the API. Use secret-manager mounts or restrictive file permissions. Never include keys in an image, logs, repository or release bundle. Verify DNS, certificate name, chain, validity and key match before activation.
4. Validate the merged stack with `docker compose -f compose.yaml -f compose.gateway.yaml config --quiet`. Avoid printing the full environment. Test the candidate in an isolated staging network before changing any public route. Validate NGINX syntax with the candidate secrets mounted and the service's own unprivileged user. Keep the previous immutable config, image and valid certificate set for rollback.
5. Verify all replicas are ready from the private network. Exercise /claim and both assets over HTTPS with a trusted CA, check no-store, CSP and HSTS and check the account switch agrees with the selected mode. Reject unexpected public routes, including /internal/metrics, /health/ready and device approval. Check the actual client address visible at the TLS listener before tuning per-client limits. This template assumes direct client traffic. A host port forward, NAT or load balancer may group clients under one address. Never trust client-supplied forwarding headers to undo that. Decide the final network boundary, origin and restricted store ingress before deployment.

## Runtime behavior

The listener accepts TLS 1.2 and 1.3 using a matching server name and exact host authority. It has no HTTP redirect listener or automatic certificate issuer. HSTS is one year for this dedicated host only. Use a managed certificate renewal process. The API runs on the same trusted host behind an isolated bridge. Require authenticated transport if splitting hosts.

The [template](gateway.conf.in) matches original method and path with canonical lower-case UUIDs. Only API reads accept query strings. Standard API authorization, exact origin and CSRF checks stay on the application. A small header allowlist forwards cookies, origin, fetch-site, application headers, content type and idempotency key. Authorization is rejected. No forwarding headers, automatic upstream retry, response caching or untrusted internal redirect. Requests with transfer or content encoding are refused. Writes require a fixed body of 1–2048 bytes. The API validates the JSON.

| Budget | Rehearsal value |
| --- | --- |
| Concurrent requests | 12 per client, 24 total |
| All allowed requests | 10/s per client, burst 32 |
| Writes | 2/s per client, burst 16 |
| Reservation / send code / verify | 12 / 6 / 20 per minute, bursts 5 / 2 / 6 |
| Header and body inactivity | 5 s each |
| Upstream connect / send / read | 3 / 8 / 25 s |

Limits use the socket peer, local to one gateway instance. Shared account limits in PostgreSQL still apply. Timeouts are inactivity limits. A timeout does not establish whether a write committed. Use the existing receipt and retry behavior. Never generate a new reservation just because the network dropped.

Request and error logs are disabled at the listener to avoid recording private paths and identifiers. This limits incident diagnostics. Use protected aggregate API metrics and independent external probes for certificate expiry, availability and unexpected reachability. Do not log full URLs, codes, cookies, bearer values or bodies at an upstream service. Real traffic, peak store NAT behavior and external alert delivery need verification before opening access.

## Rehearse and recover

Run [policy and browser tests](test_gateway.py) using the measurement Python environment and the preloaded pinned NGINX image. The Windows harness binds temporary loopback ports, uses host.docker.internal for its generated test upstream and keeps Dart device calls on a separate TLS socket. Chromium trusts the synthetic test context only. Separate Python HTTPS clients verify the ephemeral certificate and reject wrong names. [Seven-service rehearsal](test_stage.py) uses the production upstream mapping, actual packaged API and an isolated Docker network with no host port published. The [release lane](pipeline.py) runs both and records their timings.

On an incident stop new QR issuance, codes and saves, preserve receipt checks and expiry, and withdraw public traffic before rollback. Restore a previously tested compatible gateway configuration and valid key pair together. Test certificate, origin and mode again. In guest-only rollback deny account routes first, drain in-flight activity, then deactivate the provider in the API. Do not roll back stock holds, deletion records or consent data. Require separate approval for a public cutover.
