# Managed station and separate HTTPS listeners

Use the tools from the reviewed source checkout. Keep the provider files, private keys, environment and release evidence outside the checkout. This path requires a controlled Docker host. It does not provision an instrument, certify measurements or publish any service.

## 1. Approve a profile

Extend the [native plan](NATIVE.md) before computing its digest. Absence of services preserves customer-only routing. An empty services object adds private store access when paired is false. For paired preview add the distinct preview origin. Only the optional station enables managed depth. Example fragments below use fabricated values and cannot commission a site.

```json
{
  "services": {"preview":"https://photo.retailfixture.dev"},
  "station": {
    "survey":"2100,2000,2,2,1000",
    "rigSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  }
}
```

Use the approved wall distance, station distance, respective errors in millimetres and scale error in ppm. Validate with the physical survey and commissioned rig. Pin the SHA-256 of the exact installed rig.json bytes. The database profile for this store and device must carry the same survey, lens and build and remain valid. Confirm camera and model licensing separately. Run `python -B mobile/tool/release_try_on.py rehearse-station` for an isolated packaging exercise only. Check that installing a new profile, origin, rig or survey triggers fresh native approval and a controlled bootstrap. Keep the old deployment available until that transition is independently approved.

## 2. Assemble privately

Follow [continuity](CONTINUITY.md) with the additional `--plan PLAN` argument to traffic.py render. Its pin is the active state digest. A missing plan renders only the legacy customer gateway. Put the following overlays after compose.routes.yaml in order.

| Overlay | Required input | Host loopback |
| --- | --- | --- |
| [Store](compose.store.yaml) | FV_STORE_CHAIN and FV_STORE_KEY for the plan API host | 18444 |
| [Paired preview](compose.preview.yaml) only for paired services | FV_PREVIEW_CHAIN and FV_PREVIEW_KEY for the separate preview host | 18445 |
| [Station](compose.station.yaml) only for managed measurement | FV_RIG_SHA256 and FV_STATION_SURVEY from the approved plan | No listener |

Keep customer traffic on 18443. Route each hostname using TLS pass-through from port 443 with original SNI and Host intact. Allow only enrolled store networks or a private VPN to reach the store origin. Block public forwarding to 18444. Enforce the intended network policy before starting traffic. Control access to host loopback and the Docker daemon. Leave API, monitoring and sensor ports unpublished. Separate network access does not replace staff authentication, device enrolment or branch authorization.

Both API environments require FV_STAFF_DESKTOP=1, matching FV_OUTFIT_RANKING and a complete public verification key and staff configuration with FV_STAFF_ISSUER equal to the plan identity plus /auth/v1. Browser preflight is forwarded only for the desktop paths. The API remains responsible for allowing https://tauri.localhost and checking credentials. Set staff setup, branch desk, import, receiving, counter and review flags and their dependencies for the approved features per the [backend guide](../backend/README.md). A route does not enable a backend feature. Paired preview requires FV_TRY_ON=1, matching FV_TRY_ORIGIN, each slot's own FV_TRY_IMAGE_SHA256 (64 lowercase hex digits), approved assets and [vault and worker controls](../backend/TRY_ON.md). Never reuse fixture data. Check each enabled flow using an authorized test identity before opening access.

For a station, commission a local named volume fv-station-<rigSha256> outside Compose. Only the trusted instrument driver writes to it. Give UID 65532 a private 0700 directory, a restricted regular rig.json and distinct front.sock and back.sock Unix sockets there. The overlay mounts this volume read-only at /run/fv-station on both replicas and sets FV_DEPTH_RIG. Paths in the rig must match those absolute paths. No trial or alternate depth socket can be combined. A read-only client mount still permits socket communication. The driver is a trusted component. Protect its identity and verify synchronization and physical accuracy separately.

## 3. Verify and switch

While forwarding is disabled, use full immutable container IDs and the independently approved state digest.

```text
python -B release/traffic.py preflight --root ROUTES --origin ORIGIN --mode guest --slot blue --state STATE --pin ACTIVE_DIGEST --plan PLAN --context CONTEXT --edge EDGE --blue BLUE --green GREEN
```

Use the approved customer mode and active slot. For production add --monitor MONITOR_CONTAINER_ID and --router ALERTMANAGER_CONTAINER_ID to preflight and apply as described in the [delivery guide](DELIVERY.md). This read-only check compares the generated and mounted configuration, validates syntax, active image, feature settings and optional station mount, then checks readiness. Confirm certificates, DNS, staff authentication, preview isolation and refusal of external store requests from the actual ingress before enabling forwarding. Hold on any failure. Preflight alone cannot verify an external network or a real sensor.

Use the normal approved traffic.py apply procedure for a compatible backend change or rollback. Its pin is the new policy digest. Both slots are checked before switching and the destination is rechecked before recording. Keep both running until drain and reconciliation complete. For a failed switch follow the lock recovery in the continuity guide. Never replay a write manually without checking its outcome.

Envelope limits in bytes are 7,000,000 for preview upload, 5,700,000 for catalogue upload, 196,608 for counter, 16,000 for other import writes and 99,999 for other writes. Application validation may further restrict content. Test TLS routes with test_traffic.py and the synthetic Linux sensor transport with test_station_mount.py against a disposable environment. No human input is required.
