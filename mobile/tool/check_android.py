"""Check store Android assets in a debug APK or a local release bundle."""

import os
import subprocess
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

MOBILE = Path(__file__).resolve().parents[1]
HOST = MOBILE / "android/app/src/main"
BUNDLE = MOBILE / "build/flutter_assets"
ANDROID = "{http://schemas.android.com/apk/res/android}"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_store_manifest(root, *, release=False, station=False):
    """Audit store permissions and privacy flags, including plugin additions."""
    package = "ai.fashionvision.store" + ("" if release else ".debug")
    require(root.tag == "manifest" and root.get("package") == package,
            "Unexpected store package")
    permissions = {
        p.get(ANDROID + "name") for p in root if p.tag.startswith("uses-permission")
    }
    expected = {
        "android.permission.INTERNET",
        "android.permission.ACCESS_NETWORK_STATE",
        "android.permission.WAKE_LOCK",
        package + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION",
    }
    if station:
        require(release, "Expected managed release")
        expected -= {"android.permission.ACCESS_NETWORK_STATE", "android.permission.WAKE_LOCK"}
        expected.add("android.permission.CAMERA")
    require(permissions == expected, "Review packaged store permissions")
    apps = root.findall("application")
    require(len(apps) == 1, "Expected one store application")
    app = apps[0]
    for flag in ("allowBackup", "usesCleartextTraffic"):
        require(app.get(ANDROID + flag) == "false", f"Check packaged {flag}")
    require(app.get(ANDROID + "debuggable", "false") == ("false" if release else "true"),
            "Check packaged debuggable")
    activities = app.findall("activity")
    require(len(activities) == 1 and app.find("activity-alias") is None,
            "Review packaged activities")
    activity = activities[0]
    require(activity.get(ANDROID + "name") == "ai.fashionvision.store.MainActivity",
            "Unexpected store activity")
    require(activity.get(ANDROID + "excludeFromRecents") == "true",
            "Check recent apps visibility")


def inspect_store_debug(apk):
    sdk = os.environ.get("ANDROID_HOME")
    require(sdk, "Set ANDROID_HOME to the Android SDK")
    name = "apkanalyzer.bat" if os.name == "nt" else "apkanalyzer"
    analyzer = Path(sdk) / "cmdline-tools" / "latest" / "bin" / name
    require(analyzer.is_file(), "Android SDK apkanalyzer unavailable")
    result = subprocess.run(
        [analyzer, "manifest", "print", apk.name], cwd=apk.parent,
        check=True, stdout=subprocess.PIPE, timeout=60,
    )
    check_store_manifest(ElementTree.fromstring(result.stdout))
    print("Store debug APK permissions, activity and privacy flags checked.")


def inventory(root):
    return {
        file.relative_to(root): sha256(file.read_bytes()).digest()
        for file in root.rglob("*")
        if file.is_file()
    }


def check_apk(path, source, samples, *, bundle=False):
    root = "base/" if bundle else ""
    flutter = root + "assets/flutter_assets/"
    prefix = flutter + "assets/"
    with ZipFile(path) as apk:
        require(apk.testzip() is None, "Android archive failed integrity check")
        names = apk.namelist()
        require(len(set(names)) == len(names), "Duplicate Android entries")
        require(root + "lib/arm64-v8a/libflutter.so" in names, "Missing ARM64 engine")
        require(("base/dex/classes.dex" if bundle else "classes.dex") in names,
                "Missing Android classes")
        font = flutter + "fonts/MaterialIcons-Regular.otf"
        require(font in names and apk.getinfo(font).file_size > 0,
                "Missing Material icons for store selection")
        if bundle:
            require("BundleConfig.pb" in names and "base/manifest/AndroidManifest.xml" in names,
                    "Missing bundle metadata")
            require(flutter + "kernel_blob.bin" not in names, "Debug kernel in release")
            for abi in ("arm64-v8a", "armeabi-v7a", "x86_64"):
                for lib in ("libapp.so", "libflutter.so"):
                    require(f"base/lib/{abi}/{lib}" in names, f"Missing {abi} {lib}")
        assets = {
            Path(name.removeprefix(prefix)): sha256(apk.read(name)).digest()
            for name in names if name.startswith(prefix) and not name.endswith("/")
        }
        require(source == assets, "Android assets differ from source")
        require(samples.isdisjoint(assets.values()), "Test images found in app assets")
        print(f"Archive integrity, icons and {len(assets)} app assets checked.")


def main():
    parser = ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--apk", type=Path, help="Also inspect a built debug APK")
    target.add_argument("--store-debug", action="store_true",
                        help="Inspect the standard store debug APK and merged manifest")
    target.add_argument("--release-bundle", type=Path,
                        help="Check local release packaging only, without requiring debug assets")
    options = parser.parse_args()
    manifest = ElementTree.parse(HOST / "AndroidManifest.xml")
    app = manifest.find("application")
    require(app is not None, "Missing Android application")
    for flag in ["allowBackup", "usesCleartextTraffic"]:
        require(app.get(ANDROID + flag) == "false", f"Check {flag}")
    permissions = {p.get(ANDROID + "name") for p in manifest.findall("uses-permission")}
    require(permissions == {"android.permission.INTERNET"}, "Review changed permissions")
    activity = app.find("activity")
    require(activity is not None and activity.get(ANDROID + "name") == ".MainActivity",
            "Unexpected launch activity")
    generated = HOST / "java/io/flutter/plugins/GeneratedPluginRegistrant.java"
    require(generated.is_file() and "new io.flutter.plugins.videoplayer.VideoPlayerPlugin()"
            in generated.read_text(encoding="utf-8"), "Run flutter pub get to register video")
    source = inventory(MOBILE / "assets")
    demos = inventory(MOBILE / "test/gallery")
    samples = set(demos.values()) | {sha256((MOBILE / "test/demo_qr.png").read_bytes()).digest()}
    if options.release_bundle:
        check_apk(options.release_bundle, source, samples, bundle=True)
        merged = MOBILE / ("build/app/intermediates/merged_manifests/release/"
                           "processReleaseManifest/AndroidManifest.xml")
        require(merged.is_file(), "Build the local release manifest first")
        check_store_manifest(ElementTree.parse(merged).getroot(), release=True)
        print("Local merged release manifest checked separately from bundle assets.")
        print("Signing and service access remain separate checks.")
        return
    require((BUNDLE / "kernel_blob.bin").is_file(), "Build the Flutter debug bundle first")
    bundled = inventory(BUNDLE / "assets")
    require(source == bundled, "Bundled app assets differ from source")
    for required in ["motion/thinking.mp4", "fonts/Outfit.ttf", "fonts/OFL.txt",
                     "collection/origami.png", "welcome/brand.png"]:
        require(Path(required) in bundled, f"Missing {required}")
    require(samples.isdisjoint(bundled.values()), "Test gallery or QR found in assets")
    print(f"Source manifest, video registration and {len(bundled)} app assets checked.")
    if options.store_debug:
        apk = MOBILE / "build/app/outputs/flutter-apk/app-debug.apk"
        check_apk(apk, source, samples)
        inspect_store_debug(apk)
        print("Check signing and actual device behaviour separately.")
        return
    if options.apk:
        check_apk(options.apk, source, samples)
    print("Check signing, merged permissions and actual device behaviour separately.")


if __name__ == "__main__":
    main()
