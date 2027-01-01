"""Synthetic Android manifest checks for debug and release store builds."""

import unittest
from xml.etree import ElementTree as ET

from check_android import ANDROID, check_store_manifest


def example():
    package = "ai.fashionvision.store.debug"
    root = ET.Element("manifest", package=package)
    for name in (
        "android.permission.INTERNET",
        "android.permission.ACCESS_NETWORK_STATE",
        "android.permission.WAKE_LOCK",
        package + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION",
    ):
        ET.SubElement(root, "uses-permission", {ANDROID + "name": name})
    app = ET.SubElement(
        root,
        "application",
        {
            ANDROID + "allowBackup": "false",
            ANDROID + "usesCleartextTraffic": "false",
            ANDROID + "debuggable": "true",
        },
    )
    ET.SubElement(
        app,
        "activity",
        {
            ANDROID + "name": "ai.fashionvision.store.MainActivity",
            ANDROID + "excludeFromRecents": "true",
        },
    )
    return root


class PackagedStore(unittest.TestCase):
    def test_release_requires_store_id_and_no_debug_access(self):
        root = example()
        with self.assertRaises(SystemExit):
            check_store_manifest(root, release=True)
        package = "ai.fashionvision.store"
        root.set("package", package)
        for node in root.findall("uses-permission"):
            name = node.get(ANDROID + "name")
            node.set(ANDROID + "name", name.replace(package + ".debug", package))
        with self.assertRaises(SystemExit):
            check_store_manifest(root, release=True)
        root.find("application").attrib.pop(ANDROID + "debuggable")
        check_store_manifest(root, release=True)
        ET.SubElement(root, "uses-permission", {ANDROID + "name": "android.permission.CAMERA"})
        with self.assertRaises(SystemExit):
            check_store_manifest(root, release=True)

    def test_known_debug_build(self):
        check_store_manifest(example())

    def test_camera_added_by_dependency(self):
        for tag in (
            "uses-permission",
            "uses-permission-sdk-23",
            "uses-permission-sdk-m",
        ):
            root = example()
            ET.SubElement(root, tag, {ANDROID + "name": "android.permission.CAMERA"})
            with self.assertRaises(SystemExit):
                check_store_manifest(root)

    def test_backup_network_and_recents(self):
        for flag in ("allowBackup", "usesCleartextTraffic", "excludeFromRecents"):
            root = example()
            node = root.find(
                "application/activity"
                if flag == "excludeFromRecents"
                else "application"
            )
            del node.attrib[ANDROID + flag]
            with self.assertRaises(SystemExit):
                check_store_manifest(root)

    def test_different_package(self):
        root = example()
        root.set("package", "ai.fashionvision.store.walkthrough")
        with self.assertRaises(SystemExit):
            check_store_manifest(root)

    def test_extra_activity_or_alias(self):
        for name in ("activity", "activity-alias"):
            root = example()
            ET.SubElement(root.find("application"), name)
            with self.assertRaises(SystemExit):
                check_store_manifest(root)


if __name__ == "__main__":
    unittest.main()
