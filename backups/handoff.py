"""Ship a reviewed main revision and changed, encrypted project conversations only."""

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path("PROJECT_MEMORY/private")
KEY = PRIVATE / "backup-796/RECOVERY-KEY.txt"
REPO = "Parth7881/fashionvision-ai"
URL = "https://github.com/" + REPO + ".git"
GPG = r"C:\Program Files\Git\usr\bin\gpg.exe"
BASE = "035813a97d24991a417d5a943d54fa342242d914"
CHAT = re.compile(r"chat-[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\.txt")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(*argv, data=b""):
    return subprocess.run(
        argv,
        cwd=ROOT,
        input=data,
        capture_output=True,
        check=True,
        timeout=180,
    ).stdout


def git(*args):
    return run("git", *args).decode().strip()


def api(route):
    return json.loads(run("gh", "api", "--hostname", "github.com", route))


def check_owner(repo, user):
    require(
        repo["id"] == 1520232814
        and repo["full_name"] == REPO
        and repo["visibility"] == "private"
        and repo["private"] is True
        and repo["owner"]["id"] == user["id"]
        and user["login"] == "Parth7881"
        and repo["permissions"]["push"]
        and not repo["archived"]
        and repo["default_branch"] == "main",
        "Private repository or account mismatch",
    )


def remote():
    check_owner(api("repos/" + REPO), api("user"))
    return api("repos/" + REPO + "/commits/main")["sha"]


def safe_paths(paths):
    for p in paths:
        parts = p.lower().split("/")
        require(
            not set(parts).intersection(
                {"private", ".remember", "tmp", ".github", ".git"}
            )
            and not any(part.startswith(".env") for part in parts)
            and not p.lower().endswith(
                (
                    ".pem",
                    ".key",
                    ".pfx",
                    ".jks",
                    ".p12",
                    ".keystore",
                    ".bundle",
                    ".gpg",
                    ".jsonl",
                    ".sqlite",
                    ".db",
                )
            )
            and not CHAT.fullmatch(parts[-1]),
            "Review required for restricted path",
        )


def preflight(rev, previous):
    require(
        re.fullmatch("[0-9a-f]{40}", rev)
        and git("rev-parse", "HEAD") == rev
        and git("symbolic-ref", "HEAD") == "refs/heads/main",
        "Expected reviewed main HEAD",
    )
    require(
        git("remote", "get-url", "--push", "--all", "origin") == URL
        and git("remote", "get-url", "--all", "origin") == URL,
        "Unexpected destination",
    )
    require(
        not git("status", "--porcelain"), "Finish reviewing local source changes first"
    )
    git("merge-base", "--is-ancestor", BASE, previous)
    git("merge-base", "--is-ancestor", previous, rev)
    for commit in git("rev-list", previous + ".." + rev).splitlines():
        require(
            len(git("rev-list", "--parents", "-1", commit).split()) == 2,
            "Review merges separately",
        )
        safe_paths(
            run(
                "git",
                "diff-tree",
                "--no-renames",
                "--name-only",
                "-r",
                "-z",
                commit + "^",
                commit,
            )
            .decode()
            .strip("\0")
            .split("\0")
        )


def sha(body):
    return hashlib.sha256(body).hexdigest()


def crypt(data, decrypt=False):
    options = (
        ["--decrypt"]
        if decrypt
        else ["--cipher-algo", "AES256", "--compress-algo", "none", "--symmetric"]
    )
    return run(
        GPG,
        "--homedir",
        (KEY.parent / "gnupg").as_posix(),
        "--no-options",
        "--batch",
        "--no-symkey-cache",
        "--pinentry-mode",
        "loopback",
        "--passphrase-file",
        KEY.as_posix(),
        "--output",
        "-",
        *options,
        data=data,
    )


def confirm(cipher, name, body):
    with zipfile.ZipFile(io.BytesIO(crypt(cipher, True))) as z:
        require(
            z.namelist() == [name] and z.read(name) == body,
            "History read-back mismatch",
        )


def encrypted(name, body):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, body)
    result = crypt(buf.getvalue())
    confirm(result, name, body)
    return result


def histories():
    require(
        KEY.is_file()
        and not KEY.is_symlink()
        and KEY.stat().st_size >= 64
        and not (ROOT / PRIVATE).is_symlink()
        and KEY.resolve() == ROOT / KEY,
        "Check local key location",
    )
    records = []
    for path in sorted(PRIVATE.glob("chat-*.txt")):
        require(
            CHAT.fullmatch(path.name)
            and path.resolve() == ROOT / path
            and path.is_file(),
            "Unexpected chat file",
        )
        data = path.read_bytes()
        require(
            data.startswith(b"\xef\xbb\xbfFashion Vision AI  |  Private conversation"),
            "Bad export header",
        )
        records.append((path.name, data))
    require(records, "No project export")
    return records


def verify_asset(meta, blob):
    require(
        meta["state"] == "uploaded"
        and meta["size"] == len(blob)
        and meta.get("digest") == "sha256:" + sha(blob),
        "Remote ciphertext mismatch",
    )


def sync_chat(rev):
    records = histories()
    tag = "fv-history-" + datetime.now(timezone.utc).strftime("%Y-%m")  # noqa: UP017 - Python 3.10
    releases = json.loads(
        run(
            "gh",
            "api",
            "--hostname",
            "github.com",
            "--paginate",
            "--slurp",
            "repos/" + REPO + "/releases?per_page=100",
        )
    )
    current = [r for page in releases for r in page if r["tag_name"] == tag]
    if not current:
        run(
            "gh",
            "release",
            "create",
            tag,
            "-R",
            REPO,
            "--target",
            rev,
            "--prerelease",
            "--latest=false",
            "--title",
            "Encrypted project history " + tag[-7:],
            "--notes",
            "Changed conversations only. Each encrypted ZIP contains one complete text export. See BACKUP.md on main. Keep recovery keys offline.",
        )
    route = "repos/" + REPO + "/releases/tags/" + tag
    release = api(route)
    require(
        release["prerelease"] and not release["draft"] and release["tag_name"] == tag,
        "Wrong history release",
    )

    def assets():
        pages = json.loads(
            run(
                "gh",
                "api",
                "--hostname",
                "github.com",
                "--paginate",
                "--slurp",
                "repos/"
                + REPO
                + "/releases/"
                + str(release["id"])
                + "/assets?per_page=100",
            )
        )
        return {a["name"]: a for page in pages for a in page}

    existing = assets()
    for name, data in records:
        filename = "history-" + sha(name.encode())[:12] + "-" + sha(data) + ".zip.gpg"
        with tempfile.TemporaryDirectory(dir=PRIVATE) as temp:
            if filename not in existing:
                cipher = encrypted(name, data)
                path = Path(temp) / filename
                path.write_bytes(cipher)
                run("gh", "release", "upload", tag, "-R", REPO, str(path))
                existing = assets()
                verify_asset(existing[filename], cipher)
            received = run(
                "gh",
                "release",
                "download",
                tag,
                "-R",
                REPO,
                "--pattern",
                filename,
                "--output",
                "-",
            )
            verify_asset(existing[filename], received)
            confirm(received, name, data)
            print("Verified encrypted history", tag, filename)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviewed", required=True)
    args = parser.parse_args()
    os.chdir(ROOT)
    rev = args.reviewed
    previous = remote()
    preflight(rev, previous)
    if previous != rev:
        git(
            "-c",
            "credential.helper=",
            "-c",
            "credential.helper=!gh auth git-credential",
            "-c",
            "push.followTags=false",
            "push",
            "--no-follow-tags",
            "--recurse-submodules=no",
            "origin",
            rev + ":refs/heads/main",
        )
    require(remote() == rev, "GitHub head mismatch")
    print("Verified private main", rev, flush=True)
    sync_chat(rev)
    require(
        remote() == rev and git("rev-parse", "HEAD") == rev,
        "Revision moved during backup",
    )
    print("Handoff verified", rev)


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        print(
            "Backup incomplete",
            str(exc) if type(exc) is ValueError else "Check data",
            file=sys.stderr,
        )
        sys.exit(1)
    except subprocess.CalledProcessError as exc:
        print("Backup incomplete", exc.cmd[:2], exc.returncode, file=sys.stderr)
        sys.exit(1)
