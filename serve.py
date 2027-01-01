"""Serve the FluxTube build and proxy its API calls to a live TypeType instance.

The browser only ever talks to this server, so the page is same-origin and the upstream
instance never sees a cross-origin request.
"""

import http.client
import http.server
import mimetypes
import os
import socketserver
import sys
import urllib.parse

ROOT = os.path.realpath(
    os.environ.get("FLUXTUBE_DIST") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
)
# The TypeType web address that answers searches and streams. Point it at your own to stop using theirs.
API = urllib.parse.urlsplit(os.environ.get("FLUXTUBE_API") or "https://watch.typetype.video")
# The build's own version, which the instance behind the API cannot know.
LOCAL_VERSION = {"/api/version", "/api/version/web"}
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("text/javascript", ".js")
PROXY_PREFIXES = ("/api/", "/proxy/", "/streams/", "/live/", "/sabr")
HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def send_response(self, code, message=None):
        self._status = code
        super().send_response(code, message)

    def log_message(self, fmt, *args):
        # Media traffic is thousands of lines; log it only when it goes wrong.
        noisy = "/segment/" in self.path or self.path.startswith(("/proxy", "/api/proxy"))
        status = getattr(self, "_status", 0)
        if noisy and status < 400:
            return
        sys.stderr.write("%s %s %s\n" % (self.command, status, self.path[:160]))
        sys.stderr.flush()

    def do_GET(self):
        self.route("GET")

    def do_HEAD(self):
        self.route("HEAD")

    def do_POST(self):
        self.route("POST")

    def do_PUT(self):
        self.route("PUT")

    def do_PATCH(self):
        self.route("PATCH")

    def do_DELETE(self):
        self.route("DELETE")

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def cors_headers(self):
        # The build can be framed from another page, where its origin is opaque.
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,HEAD,POST,PUT,PATCH,DELETE,OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers",
            self.headers.get("Access-Control-Request-Headers")
            or "Authorization,Content-Type,Accept,Range,X-Requested-With",
        )
        self.send_header("Access-Control-Expose-Headers", "Content-Length,Content-Range,Accept-Ranges")
        self.send_header("Access-Control-Max-Age", "600")

    def route(self, method):
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if path in LOCAL_VERSION:
            self.static(method, "/version-web.json")
        elif self.path.startswith(PROXY_PREFIXES):
            self.proxy(method)
        elif method in ("GET", "HEAD"):
            self.static(method, path)
        else:
            self.empty(405)

    def empty(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()
        # Whatever body came with the request was not read.
        self.close_connection = True

    def static(self, method, path):
        target = os.path.realpath(os.path.join(ROOT, path.lstrip("/"))) if "\0" not in path else ""
        if not target.startswith(ROOT + os.sep) or not os.path.isfile(target):
            # A missing built file is an error; any other path is a page of the app.
            if path.startswith(("/assets/", "/xmas/")):
                self.empty(404)
                return
            target = os.path.join(ROOT, "index.html")
        kind = mimetypes.guess_type(target)[0] or "application/octet-stream"
        if kind.startswith("text/"):
            kind += "; charset=utf-8"
        # Names under /assets/ carry a hash of their content; everything else can change with an update.
        cache = "public, max-age=31536000, immutable" if path.startswith("/assets/") else "no-cache"
        gzipped = os.path.isfile(target + ".gz")
        accepts = "gzip" in self.headers.get("Accept-Encoding", "")
        source = target + ".gz" if gzipped and accepts else target
        with open(source, "rb") as handle:
            stat = os.fstat(handle.fileno())
            size = stat.st_size
            etag = '"%x-%x"' % (stat.st_mtime_ns, size)
            if self.headers.get("If-None-Match") == etag:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", cache)
            self.send_header("ETag", etag)
            self.send_header("Access-Control-Allow-Origin", "*")
            if gzipped:
                self.send_header("Vary", "Accept-Encoding")
            if source != target:
                self.send_header("Content-Encoding", "gzip")
            self.end_headers()
            if method == "GET":
                while chunk := handle.read(1 << 16):
                    self.wfile.write(chunk)

    def proxy(self, method):
        parsed = urllib.parse.urlsplit(self.path)
        target = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        headers = {}
        for key, value in self.headers.items():
            lower = key.lower()
            if lower in HOP_BY_HOP or lower in {"host", "origin", "referer", "accept-encoding"}:
                continue
            headers[key] = value
        headers["Host"] = API.netloc
        headers["Accept-Encoding"] = "identity"

        body = None
        length = self.headers.get("Content-Length")
        if length:
            body = self.rfile.read(int(length))

        secure = API.scheme == "https"
        conn = (http.client.HTTPSConnection if secure else http.client.HTTPConnection)(API.netloc, timeout=300)
        try:
            conn.request(method, target, body=body, headers=headers)
            upstream = conn.getresponse()
        except OSError:
            self.send_response(502)
            self.send_header("Content-Length", "0")
            self.end_headers()
            conn.close()
            return

        self.send_response(upstream.status, upstream.reason)
        self.cors_headers()
        content_length = None
        for key, value in upstream.getheaders():
            lower = key.lower()
            if lower in HOP_BY_HOP or lower.startswith("access-control-"):
                continue
            if lower == "content-length":
                content_length = value
                continue
            self.send_header(key, value)
        if content_length is not None:
            self.send_header("Content-Length", content_length)
        else:
            self.send_header("Connection", "close")
        self.end_headers()

        if method != "HEAD":
            try:
                while chunk := upstream.read(1 << 16):
                    self.wfile.write(chunk)
            except OSError:
                pass
        conn.close()
        if content_length is None:
            self.close_connection = True


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request, client_address):
        # Players drop connections mid-segment all the time; that is not a fault.
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "12000"))
    with Server(("0.0.0.0", port), Handler) as server:
        server.serve_forever()
