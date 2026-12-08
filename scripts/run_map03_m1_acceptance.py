#!/usr/bin/env python3
"""Run MAP-03 technical acceptance on the target 8 GB Apple M1.

This runner never changes network settings or ejects a volume. Use --phase run,
eject the SSD safely after the runner exits, reconnect it, then use --phase
resume with the report directory from the first phase.
"""
from __future__ import annotations

import argparse
import base64
import select
import hashlib
import json
import math
import os
from pathlib import Path
import plistlib
import re
import shutil
import socket
import statistics
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
SSD_MOUNT = Path("/Volumes/OFFLINE-KIT")
ORIGIN_HOST = "127.0.0.1"
PORT = int(os.environ.get("MAP03_TEST_PORT", "8768"))
CHROME_DEFAULT = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
WARM_RANGE_COUNT = 30
RANGE_BYTES = 16 * 1024
MAX_PACKAGE_BYTES = 100_000_000
MIN_HEADROOM_BYTES = 20 * 1024 * 1024
_login_password = None
LOOPBACK_HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class AcceptanceError(RuntimeError):
    pass


def command(args: list[str], timeout: int = 10) -> str:
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise AcceptanceError(
            f"Command failed ({result.returncode}): {' '.join(args)}: {result.stderr.strip()}"
        )
    return result.stdout.strip()


def optional_command(args: list[str], timeout: int = 5) -> str:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return result.stdout.strip() if result.returncode == 0 else "unavailable"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def hardware_record() -> dict:
    if sys.platform != "darwin":
        raise AcceptanceError("MAP-03 M1 acceptance requires macOS on the target device.")
    chip = optional_command(["sysctl", "-n", "machdep.cpu.brand_string"])
    memory = optional_command(["sysctl", "-n", "hw.memsize"])
    try:
        memory_bytes = int(memory)
    except ValueError:
        memory_bytes = 0
    model = optional_command(["sysctl", "-n", "hw.model"])
    if chip == "unavailable" or memory_bytes == 0:
        try:
            details = json.loads(command(["system_profiler", "SPHardwareDataType", "-json"], timeout=30))
            overview = details["SPHardwareDataType"][0]
            chip = overview.get("chip_type", chip)
            memory_text = overview.get("physical_memory", "0 GB").split()[0]
            memory_bytes = round(float(memory_text) * 1_000_000_000)
            model = overview.get("machine_model", model)
        except (AcceptanceError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise AcceptanceError(f"Could not read the target hardware details: {exc}") from exc
    if "Apple M1" not in chip or not 7_500_000_000 <= memory_bytes <= 8_700_000_000:
        raise AcceptanceError(
            f"This gate requires an 8 GB Apple M1; detected {chip}, {memory_bytes} bytes RAM."
        )
    return {"chip": chip, "memory_bytes": memory_bytes,
            "macos": command(["sw_vers", "-productVersion"]),
            "macos_build": command(["sw_vers", "-buildVersion"]), "machine_model": model}


def volume_identity(path: Path) -> dict:
    if not path.is_dir():
        raise AcceptanceError(f"SSD mount is missing: {path}")
    try:
        info = plistlib.loads(subprocess.check_output(
            ["diskutil", "info", "-plist", str(path)], stderr=subprocess.PIPE, timeout=10))
    except (OSError, subprocess.SubprocessError, plistlib.InvalidFileException) as exc:
        raise AcceptanceError(f"Could not identify the mounted SSD with diskutil: {exc}") from exc
    mount_point = Path(info.get("MountPoint", "/")).resolve()
    if mount_point != path.resolve():
        raise AcceptanceError(f"Expected {path} to be a volume mount point, found {mount_point}.")
    volume_uuid = info.get("VolumeUUID") or info.get("APFSVolumeUUID")
    if not volume_uuid:
        raise AcceptanceError("Mounted SSD did not expose a stable APFS/HFS volume UUID")
    return {"mount_point": str(mount_point),
            "volume_uuid": volume_uuid,
            "device_identifier": info.get("DeviceIdentifier"),
            "filesystem": info.get("FilesystemType"),
            "device_number": os.stat(path).st_dev}


def network_snapshot() -> dict:
    ports = optional_command(["networksetup", "-listallhardwareports"])
    hardware = []
    current = None
    for line in ports.splitlines():
        if line.startswith("Hardware Port:"):
            current = {"port": line.split(":", 1)[1].strip()}
        elif line.startswith("Device:") and current:
            current["device"] = line.split(":", 1)[1].strip()
            hardware.append(current)
            current = None
    wifi = []
    for item in hardware:
        if item.get("port", "").lower() in {"wi-fi", "wifi", "airport"}:
            wifi.append({**item, "power": optional_command(
                ["networksetup", "-getairportpower", item["device"]])})
    interface_listing = optional_command(["ifconfig", "-l"])
    interfaces = interface_listing.split()
    active = []
    for name in interfaces:
        if name == "lo0":
            continue
        details = optional_command(["ifconfig", name])
        if re.search(r"\bstatus: active\b", details):
            active.append(name)
    def route_device(args):
        result = subprocess.run(args, capture_output=True, text=True, timeout=5)
        text = (result.stdout + "\n" + result.stderr).strip().lower()
        known_absent = result.returncode != 0 and "not in table" in text
        device = next((line.split(":", 1)[1].strip() for line in result.stdout.splitlines()
                       if line.strip().startswith("interface:")), None) if result.returncode == 0 else None
        return device, result.returncode == 0 or known_absent

    default_device, ipv4_query_ok = route_device(["route", "-n", "get", "default"])
    ipv6_device, ipv6_query_ok = route_device(["route", "-n", "get", "-inet6", "default"])
    return {"hardware_ports": hardware, "wifi": wifi, "active_non_loopback": active,
            "default_route_interface": default_device, "ipv6_default_route_interface": ipv6_device,
            "interface_listing_available": interface_listing != "unavailable",
            "route_query_available": shutil.which("route") is not None and
                                     ipv4_query_ok and ipv6_query_ok,
            "route_state": {"ipv4": "default_route" if default_device else "no_default_route" if ipv4_query_ok else "unavailable",
                            "ipv6": "default_route" if ipv6_device else "no_default_route" if ipv6_query_ok else "unavailable"}}


def network_looks_offline(snapshot: dict) -> bool:
    if (not snapshot.get("interface_listing_available") or
            not snapshot.get("route_query_available") or not snapshot.get("wifi")):
        return False
    if any("off" not in item.get("power", "").lower() for item in snapshot["wifi"]):
        return False
    wifi_on = any(re.search(r"\bon\b", item.get("power", "").lower()) for item in snapshot["wifi"])
    route_present = bool(snapshot.get("default_route_interface") or
                         snapshot.get("ipv6_default_route_interface"))
    external_active = any(re.match(r"^(en\d+|utun\d+|ppp\d+|pdp_ip\d+|tun\d+|tap\d+)$", name)
                          for name in snapshot["active_non_loopback"])
    return not wifi_on and not route_present and not external_active


def percentile95(values: list[float]) -> float:
    if not values:
        raise ValueError("p95 requires at least one value")
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def yes(prompt: str) -> bool:
    return input(f"{prompt} [y/N] ").strip().lower() in {"y", "yes"}


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    with temp.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def login_headers():
    if not _login_password:
        raise AcceptanceError("Local server login is unavailable")
    token = base64.b64encode(('kit:' + _login_password).encode()).decode()
    return {'Authorization': 'Basic ' + token}


def http_json(method: str, path: str, body: dict | None = None, timeout: int = 10) -> tuple[int, dict]:
    origin = f"http://{ORIGIN_HOST}:{PORT}"
    headers = {**login_headers(), "Content-Type": "application/json", "Connection": "close"}
    if method == "POST":
        status, session = http_json("GET", "/api/session", timeout=timeout)
        token = session.get("csrf_token") if isinstance(session, dict) else None
        if status != 200 or not isinstance(token, str) or not token:
            raise AcceptanceError("Local write confirmation is unavailable")
        headers.update({"Origin": origin, "X-CSRF-Token": token})
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        f"{origin}{path}", data=data, method=method, headers=headers)
    try:
        with LOOPBACK_HTTP.open(request, timeout=timeout) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise AcceptanceError(f"Oversized API response for {path}")
            return response.status, json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read(100_001)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            payload = {"detail": raw.decode("utf-8", "replace")}
        return exc.code, payload


def ensure_port_free() -> None:
    try:
        with socket.create_connection((ORIGIN_HOST, PORT), timeout=0.25):
            raise AcceptanceError(f"Loopback port {PORT} is in use; identify and stop that service first.")
    except OSError:
        return


def verify_prerequisites(python: Path, chrome: Path, node: str, playwright: str) -> dict:
    if ROOT not in (SSD_MOUNT / "offline-kit-main", SSD_MOUNT / "M1-maps-r7/checkout"):
        raise AcceptanceError(f"Run from the supported SSD checkout; found {ROOT}.")
    if not (ROOT / "frontend/dist/index.html").is_file():
        raise AcceptanceError("Production frontend is missing. Build it before disconnecting the network.")
    if not python.is_file() or not os.access(python, os.X_OK):
        raise AcceptanceError(f"Offline Python environment is missing: {python}")
    probe = subprocess.run([str(python), "-c", "import fastapi, uvicorn"], cwd=ROOT,
                           capture_output=True, text=True, timeout=15)
    if probe.returncode:
        raise AcceptanceError(f"Offline Python dependencies are unavailable: {probe.stderr.strip()}")
    if not chrome.is_file() or not os.access(chrome, os.X_OK):
        raise AcceptanceError(f"Chrome is unavailable at {chrome}")
    node_path = shutil.which(node)
    if not node_path:
        raise AcceptanceError(f"Node is unavailable: {node}")
    result = subprocess.run([node_path, "--input-type=module", "-e",
                             "await import(process.env.PLAYWRIGHT_MODULE || 'playwright')"],
                           cwd=ROOT, env={**os.environ, "PLAYWRIGHT_MODULE": playwright},
                           capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise AcceptanceError(f"Playwright is unavailable: {result.stderr.strip()}")
    try:
        manifest = json.loads((ROOT / "config/map-viewer.json").read_text())
        sys.path.insert(0, str(ROOT / "scripts"))
        from prepare_map_overview import verify
        verify(ROOT / "maps/packages/global-overview", manifest)
    except Exception as exc:
        raise AcceptanceError(f"Pinned worldwide overview is not verified: {exc}") from exc
    ensure_port_free()
    return {"python": subprocess.check_output([str(python), "--version"], text=True).strip(),
            "chrome": subprocess.check_output([str(chrome), "--version"], text=True).strip(),
            "node": subprocess.check_output([node_path, "--version"], text=True).strip(),
            "playwright_module": playwright,
            "map_viewer_manifest_sha256": hashlib.sha256(
                (ROOT / "config/map-viewer.json").read_bytes()).hexdigest()}


def run_fixture_suite(python: Path, output: Path) -> dict:
    args = [str(python), "-B", "-m", "unittest", "tests.test_map_imports",
            "tests.test_map_packages", "tests.test_map_viewer", "tests.test_maps", "tests.test_travel", "-v"]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
           "PYTHONNOUSERSITE": "1"}
    result = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
    (output / "fixture-tests.log").write_text(result.stdout + "\n" + result.stderr)
    return {"passed": result.returncode == 0, "command": " ".join(args),
            "return_code": result.returncode,
            "summary": next((line.strip() for line in reversed((result.stdout + result.stderr).splitlines())
                             if line.strip().startswith("Ran ")), None)}


def start_server(python: Path, output: Path) -> subprocess.Popen:
    global _login_password
    _login_password = None
    read_fd, write_fd = os.pipe()
    process = None
    try:
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
               "PYTHONNOUSERSITE": "1", "OFFLINE_KIT_LOGIN_OUTPUT_FD": str(write_fd)}
        with (output / "server.log").open("a", encoding="utf-8") as log:
            process = subprocess.Popen([str(python), "-B", "-m", "uvicorn", "offline_kit.web:app",
                                        "--host", ORIGIN_HOST, "--port", str(PORT)],
                                       cwd=ROOT, env=env, pass_fds=(write_fd,),
                                       stdout=log, stderr=subprocess.STDOUT)
        os.close(write_fd)
        write_fd = None
        deadline = time.monotonic() + 30
        credential = b''
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AcceptanceError("Local app server stopped before readiness")
            if _login_password is None:
                if not select.select([read_fd], [], [], .25)[0]:
                    continue
                chunk = os.read(read_fd, 128)
                credential += chunk
                if not chunk or len(credential) > 128:
                    raise AcceptanceError("Local server did not provide valid login credentials")
                if not credential.endswith(b'\n'):
                    continue
                password = credential.decode('ascii').strip()
                if not re.fullmatch(r'[A-Za-z0-9_-]{32}', password):
                    raise AcceptanceError("Local server did not provide valid login credentials")
                _login_password = password
            try:
                status, payload = http_json("GET", "/api/maps/status", timeout=2)
                if status == 200 and payload.get("ready"):
                    if sys.stderr.isatty():
                        print(f"MAP-03 browser login — username kit, password {_login_password}",
                              file=sys.stderr)
                    return process
            except (OSError, ValueError, AcceptanceError):
                pass
            time.sleep(.25)
        raise AcceptanceError("Local map server did not become ready; inspect server.log")
    except BaseException:
        stop_server(process)
        raise
    finally:
        os.close(read_fd)
        if write_fd is not None:
            os.close(write_fd)


def stop_server(process: subprocess.Popen | None) -> None:
    global _login_password
    _login_password = None
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def measure_ranges(package_id: str, size: int) -> dict:
    durations = []
    statuses = []
    for index in range(WARM_RANGE_COUNT + 1):
        start = (index * RANGE_BYTES) % max(1, size - RANGE_BYTES)
        end = min(size - 1, start + RANGE_BYTES - 1)
        request = urllib.request.Request(
            f"http://{ORIGIN_HOST}:{PORT}/api/maps/regions/{package_id}/region.pmtiles",
            headers={**login_headers(), "Range": f"bytes={start}-{end}", "Connection": "close"})
        begun = time.perf_counter()
        with LOOPBACK_HTTP.open(request, timeout=10) as response:
            content = response.read(RANGE_BYTES + 1)
            statuses.append(response.status)
            if response.status != 206 or len(content) != end - start + 1:
                raise AcceptanceError(f"Regional range {index} failed integrity/length checks")
            if response.headers.get("Content-Range") != f"bytes {start}-{end}/{size}":
                raise AcceptanceError(f"Regional range {index} returned an invalid Content-Range")
        durations.append(round((time.perf_counter() - begun) * 1000, 3))
    warm = durations[1:]
    p95 = percentile95(warm)
    return {"request_bytes": RANGE_BYTES, "first_request_ms": durations[0],
            "warm_request_count": len(warm), "warm_min_ms": min(warm),
            "warm_median_ms": statistics.median(warm), "warm_p95_ms": p95,
            "warm_max_ms": max(warm), "statuses": sorted(set(statuses)),
            "pass": durations[0] <= 500 and p95 <= 250}


def run_browser(python: Path, node: str, chrome: Path, playwright: str,
                output: Path, package_id: str, package_name: str,
                server_started_ms: int) -> dict:
    # Keep the collector and browser checks together when testing a staged app ROOT.
    script = Path(__file__).resolve().with_name("validate_map03_browser.mjs")
    env = {**os.environ, "CHROME_PATH": str(chrome), "PLAYWRIGHT_MODULE": playwright,
           "MAP03_TEST_ORIGIN": f"http://{ORIGIN_HOST}:{PORT}",
           "MAP03_TEST_OUTPUT": str(output), "MAP03_TEST_PACKAGE_ID": package_id,
           "MAP03_TEST_PACKAGE_NAME": package_name,
           "MAP03_TEST_SERVER_STARTED_AT_MS": str(server_started_ms)}
    login_headers()  # Fail before launching a browser without a current login.
    result = subprocess.run([node, str(script)], cwd=ROOT, env=env, input=_login_password,
                            capture_output=True, text=True, timeout=240)
    (output / "browser.stdout.json").write_text(result.stdout)
    (output / "browser.stderr.log").write_text(result.stderr)
    report_path = output / "browser.json"
    if not report_path.is_file():
        return {"passed": False, "return_code": result.returncode,
                "error": "Browser harness produced no browser.json"}
    report = json.loads(report_path.read_text())
    report["process_return_code"] = result.returncode
    report["passed"] = bool(report.get("passed") and result.returncode == 0)
    write_json(report_path, report)
    return report


def run_m4_query(python: Path, output: Path) -> dict:
    args = [str(python), "-B", str(ROOT / "scripts/maps.py"), "name", "Atlanta",
            "--region", "us-georgia"]
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
                                 "PYTHONNOUSERSITE": "1"}, timeout=40)
    (output / "m4-query.stdout.json").write_text(result.stdout)
    (output / "m4-query.stderr.log").write_text(result.stderr)
    try:
        body = json.loads(result.stdout)
        count = len(body.get("results", []))
        provenance = body.get("provenance", {})
    except (ValueError, AttributeError, TypeError):
        count, provenance = 0, {}
    return {"passed": result.returncode == 0 and count > 0 and
            provenance.get("region") == "us-georgia", "return_code": result.returncode,
            "result_count": count, "provenance_region": provenance.get("region"),
            "command": "scripts/maps.py name Atlanta --region us-georgia"}


def scan_import(package_id: str, edition: str) -> tuple[dict, float]:
    begun = time.perf_counter()
    code, body = http_json("POST", "/api/maps/imports/scan")
    elapsed = (time.perf_counter() - begun) * 1000
    if code != 200:
        raise AcceptanceError(f"Import scan failed ({code}): {body}")
    matches = [item for item in body.get("imports", [])
               if item.get("id") == package_id and item.get("edition") == edition]
    if len(matches) != 1 or matches[0].get("state") != "valid":
        raise AcceptanceError(f"Expected one valid import {package_id}/{edition}; found {matches}")
    return matches[0], elapsed


def check_candidate_file(package_id: str, edition: str) -> dict:
    package_dir = ROOT / "maps/imports" / package_id / edition
    for directory in (ROOT / "maps", ROOT / "maps/imports", ROOT / "maps/imports" / package_id,
                      package_dir):
        info = directory.stat(follow_symlinks=False)
        if not stat.S_ISDIR(info.st_mode):
            raise AcceptanceError(f"Import path contains a symlink or non-directory: {directory}")
    manifest = package_dir / "manifest.json"
    archive = package_dir / "region.pmtiles"
    for path in (manifest, archive):
        info = path.stat(follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise AcceptanceError(f"Candidate contains a symlink or non-regular file: {path.name}")
    if manifest.stat().st_size > 64 * 1024:
        raise AcceptanceError("Candidate manifest exceeds the 64 KiB scan budget")
    if not 8 <= archive.stat().st_size <= MAX_PACKAGE_BYTES:
        raise AcceptanceError("Candidate archive must be 8 bytes–100 MB for this acceptance budget")
    return {"manifest_bytes": manifest.stat().st_size, "archive_bytes": archive.stat().st_size}


def install_and_remove_trial(args, output: Path, report: dict, volume: dict,
                             initial_server: subprocess.Popen) -> dict:
    package_id, edition = args.package_id, args.edition
    report["candidate_file_preflight"] = check_candidate_file(package_id, edition)
    preexisting, scan_ms = scan_import(package_id, edition)
    metadata = preexisting.get("metadata") or {}
    size, sha256, name = metadata.get("bytes"), metadata.get("sha256"), metadata.get("name")
    if not isinstance(size, int) or size < 8 or size > MAX_PACKAGE_BYTES:
        raise AcceptanceError(f"Candidate must be 8 bytes–100 MB for the registered acceptance budgets; found {size}")
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise AcceptanceError("Scanner did not return a verified SHA-256 for the candidate")
    catalog = json.loads((ROOT / "config/map-package-catalog.json").read_text())
    if any(item.get("id") == package_id for item in catalog.get("packages", [])):
        raise AcceptanceError("Candidate ID conflicts with the trusted regional catalog")
    code, installed = http_json("GET", "/api/maps/regions")
    if code != 200:
        raise AcceptanceError(f"Could not read installed regional packages: {installed}")
    if any(item.get("id") == package_id for item in installed.get("packages", [])):
        raise AcceptanceError("Candidate ID is already installed; refusing to replace or remove existing data")
    managed_dir = ROOT / "maps/packages/regions" / package_id
    if managed_dir.exists() or managed_dir.is_symlink():
        raise AcceptanceError("A managed directory for this candidate ID already exists; refusing to adopt or remove it")
    global_status, global_map = http_json("GET", "/api/maps/status")
    disk = shutil.disk_usage(ROOT)
    required = size + MIN_HEADROOM_BYTES
    if disk.free < required:
        raise AcceptanceError(f"Insufficient headroom: {disk.free} free, {required} required")
    report["candidate"] = {"id": package_id, "edition": edition, "name": name,
                            "bytes": size, "sha256": sha256,
                            "source_snapshot_date": metadata.get("source_snapshot_date"),
                            "bounds": metadata.get("bounds"), "min_zoom": metadata.get("min_zoom"),
                            "max_zoom": metadata.get("max_zoom"), "license": metadata.get("license"),
                            "attribution": metadata.get("attribution"),
                            "build_recipe": metadata.get("build_recipe"),
                            "import_path": preexisting.get("path"),
                            "volume_uuid": volume.get("volume_uuid")}
    report["measurements"] = {"scan_ms": round(scan_ms, 3), "free_before_install_bytes": disk.free,
                               "headroom_required_bytes": required,
                               "global_map_bytes": global_map.get("bytes"),
                               "other_installed_region_bytes": sum(
                                   item.get("bytes", 0) for item in installed.get("packages", [])
                                   if item.get("installed")),
                               "global_plus_installed_regions_bytes":
                                   (global_map.get("bytes") or 0) + sum(
                                       item.get("bytes", 0) for item in installed.get("packages", [])
                                       if item.get("installed")) + size}
    if report["measurements"]["global_plus_installed_regions_bytes"] > MAX_PACKAGE_BYTES:
        raise AcceptanceError("Global overview plus this regional archive exceeds the 100 MB budget")
    if not global_map.get("ready"):
        raise AcceptanceError("Worldwide overview did not pass its integrity/readiness check")
    if not yes(f"Temporarily install and then remove {name} ({size} bytes, SHA-256 {sha256})? The imported source is preserved."):
        raise AcceptanceError("Operator declined consent for the temporary managed install/remove cycle")

    begin = time.perf_counter()
    status, job = http_json("POST", f"/api/maps/imports/{package_id}/{edition}/install",
                            {"consent": True, "sha256": sha256})
    if status != 202:
        raise AcceptanceError(f"Install request failed ({status}): {job}")
    job_id = job.get("job_id")
    if not job_id:
        raise AcceptanceError("Install response did not return a job ID")
    current_server = initial_server
    install_submitted = False
    install_completed_by_job = False
    package_removed = False
    try:
        install_submitted = True
        deadline = time.monotonic() + max(30, min(180, 15 + size / 1_000_000))
        while time.monotonic() < deadline:
            status, job = http_json("GET", f"/api/maps/regions/jobs/{job_id}")
            if status != 200:
                raise AcceptanceError(f"Install job status failed ({status}): {job}")
            if job.get("state") not in {"queued", "copying", "verifying", "activating"}:
                break
            time.sleep(0.2)
        install_ms = (time.perf_counter() - begin) * 1000
        if job.get("state") != "installed":
            raise AcceptanceError(f"Candidate install failed: {job}")
        install_completed_by_job = True
        status, packages = http_json("GET", "/api/maps/regions")
        region = next((item for item in packages.get("packages", []) if item.get("id") == package_id), None)
        if status != 200 or not region or region.get("verification_state") != "verified":
            raise AcceptanceError(f"Installed package is not registered as verified: {region}")
        range_measurements = measure_ranges(package_id, size)
        report["measurements"].update({"install_ms": round(install_ms, 3),
                                      "range_requests": range_measurements,
                                      "free_after_install_bytes": shutil.disk_usage(ROOT).free})
        stop_server(current_server)
        current_server = None
        cold_start_started = time.perf_counter()
        server_started_ms = int(time.time() * 1000)
        current_server = start_server(args.python, output)
        report["measurements"]["server_ready_after_restart_ms"] = round(
            (time.perf_counter() - cold_start_started) * 1000, 3)
        browser = run_browser(args.python, args.node, args.chrome, args.playwright,
                              output, package_id, name, server_started_ms)
        report["browser"] = browser
        print(f"\nManual checks at http://{ORIGIN_HOST}:{PORT} (keep networks disconnected):")
        print("1. Open Library/Browse, reset category/search filters, and open an existing local item.")
        print("   Confirm its details/content load. Map-import warnings are not this Catalog check.")
        print("2. Open Chat. Select gemma3:1b, send 'What should I open to view the offline worldwide overview?',")
        print("   and wait for an answer with a viewer-guide.txt citation. Generic test messages have no matching source.")
        print("   Keep this Terminal waiting until the browser checks are finished; answering stops the app server.")
        print("Do not install/update map or search packages, download models, or change settings for this check.")
        print("Answer y only if BOTH checks worked. Otherwise answer n and report which check failed or was not tested.")
        if not yes("Did both local Catalog browsing and a local Chat response work offline?"):
            report["manual_catalog_chat_passed"] = False
        else:
            report["manual_catalog_chat_passed"] = True
        if not browser.get("passed"):
            raise AcceptanceError("Regional browser/offline/performance checks failed; see browser.json")
        if not range_measurements.get("pass"):
            raise AcceptanceError("Regional range latency exceeded its pre-registered budget")
        if scan_ms > 10_000 or install_ms > 30_000:
            raise AcceptanceError("Import scan/install exceeded its pre-registered budget")
        if report["measurements"]["free_after_install_bytes"] < MIN_HEADROOM_BYTES:
            raise AcceptanceError("Post-install disk headroom fell below 20 MiB")
        if not report["manual_catalog_chat_passed"]:
            raise AcceptanceError("Manual local Catalog/Chat smoke check failed or was declined")
        return {"passed": True, "package_removed": True}
    finally:
        if install_submitted:
            if current_server is None or current_server.poll() is not None:
                try:
                    current_server = start_server(args.python, output)
                except (AcceptanceError, OSError, subprocess.SubprocessError):
                    current_server = None
            if current_server is not None:
                try:
                    if job_id:
                        status, job_state = http_json("GET", f"/api/maps/regions/jobs/{job_id}")
                        if status == 200 and job_state.get("state") in {
                                "queued", "copying", "verifying", "activating"}:
                            http_json("POST", f"/api/maps/regions/jobs/{job_id}/cancel", {})
                            deadline = time.monotonic() + 30
                            while time.monotonic() < deadline:
                                status, job_state = http_json("GET", f"/api/maps/regions/jobs/{job_id}")
                                if status != 200 or job_state.get("state") not in {
                                        "queued", "copying", "verifying", "activating"}:
                                    break
                                time.sleep(0.2)
                            else:
                                report["cleanup_pending"] = {
                                    "id": package_id,
                                    "detail": "Install cancellation did not settle; inspect the job and staging files before retrying."}
                                raise AcceptanceError(report["cleanup_pending"]["detail"])
                    code, packages = http_json("GET", "/api/maps/regions")
                    package_with_id = next((item for item in packages.get("packages", [])
                                            if item.get("id") == package_id), None) if code == 200 else None
                    owned = (package_with_id if install_completed_by_job and package_with_id and
                             package_with_id.get("sha256") == sha256 else None)
                    if install_completed_by_job and not owned:
                        raise AcceptanceError("The runner's installed package cannot be identified safely; left managed data untouched")
                    if not install_completed_by_job and package_with_id:
                        raise AcceptanceError("A package with this ID appeared outside the runner's completed install; left it untouched")
                    managed_dir = ROOT / "maps/packages/regions" / package_id
                    if not install_completed_by_job and (managed_dir.exists() or managed_dir.is_symlink()):
                        report["cleanup_pending"] = {
                            "id": package_id,
                            "detail": "An unregistered managed directory exists; left it untouched for explicit recovery."}
                        raise AcceptanceError(report["cleanup_pending"]["detail"])
                    if owned:
                        remove_begin = time.perf_counter()
                        code, removed = http_json(
                            "POST", f"/api/maps/regions/{package_id}/remove", {"consent": True})
                        if code != 200 or not removed.get("removed") or removed.get("cleanup_pending"):
                            raise AcceptanceError(f"Temporary managed package could not be removed safely: {removed}")
                        report["measurements"]["remove_ms"] = round(
                            (time.perf_counter() - remove_begin) * 1000, 3)
                    code, packages = http_json("GET", "/api/maps/regions")
                    if code != 200 or any(item.get("id") == package_id
                                          for item in packages.get("packages", [])):
                        raise AcceptanceError("Managed test package remains registered after removal")
                    remove_started = time.perf_counter()
                    after, after_ms = scan_import(package_id, edition)
                    if after.get("metadata", {}).get("sha256") != sha256:
                        raise AcceptanceError("Original imported package was not preserved unchanged")
                    report["source_preserved_after_remove"] = True
                    report["measurements"]["second_scan_ms"] = round(after_ms, 3)
                    report["measurements"]["second_scan_elapsed_ms"] = round(
                        (time.perf_counter() - remove_started) * 1000, 3)
                    if after_ms > 10_000:
                        raise AcceptanceError("Post-removal scan exceeded its 10 second budget")
                    package_removed = True
                finally:
                    stop_server(current_server)
        if not package_removed and install_submitted:
            report["cleanup_pending"] = {
                "id": package_id,
                "detail": "The runner could not confirm removal. Inspect maps/packages/regions/registry.json before retrying."}


def stop_and_capture(process: subprocess.Popen | None) -> None:
    stop_server(process)


def run_phase(args, output: Path, report: dict) -> dict:
    volume = volume_identity(SSD_MOUNT)
    net = network_snapshot()
    report["network_snapshot"] = net
    report["network_state_looks_offline"] = network_looks_offline(net)
    if not report["network_state_looks_offline"]:
        raise AcceptanceError("Network preflight found Wi-Fi, a default route, or an active external adapter. Disconnect them and retry.")
    if not yes("Confirm Wi-Fi, Ethernet, VPN, and tethering are disconnected; only loopback should reach the evaluation app."):
        raise AcceptanceError("Operator did not confirm network isolation")
    report["operator_confirmed_network_isolated"] = True
    report["volume"] = volume
    report["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    report["checkout_commit"] = optional_command(["git", "rev-parse", "HEAD"])
    report["checkout_dirty"] = bool(optional_command(["git", "status", "--porcelain"]))
    report["fixture_tests"] = run_fixture_suite(args.python, output)
    if not report["fixture_tests"]["passed"]:
        raise AcceptanceError("Focused MAP regression tests failed; inspect fixture-tests.log")
    process = None
    try:
        process = start_server(args.python, output)
        report["m4_query"] = run_m4_query(args.python, output)
        if not report["m4_query"]["passed"]:
            raise AcceptanceError("Offline M4 Atlanta query failed; inspect m4-query logs")
        report["lifecycle"] = install_and_remove_trial(args, output, report, volume, process)
        process = None  # The lifecycle helper restarts and stops the server for its cold-start sample.
    finally:
        stop_and_capture(process)
    report["technical_passed"] = bool(report.get("lifecycle", {}).get("passed") and
                                      report.get("fixture_tests", {}).get("passed") and
                                      report.get("m4_query", {}).get("passed"))
    return report


def load_license_decision(path: Path | None, package_id: str, sha256: str) -> dict:
    if path is None:
        return {"approved": False, "status": "missing", "record": None}
    try:
        raw = path.read_bytes()
        record = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        return {"approved": False, "status": "unreadable", "record_name": path.name, "detail": str(exc)}
    if not isinstance(record, dict):
        return {"approved": False, "status": "invalid_record", "record_name": path.name}
    approved = (record.get("decision") == "approved" and record.get("package_id") == package_id and
                record.get("sha256") == sha256 and bool(record.get("reviewer")) and
                bool(record.get("decision_date")) and bool(record.get("distribution_scope")))
    return {"approved": approved, "status": "approved" if approved else "not_approved_or_hash_mismatch",
            "record_name": path.name, "record_sha256": hashlib.sha256(raw).hexdigest(),
            "package_id_matches": record.get("package_id") == package_id,
            "sha256_matches": record.get("sha256") == sha256,
            "decision": record.get("decision"),
            "reviewer_recorded": bool(record.get("reviewer")),
            "decision_date_recorded": bool(record.get("decision_date")),
            "distribution_scope_recorded": bool(record.get("distribution_scope"))}


def phase_run(args) -> int:
    hardware = hardware_record()
    volume = volume_identity(SSD_MOUNT)
    output = ROOT / "docs/evidence/maps/map03/m1" / (
        time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:8])
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema_version": 1, "phase": "run", "passed": False,
              "hardware": hardware, "report_dir": str(output)}
    write_json(output / "evaluation.json", report)
    try:
        details = verify_prerequisites(args.python, args.chrome, args.node, args.playwright)
        report["prerequisites"] = details
        report["volume"] = volume
        run_output = output / "run"
        run_output.mkdir()
        report = run_phase(args, run_output, report)
        report["run_artifacts"] = str(run_output)
        report["phase_status"] = "technical_passed_pending_eject_remount_and_license_review"
    except (AcceptanceError, OSError, ValueError, subprocess.SubprocessError) as exc:
        report["error"] = str(exc)
        report["phase_status"] = "failed_or_blocked"
    write_json(output / "evaluation.json", report)
    print(json.dumps({"technical_passed": report.get("technical_passed", False),
                      "phase_status": report["phase_status"], "report_dir": str(output),
                      "error": report.get("error")}, indent=2))
    if report.get("technical_passed"):
        print("After this process exits: safely eject OFFLINE-KIT, confirm it is absent, reconnect it, then run --phase resume --report-dir")
        return 0
    return 1


def phase_resume(args) -> int:
    hardware = hardware_record()
    requested_report_dir = args.report_dir.absolute()
    if requested_report_dir.is_symlink():
        raise AcceptanceError("Resume report directory must not be a symlink")
    report_dir = requested_report_dir.resolve()
    allowed_reports = (ROOT / "docs/evidence/maps/map03/m1").resolve()
    if not report_dir.is_relative_to(allowed_reports):
        raise AcceptanceError(f"Resume report must be inside {allowed_reports}")
    report_path = report_dir / "evaluation.json"
    if not report_path.is_file() or report_path.is_symlink():
        raise AcceptanceError(f"Evaluation report is missing: {report_path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if (report.get("technical_passed") is not True or
            report.get("phase_status") not in {
                "technical_passed_pending_eject_remount_and_license_review", "incomplete"}):
        raise AcceptanceError("The first phase did not pass; a remount phase cannot close this evaluation")
    if not yes("Did you safely eject the SSD, verify it disappeared from /Volumes, and reconnect the same SSD?"):
        raise AcceptanceError("Operator did not confirm the physical eject/remount sequence")
    mount_loss_ok = yes("Did the Maps workflow report the SSD/map unavailable cleanly while disconnected and return to ready after reconnection, with no writes outside the SSD?")
    current_volume = volume_identity(SSD_MOUNT)
    expected_uuid = report.get("volume", {}).get("volume_uuid")
    if not expected_uuid or current_volume.get("volume_uuid") != expected_uuid:
        raise AcceptanceError("Remounted volume UUID does not match the volume evaluated in phase run")
    device_number_same = current_volume.get("device_number") == report.get("volume", {}).get("device_number")
    package_id = report.get("candidate", {}).get("id")
    edition = report.get("candidate", {}).get("edition")
    if package_id != args.package_id or edition != args.edition:
        raise AcceptanceError("Resume package ID/edition does not match the original evaluation")
    # Preserve the exact previous evaluation, including failed resume results.
    snapshot = report_dir / ("evaluation-before-resume-" +
                            time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) +
                            "-" + uuid.uuid4().hex[:8] + ".json")
    with snapshot.open("xb") as saved:
        saved.write(report_path.read_bytes())
    report["resume_hardware"] = hardware
    report["remount"] = {"operator_confirmed_ejected_and_reconnected": True,
                         "volume_uuid_matches": True, "device_number_unchanged": device_number_same,
                         "mount_loss_and_recovery_passed": mount_loss_ok,
                         "volume": current_volume}
    try:
        details = verify_prerequisites(args.python, args.chrome, args.node, args.playwright)
        report["resume_prerequisites"] = details
        resume_output = report_dir / ("resume-" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) +
                                      "-" + uuid.uuid4().hex[:8])
        resume_output.mkdir(exist_ok=False)
        resumed = run_phase(args, resume_output, {"hardware": hardware})
        resumed["artifact_dir"] = str(resume_output)
        report["resume_technical"] = resumed
    except (AcceptanceError, OSError, ValueError, subprocess.SubprocessError) as exc:
        report["resume_technical"] = {"technical_passed": False, "error": str(exc)}
    decision = load_license_decision(args.license_review, package_id,
                                     report.get("candidate", {}).get("sha256", ""))
    report["license_review"] = decision
    report["passed"] = bool(report.get("technical_passed") and
                            report["resume_technical"].get("technical_passed") and
                            decision.get("approved") and report["remount"].get("volume_uuid_matches") and
                            report["remount"].get("mount_loss_and_recovery_passed"))
    report["phase_status"] = "passed" if report["passed"] else "incomplete"
    report["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    write_json(report_path, report)
    print(json.dumps({"passed": report["passed"], "phase_status": report["phase_status"],
                      "license_review": decision["status"], "report_dir": str(report_dir),
                      "resume_error": report["resume_technical"].get("error")}, indent=2))
    return 0 if report["passed"] else 1


def parse_args(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("run", "resume"), required=True)
    parser.add_argument("--package-id", required=True, help="ID in maps/imports/<id>/<edition>/")
    parser.add_argument("--edition", required=True, help="Edition directory under the import ID")
    parser.add_argument("--python", type=Path, default=ROOT / "projects/offline-lab/.venv/bin/python")
    parser.add_argument("--chrome", type=Path, default=CHROME_DEFAULT)
    parser.add_argument("--node", default=os.environ.get("MAP03_NODE", "node"))
    parser.add_argument("--playwright", default=os.environ.get("PLAYWRIGHT_MODULE", "playwright"))
    parser.add_argument("--report-dir", type=Path)
    parser.add_argument("--license-review", type=Path,
                        help="Counsel JSON with decision=approved and matching package_id/sha256")
    args = parser.parse_args(argv)
    args.python = args.python.resolve()
    args.chrome = args.chrome.resolve()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", args.package_id):
        parser.error("--package-id must use the supported lowercase ID format")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", args.edition):
        parser.error("--edition has an invalid format")
    if not 1 <= PORT <= 65535:
        parser.error("MAP03_TEST_PORT must be between 1 and 65535")
    if args.phase == "resume" and args.report_dir is None:
        parser.error("--phase resume requires --report-dir")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.phase == "run":
            return phase_run(args)
        return phase_resume(args)
    except (AcceptanceError, OSError, ValueError, subprocess.SubprocessError) as exc:
        return_code = 1
        print(f"MAP-03 acceptance blocked: {exc}", file=sys.stderr)
        return return_code


if __name__ == "__main__":
    raise SystemExit(main())
