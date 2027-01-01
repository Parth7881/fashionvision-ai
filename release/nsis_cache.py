"""Stage only the reviewed Tauri NSIS archive into an empty build cache."""

import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SHA256 = "ba63dffc4410ee89193e1cb5a41989991bd77c61068da17e3156d136b7b0b3d8"
ROOT = "nsis-3.13"
REQUIRED = {"makensis.exe", "Bin/makensis.exe", "Stubs/zlib-x86-unicode"}


def extract(archive, cache):
    if archive.stat().st_size > 32 * 1024**2:
        raise ValueError("Unexpected NSIS package size")
    with archive.open("rb") as stream:
        if hashlib.sha256(stream.read()).hexdigest() != SHA256:
            raise ValueError("Unexpected NSIS archive")
        with ZipFile(stream) as bundle:
            cache.mkdir(parents=True, exist_ok=False)
            for item in bundle.infolist():
                name = item.filename
                if (
                    not name.startswith(ROOT + "/")
                    or "\\" in name
                    or ".." in name.split("/")
                ):
                    raise ValueError("Unexpected NSIS member")
                if item.is_dir():
                    continue
                file = cache / name
                file.parent.mkdir(parents=True, exist_ok=True)
                expected = bundle.read(item)
                with file.open("xb") as target:
                    target.write(expected)
                if file.read_bytes() != expected:
                    raise ValueError("NSIS extraction mismatch")
            if not all((cache / ROOT / key).is_file() for key in REQUIRED):
                raise ValueError("Incomplete NSIS installation")


def stage(archive, cache):
    # Tauri can treat a partial cache containing makensis.exe as installed.
    # Publish only a fully checked directory on the same filesystem.
    scratch = (Path(__file__).resolve().parents[1] / "tmp").resolve(strict=True)
    destination = cache.resolve()
    if (
        destination.name != ".tauri"
        or not destination.is_relative_to(scratch)
        or destination.exists()
        or cache.is_symlink()
    ):
        raise ValueError("Expected a new NSIS cache under project scratch")
    with TemporaryDirectory(dir=scratch) as temp:
        prepared = Path(temp) / "verified"
        extract(archive, prepared)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() or destination.resolve() != destination:
            raise ValueError("NSIS destination changed")
        prepared.rename(destination)


if __name__ == "__main__":
    stage(Path(sys.argv[1]), Path(sys.argv[2]))
