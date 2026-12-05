"""Serve one static MAP-04 build over authenticated HTTPS on a private IPv4 address."""
import argparse
import base64
import hashlib
import hmac
import ipaddress
import json
import mimetypes
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("build", type=Path)
parser.add_argument("identity", type=Path, help="private directory containing server certificate, key and password")
parser.add_argument("--address", required=True, type=ipaddress.IPv4Address)
parser.add_argument("--port", default=8443, type=int)
args = parser.parse_args()
if not any(args.address in ipaddress.ip_network(net) for net in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")):
    parser.error("Select a private LAN interface address.")
root = args.build.resolve()
worker = (root / "worker.js").read_bytes()
inventory = json.loads(worker.split(b";self.MAP_VERSION=", 1)[0].removeprefix(b"self.MAP_ASSETS="))
assets = {"/worker.js": worker}
for name, expected in inventory:
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Invalid asset path")
    data = path.read_bytes()
    if base64.b64encode(hashlib.sha256(data).digest()).decode() != expected:
        raise ValueError(f"Invalid asset: {name}")
    assets["/" + name] = data
password = (args.identity / "password.txt").read_text().strip()
if len(password) < 20:
    raise ValueError("Use the generated private trial password.")
authorization = b"Basic " + base64.b64encode(("map04:" + password).encode())


class Viewer(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def respond(self, send_body):
        supplied = self.headers.get("Authorization", "").encode()
        route = unquote(urlsplit(self.path).path)
        name = "/index.html" if route == "/" else route
        if not hmac.compare_digest(supplied, authorization):
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="MAP-04 private trial"')
            data, mime = b"Sign in to open phone maps.", "text/plain"
        elif name not in assets:
            self.send_response(404)
            data, mime = b"File unavailable.", "text/plain"
        else:
            self.send_response(200)
            data = assets[name]
            mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if send_body:
            self.wfile.write(data)

    def do_GET(self):
        self.respond(True)

    def do_HEAD(self):
        self.respond(False)


tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.minimum_version = ssl.TLSVersion.TLSv1_2
tls.load_cert_chain(args.identity / "server.pem", args.identity / "server.key")
with ThreadingHTTPServer((str(args.address), args.port), Viewer) as server:
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    print(f"Serving {len(assets)} verified viewer files on https://{args.address}:{args.port}/", flush=True)
    server.serve_forever()
