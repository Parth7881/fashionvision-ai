"""Deterministic alert configuration, derived from independently pinned release state."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRODUCTION_HOST = "fv-ops-production"


def profile(environment):
    if environment in ("production", "store-prod"):
        return "production"
    if environment == "staging":
        return "staging"
    raise ValueError("Unmapped alert environment")


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Review changed alert template")
    return text.replace(old, new)


def files(environment, *, routed=True):
    label = profile(environment)
    monitor = (ROOT / "prometheus.yml").read_text(encoding="ascii")
    router = (ROOT / "alertmanager.yml").read_text(encoding="ascii")
    monitor = once(
        monitor,
        "external_labels: {environment: staging}",
        "external_labels: {environment: " + label + "}",
    )
    if routed:
        monitor = once(monitor, "api:8080", "gateway:8092")
    router = once(router, 'environment="staging"', f'environment="{label}"')
    router = once(router, "environment: staging", "environment: " + label)
    if label == "production":
        router = once(
            router,
            "https://fv-alert-sink:9443/v1/alerts",
            f"https://{PRODUCTION_HOST}:9443/v1/alerts",
        )
        if "staging" in router + monitor or "fv-alert-sink" in router:
            raise ValueError("Staging setting in production")
    return {
        "monitor.yml": monitor.encode("ascii"),
        "router.yml": router.encode("ascii"),
    }


def verify(root, environment):
    for name, body in files(environment).items():
        path = root / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != body:
            raise ValueError("Alert profile configuration mismatch")


def runtime(driver, environment, monitor, router):
    """Inspect actual mounted content in the two selected containers without reading secrets."""
    import re

    for cid in (monitor, router):
        if not isinstance(cid, str) or not re.fullmatch("[a-f0-9]{64}", cid):
            raise ValueError("Full monitoring container IDs required")
    if monitor == router:
        raise ValueError("Distinct monitoring services required")
    expected = files(environment)
    for cid, path, body in (
        (monitor, "/etc/prometheus/prometheus.yml", expected["monitor.yml"]),
        (monitor, "/etc/prometheus/alerts.yml", (ROOT / "alerts.yml").read_bytes()),
        (router, "/etc/alertmanager/fv.yml", expected["router.yml"]),
    ):
        # Preserve embedded newlines across Windows checkouts. docker() strips outer whitespace.
        data = driver.docker("exec", cid, "cat", path)
        if data != body.decode("utf-8").strip():
            raise ValueError("Running alert configuration mismatch")
