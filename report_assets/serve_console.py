import http.server
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(r"C:\pon\report_assets")
UPSTREAM = "http://localhost:8080"


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _proxy(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else None
        req = urllib.request.Request(UPSTREAM + self.path, data=body, method=self.command)
        for key in ("Authorization", "Content-Type", "Accept"):
            if key in self.headers:
                req.add_header(key, self.headers[key])
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                status = resp.status
                data = resp.read()
                ctype = resp.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as e:
            status = e.code
            data = e.read()
            ctype = e.headers.get("Content-Type", "application/json")
        except Exception as e:
            status = 503
            data = str(e).encode()
            ctype = "text/plain; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith(("/api/", "/actuator/")):
            return self._proxy()
        file = ROOT / ("api_console.html" if self.path in ("/", "/api_console.html") else self.path.lstrip("/"))
        if file.is_file():
            data = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)

    def do_POST(self):
        return self._proxy()


server = http.server.ThreadingHTTPServer(("127.0.0.1", 8090), Handler)
print("ready", flush=True)
server.serve_forever()
