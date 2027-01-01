"""Offline checks for managed stations and per-origin route coverage."""

import base64
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

import native
import services
import traffic
from test_native import BASE

RIG = {"survey": "2100,2000,2,2,1000", "rigSha256": "a" * 64}
PROFILE = dict(
    BASE, services={"preview": "https://photo.retailfixture.dev"}, station=RIG
)


class Services(unittest.TestCase):
    def test_opt_in(self):
        def defines(plan):
            native.validate(plan)
            return dict(
                base64.b64decode(s).decode().split("=", 1)
                for s in native.flags(plan, "b" * 64).split(",")
            )

        self.assertNotIn("FV_STORE_DEPTH", defines(BASE))
        self.assertNotIn(
            "FV_STATION_SURVEY", defines(dict(BASE, paired=False, services={}))
        )
        self.assertEqual(
            services.render(BASE, "https://customer.example.net", "fv_blue"), ""
        )
        self.assertEqual(defines(PROFILE)["FV_STORE_DEPTH"], "true")
        self.assertEqual(defines(PROFILE)["FV_STATION_SURVEY"], RIG["survey"])
        restricted = dict(BASE, paired=False, outfits=False, services={})
        self.assertEqual(services.allowed(restricted), services.STORE)
        self.assertNotIn(
            "8445",
            services.render(restricted, "https://customer.example.net", "fv_green"),
        )

    def test_reject_invalid_profiles(self):
        for plan in (
            dict(BASE, station=RIG),
            dict(PROFILE, services={}),
            dict(PROFILE, services={"preview": BASE["api"]}),
            dict(PROFILE, station=dict(RIG, rigSha256="0" * 64)),
            dict(PROFILE, station=dict(RIG, rigSha256="b" * 63)),
            dict(PROFILE, station=dict(RIG, survey="2100,2000,2,2,9000")),
            dict(PROFILE, station=dict(RIG, survey="2100,2000,2,2,10\n")),
        ):
            with self.subTest(profile=plan), self.assertRaises(ValueError):
                native.validate(plan)
        for customer in (
            BASE["api"],
            BASE["identity"],
            PROFILE["services"]["preview"] + ":8443",
        ):
            with self.assertRaises(ValueError):
                services.render(PROFILE, customer, "fv_blue")

    def test_contracts(self):
        paths = set()
        for name in ("desk", "guest", "try-on", "staff-outfits"):
            spec = (
                Path(__file__).resolve().parents[1] / "backend" / f"openapi-{name}.json"
            )
            for path, methods in json.loads(spec.read_bytes())["paths"].items():
                if (
                    path.startswith(("/v2/", "/v3/", "/try-on/"))
                    and not path.startswith("/v3/guest/")
                    or path == "/v1/catalogue"
                ):
                    paths.update(
                        m.upper() + " " + re.sub(r"\{[^}]+\}", "{id}", path)
                        for m in methods
                    )
        store = services.allowed(PROFILE)
        preview = services.PREVIEW
        self.assertEqual(
            set(store + preview), paths | {"GET /try-on", "GET /try-on/client.js"}
        )
        self.assertEqual(len(set(store + preview)), len(store + preview))
        self.assertTrue(
            all("/try-on/" not in rule or "/review/" in rule for rule in store)
        )
        self.assertTrue(
            all(" /try-on" in rule and "/review/" not in rule for rule in preview)
        )

    def test_commissioning_rejects_wrong_gateway(self):
        route = traffic.Route(
            "blue", {"generation": 1, "image": "a" * 64, "environment": "staging"}
        )
        origin = "https://gateway:8443"
        body = traffic.config(origin, "guest", route, PROFILE)
        driver = Mock()
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name, body_bytes in traffic.notifications.files("staging").items():
                (root / name).write_bytes(body_bytes)
            (root / "active.conf").write_bytes(body)
            driver.inside.return_value = "wrong configuration"
            with self.assertRaises(ValueError):
                traffic.preflight(root, origin, "guest", route, PROFILE, driver)
            driver.stable.assert_not_called()
            driver.inside.return_value = body.decode("ascii").strip()
            traffic.preflight(root, origin, "guest", route, PROFILE, driver)
            driver.verify_service.assert_called_once_with(route, PROFILE)
            driver.stable.assert_called_once_with(route)
            driver.reload.assert_not_called()

    def test_mount_and_runtime(self):
        mount = {
            "Type": "volume",
            "Name": "fv-station-" + RIG["rigSha256"],
            "Destination": services.DIRECTORY,
            "RW": False,
            "Driver": "local",
        }
        route = SimpleNamespace(state={"image": "a" * 64})
        for change in (
            {"Type": "bind"},
            {"RW": True},
            {"Driver": "other"},
            {"Name": "other"},
            {"Destination": "/tmp"},
        ):
            driver = Mock()
            driver.docker.return_value = json.dumps([dict(mount, **change)])
            with self.assertRaises(ValueError):
                services.verify(driver, "app", route, PROFILE)
            self.assertEqual(driver.docker.call_count, 1)
        for result in ("bad", "verified"):
            driver = Mock()
            driver.docker.side_effect = [json.dumps([mount]), result]
            if result == "bad":
                with self.assertRaises(ValueError):
                    services.verify(driver, "app", route, PROFILE)
            else:
                services.verify(driver, "app", route, PROFILE)


if __name__ == "__main__":
    unittest.main()
