"""The web server. Standard library only.

Settings, all environment variables:
  APP_ENV      name shown on the page, "local" by default
  APP_VERSION  version shown on the page
  DATA_DIR     folder with the CSV files
  PORT         8000 by default
"""

import os
import signal
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .page import render, servers_csv
from .report import DATA_DIR, DataError, load_report

STATIC = Path(__file__).parent / "static"
ASSETS = {
    "/static/style.css": ("style.css", "text/css; charset=utf-8"),
    "/static/chart.js": ("chart.js", "text/javascript; charset=utf-8"),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "server-report"
    sys_version = ""

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/healthz":  # the process is alive
            return self.reply(200, "ok\n")
        if path in ASSETS:
            name, kind = ASSETS[path]
            return self.reply(200, (STATIC / name).read_text(encoding="utf-8"), kind)
        if path not in ("/", "/readyz", "/servers.csv"):
            return self.reply(404, "Not found\n")

        try:
            report = load_report(os.environ.get("DATA_DIR", DATA_DIR))
        except DataError as e:
            self.log_error("%s", e)
            return self.reply(503, "The report data is not available.\n")

        if path == "/readyz":  # the report can really be served
            return self.reply(200, "ready\n")
        if path == "/servers.csv":
            return self.reply(
                200,
                servers_csv(report),
                "text/csv; charset=utf-8",
                {"Content-Disposition": f'attachment; filename="servers-{report.as_of}.csv"'},
            )
        page = render(
            report,
            os.environ.get("APP_ENV", "local"),
            os.environ.get("APP_VERSION", "development"),
        )
        return self.reply(200, page, "text/html; charset=utf-8")

    do_HEAD = do_GET

    def reply(self, status, body, kind="text/plain; charset=utf-8", extra=None):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src data:; base-uri 'none'; frame-ancestors 'none'",
        )
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def log_request(self, code="-", size="-"):
        if self.path not in ("/healthz", "/readyz"):
            super().log_request(code, size)


class Server(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer looks up the machine's name in DNS here, which can hang the start.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def main():
    server = Server(("", int(os.environ.get("PORT", "8000"))), Handler)
    # Kubernetes stops a pod with SIGTERM. shutdown() has to run in another thread.
    signal.signal(
        signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start()
    )
    print(f"listening on port {server.server_port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
