"""Single-host blue/green routing. Only apply() is the managed deployment entry point."""

import argparse
import ipaddress
import os
import re
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import approval
import gateway
import native
import notification_profile as notifications
import services
from native import checked, trusted
from witness import sync, write

SLOTS = {"blue": "api", "green": "api-green"}


class Route:
    def __init__(self, slot, state):
        checked(
            slot in SLOTS
            and approval.hex64(state["image"])
            and type(state["generation"]) is int
            and state["generation"] > 0,
            "Invalid route",
        )
        self.slot = slot
        self.state = state
        self.marker = slot + "-" + approval.fingerprint(state)


def config(origin, mode, route, plan=None):
    base = gateway.render(origin, mode)
    checked(base.count("api:8080 resolve") == 1, "Unknown gateway template")
    upstream = "fv_" + route.slot
    base = base.replace(
        "api:8080 resolve", SLOTS[route.slot] + ":8080 resolve"
    ).replace("store_api", upstream)
    # No public status path. Metrics bind only to a dedicated internal network in the overlay.
    private = """
    server {
        listen 127.0.0.1:8091;
        location = /route { return 200 'MARKER'; }
        location = /ready {
            proxy_pass http://UPSTREAM/health/ready;
            proxy_next_upstream off;
            proxy_connect_timeout 2s;
            proxy_read_timeout 3s;
        }
        location / { return 404; }
    }
    server {
        listen 8092;
        location = /internal/metrics {
            proxy_pass http://UPSTREAM;
            proxy_next_upstream off;
            proxy_connect_timeout 2s;
            proxy_read_timeout 3s;
        }
        location / { return 404; }
    }
""".replace("MARKER", route.marker).replace("UPSTREAM", upstream)
    private += services.render(plan, origin, upstream)
    return (base.rstrip()[:-1] + private + "}\n").encode("ascii")


def install(root, body):
    tmp = root / uuid4().hex
    write(tmp, body)
    os.replace(tmp, root / "active.conf")
    sync(root)


def switch(root, render, old, new, authorize, driver):
    a, b = old.state, new.state
    checked(
        a["environment"] == b["environment"]
        and old.slot != new.slot
        and b["generation"] == a["generation"] + 1
        and b["priorImage"] == a["image"]
        and a["image"] != b["image"]
        and a["native"] == b["native"]
        and a["compatibility"] == b["compatibility"],
        "Incompatible switch",
    )
    lock = root / "switch.lock"
    lock.touch(exist_ok=False)
    sync(root)
    keep = False
    try:
        previous, following = render(old), render(new)
        current = root / "active.conf"
        checked(
            not current.is_symlink() and current.read_bytes() == previous,
            "Unreconciled active route",
        )
        authorize("check")
        driver.probe(old)
        driver.ready(new)
        pending = driver.workers()
        checked(pending, "No active worker cohort")
        keep = True
        try:
            install(root, following)
            driver.reload()
            driver.probe(new)
            driver.drain(pending)
            driver.stable(new)
            checked(
                current.read_bytes() == following, "Concurrent configuration change"
            )
            authorize("commit")
            keep = False
        except Exception:
            # Abort the *uncommitted* move, never roll back the database or replay a write.
            keep = True
            authorize("abort")
            waiting = driver.workers()
            install(root, previous)
            driver.reload()
            driver.probe(old)
            driver.drain(waiting)
            driver.stable(old)
            keep = False
            raise
    finally:
        if not keep:
            lock.unlink()
            sync(root)


class DockerEdge:
    """The operator owns a dedicated Docker context, network and fixed container IDs."""

    def __init__(self, context, edge, blue, green, timeout=50):
        checked(
            re.fullmatch("[A-Za-z0-9][a-zA-Z0-9_.-]{0,79}", context)
            and all(approval.hex64(i) for i in (edge, blue, green))
            and len({edge, blue, green}) == 3,
            "Unexpected controller target",
        )
        checked(35 <= timeout <= 300, "Unsafe drain timeout")
        self.cmd = ["docker", "--context", context]
        self.edge = edge
        self.ids = {"blue": blue, "green": green}
        self.timeout = timeout
        self.image(edge, gateway.IMAGE)

    def docker(self, *args):
        p = subprocess.run(
            [*self.cmd, *args], capture_output=True, check=False, timeout=10
        )
        if p.returncode:
            raise RuntimeError("Router command failed")
        return p.stdout.decode().strip()

    def image(self, container, ref):
        expected = self.docker("image", "inspect", "--format", "{{.Id}}", ref)
        current = self.docker(
            "inspect", "--format", "{{.Image}} {{.State.Running}}", container
        )
        checked(current == expected + " true", "Unexpected runtime image")

    def verify_service(self, route, plan=None):
        # A matching image ID alone is insufficient if the launcher was replaced.
        container = self.ids[route.slot]
        ref = "sha256:" + route.state["image"]
        query = "{{json .Config.Entrypoint}} {{json .Config.Cmd}} {{json .Config.Healthcheck.Test}} {{.Config.User}}"
        expected = self.docker("image", "inspect", "--format", query, ref)
        actual = self.docker("inspect", "--format", query, container)
        checked(expected == actual, "Unexpected service launch configuration")
        checked(
            self.docker(
                "inspect",
                "--format",
                "{{.HostConfig.ReadonlyRootfs}} {{.HostConfig.Privileged}} {{len .Mounts}}",
                container,
            )
            == ("true false 1" if plan and "station" in plan else "true false 0"),
            "Unexpected service overrides",
        )
        self.image(container, ref)
        if plan and "services" in plan:
            services.verify(self, container, route, plan)

    def inside(self, *cmd):
        return self.docker("exec", self.edge, *cmd)

    def ready(self, route):
        container = self.ids[route.slot]
        self.image(container, "sha256:" + route.state["image"])
        checked(
            self.docker("inspect", "--format", "{{.State.Health.Status}}", container)
            == "healthy",
            "Target health",
        )
        # Check the exact upstream DNS target on the shared Docker network.
        network = "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}"
        addresses = set(self.docker("inspect", "--format", network, container).split())
        host = SLOTS[route.slot]
        ips = set()
        for row in self.inside("getent", "hosts", host).splitlines():
            addr = ipaddress.ip_address(row.split()[0])
            if isinstance(addr, ipaddress.IPv6Address):
                addr = addr.ipv4_mapped
            if addr:
                ips.add(str(addr))
        checked(len(ips) == 1 and ips <= addresses, "Unexpected service address")
        self.get(host + ":8080/health/ready")

    def get(self, path):
        return self.inside("wget", "-T", "4", "-q", "-O", "-", "http://" + path)

    def reload(self):
        self.inside("nginx", "-c", "/routes/active.conf", "-t")
        self.inside("nginx", "-c", "/routes/active.conf", "-s", "reload")

    def workers(self):
        raw = self.inside(
            "sh",
            "-ec",
            """for p in $(cat /proc/1/task/1/children); do
      if [ -r /proc/$p/cmdline ] && grep -aq "nginx: worker process" /proc/$p/cmdline; then echo "$p"; fi
    done""",
        )
        return set(raw.split())

    def probe(self, route):
        self.ready(route)
        limit = time.monotonic() + 10
        while self.get("127.0.0.1:8091/route") != route.marker:
            checked(time.monotonic() < limit, "Route not active")
            time.sleep(0.2)
        self.get("127.0.0.1:8091/ready")

    def stable(self, route):
        for _ in range(2):
            time.sleep(1)
            self.probe(route)
        checked(len(self.workers()) >= 2, "Degraded worker pool")

    def drain(self, initial):
        limit = time.monotonic() + self.timeout
        while initial & self.workers():
            checked(time.monotonic() < limit, "Drain incomplete")
            time.sleep(0.25)


def apply(args, root, origin, mode, slot, driver):
    """Use P8.01 verify inputs. Keep both images running until a separate retirement decision."""
    checked(args.action == "verify", "Verify inputs only")
    p = trusted(args.policy, args.pin)
    checked(p["operation"] in ("backend", "rollback"), "Bootstrap separately")
    plan = native.validate(trusted(args.plan, p["plan"]))
    previous = trusted(args.state, p["previous"])
    target = approval.transition(p, previous, plan)

    verified = None

    def authorize(step):
        nonlocal verified
        checked(trusted(args.state, p["previous"]) == previous, "History drift")
        verify_alerts(Path(root), args, driver, p["environment"])
        if step == "check":
            verified = approval.run(args)
            driver.verify_service(Route(slot, previous), plan)
            driver.verify_service(
                Route("green" if slot == "blue" else "blue", target), plan
            )
        elif step == "commit":
            driver.verify_service(
                Route("green" if slot == "blue" else "blue", target), plan
            )
            approval.validate(p, int(time.time()))
            checked(
                verified
                == approval.verify_documents(
                    args.evidence, p, target, int(time.time())
                ),
                "Evidence changed during switch",
            )
            approval.record(args.state, p, target)

    switch(
        Path(root),
        lambda r: config(origin, mode, r, plan),
        Route(slot, previous),
        Route("green" if slot == "blue" else "blue", target),
        authorize,
        driver,
    )
    return target


def preflight(root, origin, mode, route, plan, driver):
    """Read-only commissioning check before any upstream forwards traffic."""
    checked("services" in plan, "Managed services required")
    notifications.verify(root, route.state["environment"])
    expected = config(origin, mode, route, plan)
    current = root / "active.conf"
    checked(
        not (root / "switch.lock").exists()
        and not current.is_symlink()
        and current.read_bytes() == expected
        and driver.inside("cat", "/routes/active.conf")
        == expected.decode("ascii").strip(),
        "Unreconciled managed routes",
    )
    driver.inside("nginx", "-t", "-c", "/routes/active.conf")
    driver.verify_service(route, plan)
    driver.stable(route)


def verify_alerts(root, args, driver, environment):
    notifications.verify(root, environment)
    if (
        notifications.profile(environment) == "production"
        or args.monitor
        or args.router
    ):
        notifications.runtime(driver, environment, args.monitor, args.router)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ["render", "preflight", "apply"]:
        cmd = sub.add_parser(command)
        cmd.add_argument("--root", type=Path, required=True)
        cmd.add_argument("--origin", required=True)
        cmd.add_argument("--mode", choices=("account", "guest"), required=True)
        cmd.add_argument("--slot", choices=tuple(SLOTS), required=True)
        cmd.add_argument("--state", type=Path, required=True)
        cmd.add_argument("--pin", required=True)
        if command == "render":
            cmd.add_argument("--plan", type=Path)
        if command == "apply":
            for field in ("policy", "plan", "evidence", "linux", "native"):
                cmd.add_argument("--" + field, type=Path, required=True)
        if command == "preflight":
            cmd.add_argument("--plan", type=Path, required=True)
        if command in ("apply", "preflight"):
            for field in ("monitor", "router"):
                cmd.add_argument("--" + field)
            for field in ("context", "edge", "blue", "green"):
                cmd.add_argument("--" + field, required=True)
    args = parser.parse_args()
    if args.command in ("render", "preflight"):
        route = Route(args.slot, trusted(args.state, args.pin))
        plan = (
            native.validate(trusted(args.plan, route.state["plan"]))
            if args.plan
            else None
        )
        if args.command == "preflight":
            driver = DockerEdge(args.context, args.edge, args.blue, args.green)
            verify_alerts(args.root, args, driver, route.state["environment"])
            preflight(args.root, args.origin, args.mode, route, plan, driver)
            print("Active service profile verified. No traffic changed.")
            return
        body = config(args.origin, args.mode, route, plan)
        profiles = notifications.files(route.state["environment"])
        args.root.mkdir(exist_ok=False)
        write(args.root / "active.conf", body)
        for name, data in profiles.items():
            write(args.root / name, data)
        return
    args.action = "verify"
    driver = DockerEdge(args.context, args.edge, args.blue, args.green)
    state = apply(args, args.root, args.origin, args.mode, args.slot, driver)
    print(
        "Verified active generation", state["generation"], approval.fingerprint(state)
    )


if __name__ == "__main__":
    main()
