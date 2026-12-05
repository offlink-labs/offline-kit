"""Small synchronous client for the optional, local Bergamot JSON-lines sidecar."""
import atexit
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import threading


MAX_REQUEST_BYTES = 256_000
RESPONSE_TIMEOUT_SECONDS = 120
_client = None
_lock = threading.Lock()
SCRIPT_DIR = str(Path(__file__).resolve().parent)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)


class BergamotError(RuntimeError):
    pass


class Sidecar:
    def __init__(self, root, settings):
        self.root = Path(root).resolve()
        self.settings = settings
        node = self._path(settings.get("node"), "Node runtime")
        script = self._path(settings.get("sidecar"), "Bergamot sidecar")
        package = self._path(settings.get("package"), "Bergamot package")
        models = self._path(settings.get("models"), "Bergamot models")
        manifest = self._path(settings.get("manifest"), "Bergamot asset manifest")
        if not node.is_file() or not os.access(node, os.X_OK):
            raise BergamotError("Pinned Node runtime is missing or not executable")
        if not script.is_file() or not package.is_dir() or not models.is_dir():
            raise BergamotError("Bergamot sidecar, package, or model directory is missing")
        self.process = subprocess.Popen(
            [str(node), str(script), str(package), str(models), str(manifest)],
            cwd=str(self.root), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1,
        )
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)
        self.sequence = 0
        self.last_applied_terms = []

    def _path(self, value, label):
        if not isinstance(value, str) or not value:
            raise BergamotError(f"{label} path is not configured")
        candidate = (self.root / value).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise BergamotError(f"{label} path escapes the SSD root")
        return candidate

    def request(self, payload):
        if self.process.poll() is not None:
            raise BergamotError("Bergamot sidecar exited unexpectedly")
        self.sequence += 1
        request_id = str(self.sequence)
        payload = {**payload, "id": request_id}
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > MAX_REQUEST_BYTES:
            raise BergamotError("Translation request exceeds the configured size limit")
        try:
            self.process.stdin.write(encoded + "\n")
            self.process.stdin.flush()
            if not self.selector.select(RESPONSE_TIMEOUT_SECONDS):
                self.close()
                raise BergamotError("Bergamot translation timed out; sidecar was stopped")
            line = self.process.stdout.readline()
            if not line or len(line.encode("utf-8")) > MAX_REQUEST_BYTES:
                raise BergamotError("Bergamot sidecar returned an empty or oversized response")
            response = json.loads(line)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            self.close()
            raise BergamotError(f"Bergamot sidecar communication failed: {exc}") from exc
        if response.get("id") != request_id:
            self.close()
            raise BergamotError("Bergamot sidecar response ID did not match the request")
        if response.get("error"):
            raise BergamotError(str(response["error"]))
        if not isinstance(response.get("text"), str):
            raise BergamotError("Bergamot sidecar returned an invalid translation")
        self.last_applied_terms = response.get("applied_terms", [])
        if (not isinstance(self.last_applied_terms, list) or any(
                not isinstance(item, dict) or not isinstance(item.get("source"), str) or
                not isinstance(item.get("target"), str) or not isinstance(item.get("count"), int) or
                item["count"] < 1 for item in self.last_applied_terms)):
            raise BergamotError("Bergamot sidecar returned invalid glossary metadata")
        return response["text"]

    def close(self):
        if self.process.poll() is None:
            try:
                self.process.stdin.write('{"command":"close"}\n')
                self.process.stdin.flush()
                self.process.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
        self.selector.close()
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream and not stream.closed:
                stream.close()


def _close_client():
    global _client
    with _lock:
        if _client:
            _client.close()
            _client = None


atexit.register(_close_client)


def last_applied_terms():
    return list(_client.last_applied_terms) if _client else []


def translate(text, source, target, root, settings, terms=None):
    global _client
    pair = f"{source}-{target}"
    if pair not in settings.get("pairs", []):
        raise BergamotError(f"Bergamot pair {pair} is not provisioned")
    with _lock:
        if _client is None:
            _client = Sidecar(root, settings)
        try:
            return _client.request({"from": source, "to": target, "text": text, "terms": terms or []})
        except BergamotError:
            if _client.process.poll() is not None:
                _client.close()
                _client = None
            raise


def status(root, settings):
    root = Path(root).resolve()
    result = {"engine": "bergamot", "runtime_available": False, "package_available": False,
              "sidecar_available": False, "model_manifest_available": False, "pairs": []}
    try:
        for name, key in (("node", "runtime_available"), ("sidecar", "sidecar_available"),
                          ("package", "package_available"), ("manifest", "model_manifest_available")):
            value = settings.get(name)
            path = (root / value).resolve() if isinstance(value, str) else None
            if path is None or (path != root and root not in path.parents):
                continue
            result[key] = path.is_file() if key != "package_available" else path.is_dir()
    except OSError:
        pass
    model_root = (root / settings.get("models", "")).resolve()
    asset_manifest = (root / settings.get("manifest", "")).resolve()
    confined_model_root = model_root == root or root in model_root.parents
    confined_manifest = asset_manifest == root or root in asset_manifest.parents
    try:
        manifest = json.loads(asset_manifest.read_text(encoding="utf-8")) if confined_manifest else {"pairs": {}}
    except (OSError, json.JSONDecodeError):
        manifest = {"pairs": {}}
    for pair in settings.get("pairs", []):
        assets = manifest.get("pairs", {}).get(pair, {})
        verified = bool(assets) and confined_model_root and model_root.is_dir()
        for entry in assets.values():
            asset = (model_root / entry.get("file", "")).resolve()
            if asset != model_root.resolve() and model_root.resolve() not in asset.parents:
                verified = False
                break
            if not asset.is_file() or _sha256(asset) != entry.get("sha256"):
                verified = False
                break
        result["pairs"].append({"pair": pair, "asset_present": verified, "provisioned": verified})
    return result


def _sha256(path):
    import hashlib
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
