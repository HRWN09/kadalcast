"""Static file server for field tests: gzip like GitHub Pages, plus a switch to simulate a 'lie-fi' link.

GET /__delay?ms=N   -> every later data.json response is held for N ms (0 to disable)
Usage: python field/serve.py <dir> <port> [host]
       host defaults to 127.0.0.1; use 0.0.0.0 to open the app from a phone on the same Wi-Fi
"""
import gzip
import http.server
import sys
import threading
import time
from functools import partial
from urllib.parse import parse_qs, urlparse

DELAY = {"ms": 0}
GZIP_TYPES = (".html", ".js", ".json", ".webmanifest", ".css", ".txt")


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/__delay":
            DELAY["ms"] = int(parse_qs(u.query).get("ms", ["0"])[0])
            self.send_response(204)
            self.end_headers()
            return
        if u.path.endswith("data.json") and DELAY["ms"]:
            time.sleep(DELAY["ms"] / 1000)
        path = self.translate_path(u.path)
        if path.endswith("/"):
            path += "index.html"
        if path.endswith(GZIP_TYPES) and "gzip" in self.headers.get("Accept-Encoding", ""):
            try:
                body = gzip.compress(open(path, "rb").read(), 6)
            except OSError:
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=600")  # GitHub Pages default
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()


if __name__ == "__main__":
    directory, port = sys.argv[1], int(sys.argv[2])
    host = sys.argv[3] if len(sys.argv) > 3 else "127.0.0.1"
    http.server.ThreadingHTTPServer.daemon_threads = True
    srv = http.server.ThreadingHTTPServer((host, port), partial(Handler, directory=directory))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"serving {directory} on http://{host}:{port}", flush=True)
    while True:
        time.sleep(3600)
