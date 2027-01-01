"""Trusted station process only. No HTTP producer, filesystem queue or customer identity."""

import socket
import threading
import time
from contextlib import contextmanager

from .station import Report, Visit, private_path


def _key(visit):
    return visit.store, visit.device, visit.profile, visit.fitting, visit.revision


class Feed:
    """One completed, synchronized acquisition per visit. Dispose after 5 seconds."""

    def __init__(self):
        # Instrument finalization and cancellation also use the feed lock so
        # ownership changes and packet publication are a single transition.
        self._lock = threading.RLock()
        self._items = {}
        self._closed = False

    def publish(self, packet: bytes):
        if not isinstance(packet, bytes) or len(packet) > 4096:
            raise ValueError("Invalid instrument packet")
        report = Report.model_validate_json(packet, strict=True)
        self._store(report.visit, report.side[-1].at_ms, packet)

    def _store(self, visit, at_ms, packet):
        key = _key(visit)
        remaining = (at_ms + 5000 - time.time_ns() // 1000000) / 1000
        if not 0 < remaining <= 5:
            raise ValueError("Outside capture window")
        deadline = time.monotonic() + remaining
        timer = threading.Timer(remaining, self._expire, args=(key, deadline))
        timer.daemon = True
        with self._lock:
            if self._closed or key in self._items or len(self._items) >= 32:
                raise ValueError("Feed unavailable")
            self._items[key] = (deadline, packet, timer)
            try:
                timer.start()
            except RuntimeError:
                self._items.pop(key)
                raise

    def _expire(self, key, deadline):
        with self._lock:
            item = self._items.get(key)
            if item and item[0] == deadline:
                self._items.pop(key)

    def cancel(self, visit):
        with self._lock:
            item = self._items.pop(_key(visit), None)
            if item:
                item[2].cancel()

    def close(self):
        with self._lock:
            self._closed = True
            for _, _, timer in self._items.values():
                timer.cancel()
            self._items.clear()

    def read(self, visit):
        with self._lock:
            item = self._items.get(_key(visit))
            if not item or time.monotonic() >= item[0]:
                raise TimeoutError
            return item[1]

    def respond(self, connection):
        # One bounded request, terminated by a newline. The caller closes the socket.
        data = bytearray()
        deadline = time.monotonic() + 0.5
        try:
            while len(data) < 512:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                connection.settimeout(remaining)
                chunk = connection.recv(512 - len(data))
                if not chunk:
                    return
                data.extend(chunk)
                if b"\n" in data:
                    if not data.endswith(b"\n") or data.count(b"\n") != 1:
                        return
                    visit = Visit.model_validate_json(bytes(data), strict=True)
                    connection.sendall(self.read(visit))
                    return
        except (ValueError, OSError):
            return


@contextmanager
def instrument_socket(path):
    """OS-protected Unix socket shared only with the backend running as this user."""
    name = private_path(path)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(name))
        created = name.lstat()
        try:
            listener.listen(8)
            yield listener
        finally:
            if name.exists() and name.lstat().st_ino == created.st_ino:
                name.unlink(missing_ok=True)
