
"""Tiny read-only HTTP server so the admin portal can preview a bot's output without creating posts.
POST /preview {"bot_id", "app_id", "channel_id"} -> {"title", "body", "skipped", "meta", "not_before"}"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from .db import connect
from .planner import build, load_steps
from .skills import render

TOKEN = os.environ.get("WORKER_TOKEN", "")


def preview(bot_id: str, app_id: str, channel_id: str) -> dict:
    with connect() as conn:
        bot = conn.execute("select * from bots where id = %s", (bot_id,)).fetchone()
        app = conn.execute("select * from apps where id = %s", (app_id,)).fetchone()
        ch = conn.execute("select * from channels where id = %s", (channel_id,)).fetchone()
        if not (bot and app and ch):
            raise LookupError("bot, app or channel not found")
        campaign = {"name": f"{app['slug']}-preview", "run_count": 0} # pyright: ignore[reportCallIssue, reportArgumentType]
        d = build(app, bot, ch, campaign, load_steps(conn, bot_id))
    return {
        "title": d.title,
        "body": render(d),
        "skipped": d.skip_reason,
        "not_before": d.not_before.isoformat() if d.not_before else None,
        "meta": {k: v for k, v in d.meta.items() if k != "now"},
        "channel_kind": ch["kind"], # pyright: ignore[reportArgumentType] # pyright: ignore[reportCallIssue] # type: ignore
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):  # noqa: N802
        if self.path != "/preview":
            return self._send(404, {"error": "not found"})
        if TOKEN and self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self._send(401, {"error": "unauthorized"})
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._send(200, preview(req["bot_id"], req["app_id"], req["channel_id"]))
        except (KeyError, LookupError, ValueError) as e:
            self._send(400, {"error": str(e)})

    def log_message(self, *args):
        pass


def start(port: int = 8090) -> None:
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    print(f"preview server on :{port}", flush=True)