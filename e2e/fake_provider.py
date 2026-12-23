"""Stands in for SMS Country: records each send, replies with its success format."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MESSAGES = []


class Handler(BaseHTTPRequestHandler):
    def _reply(self, body: str):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        MESSAGES.append(json.loads(raw))
        self._reply(f"OK:{len(MESSAGES)}")

    def do_GET(self):
        self._reply(json.dumps(MESSAGES))


ThreadingHTTPServer(("0.0.0.0", 9500), Handler).serve_forever()
