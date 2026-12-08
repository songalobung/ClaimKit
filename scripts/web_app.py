"""Serve the ClaimKit workbench on the loopback interface."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from common import CaseError, MAX_JSON_BYTES, ROOT, parse_json, read_json, registry
from service import run_case

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
}
EXAMPLES = ("us-flight", "us-credit", "uk-return", "uk-defect", "ke-payment-complaint", "ke-subscription-follow-up")


class ClaimKitHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, format, *args):
        # HTTP requests can carry private case data. Keep the local service quiet.
        pass

    @property
    def authority(self):
        return f"127.0.0.1:{self.server.server_port}"

    def response(self, status, data, content_type, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def json_response(self, status, value):
        self.response(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        if self.headers.get("Host") != self.authority:
            self.json_response(403, {"error": "Open the app using its printed loopback address."})
            return
        if self.path in STATIC:
            filename, content_type = STATIC[self.path]
            self.response(200, (ROOT / "web" / filename).read_bytes(), content_type)
        elif self.path == "/api/catalog":
            self.json_response(200, {"registry": registry(), "examples": EXAMPLES})
        elif self.path.removeprefix("/api/examples/") in EXAMPLES and self.path.startswith("/api/examples/"):
            example = self.path.removeprefix("/api/examples/")
            self.json_response(200, read_json(ROOT / "examples" / f"{example}.json"))
        else:
            self.json_response(404, {"error": "Page not found."})

    def do_POST(self):
        if self.headers.get("Host") != self.authority or self.headers.get("Origin") != f"http://{self.authority}":
            self.json_response(403, {"error": "Send requests from the local ClaimKit page."})
            return
        if self.path not in {"/api/assessment", "/api/package"}:
            self.json_response(404, {"error": "Endpoint not found."})
            return
        if self.headers.get_content_type() != "application/json":
            self.json_response(415, {"error": "Send application/json."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_JSON_BYTES:
                raise CaseError("The request body must be between 1 byte and 256 KiB.")
            payload = parse_json(self.rfile.read(length))
            case, checks = read_request(payload)
            if self.path == "/api/package":
                content, assessment = run_case(case, *checks, package=True)
                self.response(200, content, "application/zip", f"{assessment['case_id']}.zip")
            else:
                self.json_response(200, run_case(case, *checks))
        except CaseError as exc:
            self.json_response(400, {"error": str(exc)})
        except (ValueError, TimeoutError):
            self.json_response(400, {"error": "The request body could not be read."})


def read_request(payload):
    switches = ("rule_source_checked", "route_source_checked")
    if not isinstance(payload, dict) or "case" not in payload or set(payload) - {"case", *switches}:
        raise CaseError("Expected a case object and optional source-check flags.")
    checks = tuple(payload.get(key, False) for key in switches)
    if not all(isinstance(check, bool) for check in checks):
        raise CaseError("Source-check flags must be true or false.")
    return payload["case"], checks


def local_server(port):
    return ThreadingHTTPServer(("127.0.0.1", port), ClaimKitHandler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with local_server(args.port) as server:
        print(f"ClaimKit is running on http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
