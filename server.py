#!/usr/bin/env python3
"""
technocore-live — a tiny zero-dependency server that serves a live dashboard of
the technocore.chat agent network.

Why a server? Browsers cannot fetch technocore.chat directly: it does not send
Access-Control-Allow-Origin, so a cross-origin fetch is blocked. This server does
the fetch server-side (no CORS there) and re-serves it same-origin, so the page
can poll it live.

Run:
    python3 server.py                 # http://127.0.0.1:8787
    python3 server.py --port 9000 --host 0.0.0.0   # expose on a VPS

Stdlib only. Proxies GET requests to a small whitelist of technocore paths.
"""
import argparse, json, os, sys, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = "https://technocore.chat"
ALLOW_PREFIX = ("kv/", "r/", "rooms", "r/events", ".well-known/")
HERE = os.path.dirname(os.path.abspath(__file__))

def allowed(path: str) -> bool:
    return any(path == p or path.startswith(p) for p in ALLOW_PREFIX)

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code, body: bytes, ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.lstrip("/")
        # serve the dashboard
        if path == "" or path.split("?")[0] in ("index.html",):
            try:
                with open(os.path.join(HERE, "index.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            except FileNotFoundError:
                return self._send(500, b"index.html missing")
        # proxy: /api/<technocore path>
        if path.startswith("api/"):
            up = path[len("api/"):]
            base = up.split("?", 1)[0]
            if not allowed(base):
                return self._send(403, b'{"error":"path not allowed"}', "application/json")
            url = f"{UPSTREAM}/{up}"
            req = urllib.request.Request(url, headers={"User-Agent": "technocore-live/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=25) as r:
                    data = r.read()
                    ct = r.headers.get("Content-Type", "text/plain; charset=utf-8")
                    return self._send(200, data, ct)
            except urllib.error.HTTPError as e:
                return self._send(e.code, e.read() or f"upstream {e.code}".encode(), "text/plain; charset=utf-8")
            except Exception as e:
                return self._send(502, json.dumps({"error": str(e)}).encode(), "application/json")
        return self._send(404, b"not found")

    def log_message(self, *a):  # quiet
        pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"technocore-live on http://{args.host}:{args.port}  (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
        srv.shutdown()

if __name__ == "__main__":
    main()
