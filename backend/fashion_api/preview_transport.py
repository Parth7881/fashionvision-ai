"""Explicit server-side FASHN transport. Never constructed by from_environment()."""

import json
import re
from threading import Lock
from time import monotonic

import httpx


class FashnTransport:
    """One server process, capped, no retries. Requires external spend authorization."""

    def __init__(self, token: str, *, max_submissions: int = 0, transport=None):
        if not token or type(max_submissions) is not int or max_submissions < 0:
            raise ValueError("Invalid transport settings")
        self._lock = Lock()
        self._remaining = max_submissions
        self._token = token
        self._transport = transport

    def __call__(self, method, path, body):
        if method == "POST" and path == "/v1/run":
            options = body["inputs"]
            if (
                body.get("model_name") != "tryon-v1.6"
                or options.get("num_samples") != 1
                or options.get("return_base64") is not True
                or any(
                    not options[k].startswith("data:image/png;base64,")
                    for k in ("model_image", "garment_image")
                )
            ):
                raise ValueError("Unsupported profile")
            with self._lock:
                if self._remaining <= 0:
                    raise ValueError("Preview quota exhausted")
                self._remaining -= 1
        elif (
            method != "GET"
            or body is not None
            or not re.fullmatch(r"/v1/status/[A-Za-z0-9_-]{1,128}", path)
        ):
            raise ValueError("Unsupported preview request")
        started = monotonic()
        try:
            with (
                httpx.Client(
                    transport=self._transport,
                    timeout=4,
                    follow_redirects=False,
                    trust_env=False,
                ) as client,
                client.stream(
                    method,
                    "https://api.fashn.ai" + path,
                    json=body,
                    headers={
                        "Authorization": "Bearer " + self._token,
                        "Accept-Encoding": "identity",
                    },
                ) as response,
            ):
                if (
                    response.status_code != 200
                    or response.headers.get("content-type", "")
                    .split(";")[0]
                    .strip()
                    .lower()
                    != "application/json"
                    or response.headers.get("content-encoding", "identity")
                    != "identity"
                ):
                    raise ValueError("Unexpected provider response")
                buf = bytearray()
                for chunk in response.iter_bytes(chunk_size=65536):
                    if len(buf) + len(chunk) > 6_100_000 or monotonic() - started > 7:
                        raise ValueError("Provider response exceeded bounds")
                    buf.extend(chunk)
                value = json.loads(buf)
                if not isinstance(value, dict):
                    raise TypeError("Invalid response")
                return value
        except (httpx.HTTPError, RecursionError):
            raise OSError("Provider unavailable") from None
