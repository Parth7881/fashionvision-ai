"""Project-local SignTool from a reviewed Microsoft SDK NuGet archive."""

import hashlib
import shutil
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

VERSION = "10.0.26100.9457"
PACKAGE = "4c2e0d85f3490e7f7c065c35b4c47fe913b1bc9627e9711ae349b2cdc7edc791"
PREFIX = "bin/10.0.26100.0/x64/"
FILES = {
    "signtool.exe",
    "signtool.exe.manifest",
    "wintrust.dll",
    "wintrust.dll.ini",
    "appxpackaging.dll",
    "appxsip.dll",
    "mssign32.dll",
    "msisip.dll",
    "opcservices.dll",
    "Microsoft.Windows.Build.Appx.AppxPackaging.dll.manifest",
    "Microsoft.Windows.Build.Appx.AppxSip.dll.manifest",
    "Microsoft.Windows.Build.Appx.OpcServices.dll.manifest",
    "Microsoft.Windows.Build.Signing.mssign32.dll.manifest",
    "Microsoft.Windows.Build.Signing.wintrust.dll.manifest",
}


@contextmanager
def workspace(parent):
    """Allow a short Windows handle-release delay after SignTool exits."""
    scratch = TemporaryDirectory(dir=parent)
    try:
        yield scratch.name
    finally:
        for attempt in range(6):
            try:
                scratch.cleanup()
                break
            except OSError as error:
                # Some Python/Windows combinations wrap a file sharing error in
                # NotADirectoryError during temporary-directory cleanup.
                if (
                    getattr(error, "winerror", None) not in (5, 32, 33, 267)
                    or attempt == 5
                ):
                    raise
                time.sleep(0.2 * 2**attempt)


def prepare(archive, target):
    # Read only the reviewed tools. Do not load a binary out of an arbitrary PATH.
    with archive.open("rb") as source:
        sha = hashlib.sha256()
        for part in iter(lambda: source.read(1048576), b""):
            sha.update(part)
        if sha.hexdigest() != PACKAGE:
            raise ValueError("Unexpected Windows SDK package")
        target.mkdir(exist_ok=False)
        with ZipFile(source) as sdk:
            for name in sorted(FILES):
                with sdk.open(PREFIX + name) as src, (target / name).open("xb") as dst:
                    shutil.copyfileobj(src, dst)
    return target / "signtool.exe"


if __name__ == "__main__":
    print(prepare(Path(sys.argv[1]), Path(sys.argv[2])))
