# =====================================================
# mock_webhook_server.py
# A tiny local "alert receiver" for testing webhooks (standard library only).
# Run it in its own terminal:  python anomaly/mock_webhook_server.py
# Every alert it receives is printed and saved to data/anomaly/received_alerts.jsonl
# Visit /fail to test retries: that address always answers with an error (HTTP 500).
# =====================================================

import json
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "data" / "anomaly" / "received_alerts.jsonl"
LOG.parent.mkdir(parents=True, exist_ok=True)
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8")
        if self.path.startswith("/fail"):                       # pretend the receiving service is down
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b'{"status": "error"}')
            print(f"[{datetime.now():%H:%M:%S}] POST {self.path} -> 500 (simulated failure)")
            return
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"status": "bad json"}')
            return
        with LOG.open("a") as file:
            file.write(json.dumps({"received_at": datetime.now().isoformat(timespec="seconds"), "payload": payload}) + "\n")
        print(f"\n[{datetime.now():%H:%M:%S}] ALERT RECEIVED on {self.path}")
        print(payload.get("text", "(no text)"))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status": "ok"}')

    def log_message(self, format, *args):                       # silence the default log lines
        pass


print(f"Mock webhook receiver listening on http://localhost:{PORT}/alert  (Ctrl + C to stop)")
HTTPServer(("127.0.0.1", PORT), Receiver).serve_forever()