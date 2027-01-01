"""Refresh a text-only archive for this project's Codex conversation.

Reads the current project thread and already archived threads on this machine.
No network, background job, raw log copy or third-party dependencies.
"""
import argparse
import json
import os
import re
import tempfile
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
PRIVATE = HERE / "private"
IST = timezone(timedelta(hours=5, minutes=30))
SESSION_ROOT = Path.home() / ".codex" / "sessions"
ORIGINAL = "01a25fbb-7c09-7471-b485-ed030a76c721"


def clean(text):
    # Best-effort masking. The local text file is still private.
    for pattern in (
        r"(?i)https?\\?://(?:platform\.claude\.com|console\.anthropic\.com|claude\.ai)/oauth/authorize[^\s)>]*",
        r"(?i)https?://(?:platform\.claude\.com/offers|console\.anthropic\.com/offer)[^\s)>]*",
        r"(?i)\b(?:sk-(?:ant-|proj-)?|gh[pousr]_|github_pat_|hf_|sb_secret_)[A-Za-z0-9_.-]{16,}",
        r"(?i)\bBearer\s+[\w.=-]{10,}",
        r"(?i)\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        r"(?i)\b(?:access_token|password|api_key|client_secret)\s*[:=]\s*[^\s,]{8,}",
        r"(?i)data:(?:image|audio|video)/[^;]+;base64,[A-Za-z0-9+/=]+",
    ):
        text = re.sub(pattern, "[private value omitted]", text)
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def visible(message):
    if message.get("type") != "message":
        return None
    role = message.get("role")
    if role == "user":
        label, part = "User", "input_text"
    elif role == "assistant" and message.get("phase") in ("commentary", "final_answer"):
        label = "Codex reply" if message["phase"] == "final_answer" else "Codex update"
        part = "output_text"
    else:
        return None
    pieces = [p.get("text", "") for p in message.get("content", []) if p.get("type") == part]
    text = "\n".join(p for p in pieces if not p.strip().startswith(("<image name=", "</image>"))).strip()
    if not text or text.startswith(("<environment_context>", "<turn_aborted>", "<heartbeat>",
                                    "<subagent_notification>", "<collaboration_mode>",
                                    "<permissions instructions>", "<system-reminder>")):
        return None
    if text.startswith("<send_user_message_question_reply>"):
        try:
            answers = json.loads(text.split(">", 1)[1].rsplit("<", 1)[0])
            text = "\n".join(f"Question — {a['question']}\nAnswer — {a['answer']}" for a in answers)
        except (ValueError, KeyError, TypeError):
            pass
    return label, clean(text)


def export(thread_id):
    uid = str(uuid.UUID(thread_id))
    matches = list(SESSION_ROOT.glob("*/*/*/rollout-*-" + uid + ".jsonl"))
    if len(matches) != 1:
        raise ValueError("No unique local session. Keep the saved transcript and use the project log.")
    path = matches[0]
    if path.is_symlink() or SESSION_ROOT.resolve() not in path.resolve().parents:
        raise ValueError("Unexpected session location.")
    counts = Counter()
    lines = ["Fashion Vision AI  |  Private conversation  |  IST",
             "Project history only. Use the current decision log for active requirements.",
             "Text only. Attachments, tool records and automated events are excluded.",
             "Some private values are masked. Review before sharing.", ""]
    with path.open("rb") as stream:
        meta = json.loads(stream.readline())
        data = meta.get("payload", {})
        if (meta.get("type") != "session_meta" or data.get("id") != uid
                or Path(data.get("cwd", "")).resolve() != PROJECT or data.get("forked_from_id")
                or "subagent" in str(data.get("source", "")).lower()):
            raise ValueError("This is not a standalone chat for this workspace.")
        for raw in stream:
            if b'"response_item"' not in raw or b'"message"' not in raw:
                continue
            try:
                record = json.loads(raw)
            except ValueError:
                if not raw.endswith(b"\n"):
                    break
                raise
            if record.get("type") != "response_item":
                continue
            item = visible(record.get("payload", {}))
            if not item:
                continue
            label, text = item
            stamp = datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00")).astimezone(IST)
            counts[label] += 1
            lines.extend([f"===== {sum(counts.values()):04d}   {stamp:%Y-%m-%d %H:%M:%S} IST   {label} =====",
                          "", text, ""])
    if not counts["User"]:
        raise ValueError("No visible user requests found. Prior archive preserved.")
    if PRIVATE.is_symlink() or PRIVATE.resolve().parent != HERE:
        raise ValueError("Unexpected archive location.")
    PRIVATE.mkdir(exist_ok=True)
    dest = PRIVATE / ("chat-" + uid + ".txt")
    if dest.is_symlink():
        raise ValueError("Refusing a linked archive.")
    new = ("\n".join(lines) + "\n").encode("utf-8-sig")
    old = dest.read_bytes() if dest.exists() else b""
    if old != new:
        if not new.startswith(old):
            raise ValueError("Transcript diverged. Original preserved. Review the source first.")
        with tempfile.NamedTemporaryFile(dir=PRIVATE, delete=False) as f:
            temp = Path(f.name)
            f.write(new)
        try:
            if (dest.read_bytes() if dest.exists() else b"") != old:
                raise ValueError("Concurrent update. Retry the refresh.")
            os.replace(temp, dest)
        finally:
            temp.unlink(missing_ok=True)
    print(dest.name, dict(counts), "unchanged" if old == new else "saved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-previous", action="store_true",
                        help="Refresh previous, explicitly recorded chats in this project too.")
    args = parser.parse_args()
    ids = [os.environ.get("CODEX_THREAD_ID") or ORIGINAL]
    if args.include_previous:
        ids.extend(p.stem[5:] for p in PRIVATE.glob("chat-*.txt"))
    failed = False
    for key in dict.fromkeys(ids):
        try:
            export(key)
        except (ValueError, KeyError, OSError) as error:
            failed = True
            print("Skipped", key, str(error))
    raise SystemExit(int(failed))
