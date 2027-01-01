"""Real promtool checks in a disposable no-network container."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import notification_profile as notifications

HERE = Path(__file__).resolve().parent
PROM = "prom/prometheus@sha256:38c3b05c3bc744ff1b0b7b4eb82196026442845e62a1e2073795565da506d7a2"
ROUTER = "prom/alertmanager@sha256:4e3d029e69c7f61dd53a2b31a3dc427a2b81736cffca185c0854075e07969e36"
DOCKER = ["docker", "--context", "desktop-linux"]


def run(deployment="staging"):
    label = notifications.profile(deployment)
    other = "staging" if label == "production" else "production"
    outward = (
        "ScrapeFailed",
        "PreviewWatchStalled",
        "PreviewUnhealthy",
        "StockWatchStalled",
        "StockAuditOverdue",
        "StockQuarantined",
        "DatabaseNotReady",
        "CleanupStalled",
        "RequestsFailing",
        "SlowRequests",
        "NearCapacity",
    )
    declared = {
        line.split()[-1]
        for line in (HERE / "alerts.yml").read_text().splitlines()
        if "- alert:" in line
    }
    if declared != {*outward, "DeliveryUnavailable", "DeliveryRequestsFailed"}:
        raise AssertionError(
            "Classify each new alert and verify its route before release"
        )
    cases = []
    for fail in (True, False):
        signals = {
            "up": "0" if fail else "1",
            "fv_ready": "0" if fail else "1",
            "fv_expiry_stale": "1" if fail else "0",
            "fv_expiry_oldest_seconds": "0",
            "fv_preview_watch_stale": "1" if fail else "0",
            "fv_preview_unhealthy": "1" if fail else "0",
            "fv_stock_watch_stale": "1" if fail else "0",
            "fv_stock_audit_overdue": "1" if fail else "0",
            "fv_stock_held": "1" if fail else "0",
            "fv_inflight": "24" if fail else "23",
            "fv_requests_total": "0+10",
            "fv_errors_total": "0+1" if fail else "0",
            "fv_slow_total": "0+2" if fail else "0+1",
        }
        alerts = []
        for name in outward:
            severity = "warn" if name in ("NearCapacity", "SlowRequests") else "page"
            alarms = [{"exp_labels": {"job": "fv", "severity": severity}}]
            for at, expected in (("15s", []), ("6m", alarms if fail else [])):
                alerts.append(
                    {"eval_time": at, "alertname": name, "exp_alerts": expected}
                )
        cases.append(
            {
                "interval": "15s",
                "input_series": [
                    {"series": k + '{job="fv"}', "values": v + "x32"}
                    for k, v in signals.items()
                ],
                "alert_rule_test": alerts,
            }
        )
    for metric in ("wrong_build", "overdue", "unsettled", "unverified_removal", "slow"):
        cases.append(
            {
                "interval": "15s",
                "input_series": [
                    {"series": 'up{job="fv"}', "values": "1x12"},
                    {
                        "series": "fv_preview_" + metric + '{job="fv"}',
                        "values": "1x4 0x7",
                    },
                    {"series": 'fv_stock_held{job="fv"}', "values": "1x4 0x7"},
                    *[
                        {
                            "series": "fv_" + job + '_watch_stale{job="fv"}',
                            "values": "_ _ _ _ _ 0x7",
                        }
                        for job in ("preview", "stock")
                    ],
                ],
                "alert_rule_test": [
                    {
                        "alertname": name,
                        "eval_time": at,
                        "exp_alerts": [
                            {"exp_labels": {"job": "fv", "severity": "page"}}
                        ]
                        if at == "1m"
                        else [],
                    }
                    for name in (
                        "PreviewWatchStalled",
                        "StockWatchStalled",
                        "PreviewUnhealthy",
                        "StockQuarantined",
                    )
                    for at in ("1m", "2m")
                ],
            }
        )
    for failed in [False, True]:
        labels = {"severity": "page"}
        cases.append(
            {
                "interval": "15s",
                "input_series": [
                    {
                        "series": 'up{job="delivery"}',
                        "values": "0x5 1x27" if failed else "1x33",
                    },
                    {
                        "series": 'alertmanager_notification_requests_failed_total{job="delivery",integration="webhook"}',
                        "values": "0 1x32" if failed else "0x33",
                    },
                ],
                "alert_rule_test": [
                    {
                        "alertname": name,
                        "eval_time": at,
                        "exp_alerts": [{"exp_labels": expected}]
                        if failed and at == "1m"
                        else [],
                    }
                    for name, expected in [
                        ("DeliveryUnavailable", {**labels, "job": "delivery"}),
                        ("DeliveryRequestsFailed", labels),
                    ]
                    for at in ["1m", "7m"]
                ],
            }
        )
    for signals, name, labels in [
        ([], "DeliveryUnavailable", {"job": "delivery"}),
        (
            [
                ('up{job="delivery"}', "1x32"),
                ('alertmanager_config_last_reload_successful{job="delivery"}', "0x32"),
            ],
            "DeliveryUnavailable",
            {"job": "delivery"},
        ),
        (
            [
                (
                    'alertmanager_notification_requests_failed_total{job="delivery",integration="webhook"}',
                    "2x32",
                )
            ],
            "DeliveryRequestsFailed",
            {},
        ),
        (
            [
                (
                    'alertmanager_notifications_failed_total{job="delivery",integration="webhook"}',
                    "0 1x31",
                )
            ],
            "DeliveryRequestsFailed",
            {},
        ),
    ]:
        cases.append(
            {
                "interval": "15s",
                "input_series": [{"series": k, "values": v} for k, v in signals],
                "alert_rule_test": [
                    {
                        "alertname": name,
                        "eval_time": "1m",
                        "exp_alerts": [{"exp_labels": {"severity": "page", **labels}}],
                    }
                ],
            }
        )
    with tempfile.TemporaryDirectory(dir=HERE.parent / "tmp") as tmp:
        target = Path(tmp)
        shutil.copyfile(HERE / "alerts.yml", target / "alerts.yml")
        profile = notifications.files(label)
        (target / "prometheus.yml").write_bytes(profile["monitor.yml"])
        (target / "router.yml").write_bytes(profile["router.yml"])
        (target / "test.yml").write_text(
            json.dumps(
                {
                    "rule_files": ["alerts.yml"],
                    "evaluation_interval": "15s",
                    "tests": cases,
                }
            )
        )
        (target / "scrape").write_text("synthetic-validation-only")
        (target / "api.env").write_text("FV_METRICS_TOKEN=synthetic-validation-only\n")
        env = dict(
            os.environ,
            FV_IMAGE="local.invalid/fv@sha256:" + "a" * 64,
            FV_API_ENV=str(target / "api.env"),
            FV_WORKER_FILE=str(target / "scrape"),
            FV_PREVIEW_WATCH_FILE=str(target / "scrape"),
            FV_STOCK_WATCH_FILE=str(target / "scrape"),
            FV_SCRAPE_FILE=str(target / "scrape"),
            FV_DB_NET="isolated",
            FV_PAGE_NET="isolated-alerts",
            FV_DELIVERY_CA=str(target / "scrape"),
            FV_DELIVERY_TOKEN=str(target / "scrape"),
        )
        base = [
            *DOCKER,
            "compose",
            "--env-file",
            target / "api.env",
            "-f",
            HERE / "compose.yaml",
        ]
        overlay = [*base, "-f", HERE / "compose.alerts.yaml"]
        keys = ["FV_DELIVERY_TOKEN", "FV_DELIVERY_CA"]
        if label == "production":
            keys = [
                "FV_PROD_DELIVERY_TOKEN",
                "FV_PROD_DELIVERY_CA",
                "FV_PROD_PAGE_NET",
                "FV_ROUTES",
            ]
            env.update(
                FV_PROD_DELIVERY_TOKEN=str(target / "scrape"),
                FV_PROD_DELIVERY_CA=str(target / "scrape"),
                FV_PROD_PAGE_NET="isolated-prod",
                FV_ROUTES=str(target),
            )
            overlay[-1] = HERE / "compose.production.yaml"
        for args in (base, overlay):
            subprocess.run(
                [*args, "config", "--quiet"], env=env, check=True, timeout=30
            )
        for key in keys:
            invalid = subprocess.run(
                [*overlay, "config", "--quiet"],
                env={**env, key: ""},
                check=False,
                capture_output=True,
                timeout=30,
            )
            if invalid.returncode == 0 or key.encode() not in invalid.stderr:
                raise AssertionError(
                    "Missing delivery secret was not rejected as expected"
                )
        amtool = [
            *DOCKER,
            "run",
            "--rm",
            "--network=none",
            "--pull=never",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "-v",
            str(target / "router.yml") + ":/config.yml:ro",
            "--entrypoint=/bin/amtool",
            ROUTER,
        ]
        subprocess.run([*amtool, "check-config", "/config.yml"], check=True, timeout=60)
        for name, severity, environment, expected in [
            *(
                (
                    alert,
                    "warn" if alert in ("NearCapacity", "SlowRequests") else "page",
                    label,
                    "store-operations",
                )
                for alert in outward
            ),
            ("StockQuarantined", "page", other, "reject"),
            ("StockQuarantined", "debug", label, "reject"),
            ("DeliveryRequestsFailed", "page", label, "reject"),
            ("DeliveryUnavailable", "page", label, "reject"),
            ("Unknown", "page", label, "reject"),
        ]:
            subprocess.run(
                [
                    *amtool,
                    "config",
                    "routes",
                    "test",
                    "--config.file=/config.yml",
                    "--verify.receivers=" + expected,
                    "alertname=" + name,
                    "severity=" + severity,
                    "environment=" + environment,
                ],
                check=True,
                timeout=30,
            )
        for action in (
            ["check", "config", "prometheus.yml"],
            ["test", "rules", "test.yml"],
        ):
            subprocess.run(
                [
                    *DOCKER,
                    "run",
                    "--rm",
                    "--network=none",
                    "--pull=never",
                    "--read-only",
                    "--tmpfs",
                    "/tmp:rw,noexec,nosuid,size=64m",
                    "--cap-drop=ALL",
                    "--security-opt=no-new-privileges",
                    "-v",
                    tmp + ":/run/secrets:ro",
                    "-w",
                    "/run/secrets",
                    "--entrypoint=/bin/promtool",
                    PROM,
                    *action,
                ],
                check=True,
                timeout=90,
            )


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "staging")
