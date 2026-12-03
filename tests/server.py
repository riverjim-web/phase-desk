"""Tiny local server: serves the page and the test harness, and accepts raw float32 uploads from the browser."""
import http.server
import os
import sys
import threading

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(os.path.dirname(ROOT), "index.html")
OUT = os.path.join(ROOT, "out")


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", ctype="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            with open(PAGE, "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        name = os.path.basename(path)
        if path.startswith("/fonts/") and name.endswith(".woff2"):
            fam = name.split("-latin-")[0]
            fp = os.path.join(ROOT, "fonts", "node_modules", "@fontsource", fam, "files", name)
            if os.path.isfile(fp):
                with open(fp, "rb") as f:
                    return self._send(200, f.read(), "font/woff2")
        full = os.path.join(ROOT, name)
        if name.endswith(".js") and os.path.isfile(full):
            with open(full, "rb") as f:
                return self._send(200, f.read(), "text/javascript; charset=utf-8")
        self._send(404, b"not found")

    def do_POST(self):
        if not self.path.startswith("/put/"):
            return self._send(404, b"no")
        name = os.path.basename(self.path[5:])
        n = int(self.headers.get("Content-Length", "0"))
        data = self.rfile.read(n)
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(data)
        self._send(200, b"ok")


_srv = {}


def serve(port=8765):
    if port in _srv:
        return _srv[port]
    os.makedirs(OUT, exist_ok=True)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    _srv[port] = srv
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


if __name__ == "__main__":
    s = serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
    print("serving", flush=True)
    threading.Event().wait()
