"""Stands in for SMS Country and Slack: records each send, replies as they would."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MESSAGES = []
SLACK_MESSAGES = []


class Handler(BaseHTTPRequestHandler):
    def _reply(self, body: str, content_type="text/plain"):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/chat.postMessage":
            return self._post_to_slack(json.loads(raw))
        MESSAGES.append(json.loads(raw))
        self._reply(f"OK:{len(MESSAGES)}")

    def _post_to_slack(self, message: dict):
        # Like Slack, which answers 200 to a refused message too.
        if self.headers.get("Authorization") != "Bearer xoxb-test":
            reply = {"ok": False, "error": "invalid_auth"}
        elif message.get("channel") == "#missing":
            reply = {"ok": False, "error": "channel_not_found"}
        else:
            SLACK_MESSAGES.append(message)
            reply = {"ok": True, "ts": f"1700000000.{len(SLACK_MESSAGES):06}"}
        self._reply(json.dumps(reply), "application/json")

    def do_GET(self):
        self._reply(json.dumps(SLACK_MESSAGES if self.path == "/slack" else MESSAGES))


ThreadingHTTPServer(("0.0.0.0", 9500), Handler).serve_forever()
