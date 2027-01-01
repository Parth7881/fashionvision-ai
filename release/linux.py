"""Build from an allowlist, smoke by immutable ID and save the exact tested image."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(run):
    if not re.fullmatch("[0-9a-f]{32}", run):
        raise ValueError("Bad candidate id")
    out = ROOT / "tmp" / ("release-" + run) / "linux"
    out.mkdir(parents=True)
    context = out / "input.tar"
    docker = ["docker", "--context", "desktop-linux"]
    subprocess.run(
        ["node", "guest/build.mjs", "--check"], cwd=ROOT / "staff", check=True
    )
    subprocess.run(
        [
            sys.executable,
            "-B",
            "backend/package_try_on.py",
            "tmp/p7-wheelhouse",
            context,
            "--reader-wheels",
            "tmp/reader-wheels",
        ],
        cwd=ROOT,
        check=True,
    )
    with context.open("rb") as source:
        subprocess.run(
            [
                *docker,
                "build",
                "--network=none",
                "--pull=false",
                "--iidfile",
                out / "image.id",
                "-",
            ],
            stdin=source,
            check=True,
            timeout=900,
        )
    image = (out / "image.id").read_text().strip()
    if not re.fullmatch("sha256:[0-9a-f]{64}", image):
        raise RuntimeError("Invalid local image ID")
    subprocess.run(
        [sys.executable, "-B", "backend/test_linux_release.py", image, "--staff-setup"],
        check=True,
        cwd=ROOT,
        timeout=300,
    )
    subprocess.run(
        [*docker, "image", "save", "--output", out / "image.tar", image],
        check=True,
        timeout=300,
    )


if __name__ == "__main__":
    build(sys.argv[1])
