"""Serve this public design sample to a second phone on the same local network."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import socket, AF_INET, SOCK_DGRAM
from urllib.parse import urlsplit
import webbrowser

root = Path(__file__).resolve().parent
allowed = {'/', '/index.html', '/style.css', '/editorial.css', '/catalog.js', '/app.js'}
allowed.update('/assets/' + path.name for path in (root / 'assets').iterdir()
               if path.is_file() and path.suffix.lower() in {'.webp', '.mp4', '.js'})

class Preview(SimpleHTTPRequestHandler):
    def send_head(self):
        if urlsplit(self.path).path not in allowed:
            self.send_error(404)
            return None
        return super().send_head()
    def log_message(self, fmt, *args):
        pass

if __name__ == '__main__':
    with socket(AF_INET, SOCK_DGRAM) as sock:
        try:
            # UDP route lookup only; no data is sent.
            sock.connect(('192.0.2.1', 9))
            host = sock.getsockname()[0]
        except OSError:
            host = '127.0.0.1'
    with ThreadingHTTPServer((host, 0), partial(Preview, directory=str(root))) as server:
        url = 'http://' + host + ':' + str(server.server_port) + '/'
        print('Fashion Vision design preview:', url, flush=True)
        print('Use the same Wi-Fi on both devices. Close this window to end sharing.', flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

