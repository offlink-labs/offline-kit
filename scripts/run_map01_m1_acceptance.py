#!/usr/bin/env python3
"""Run MAP-01's automated checks on the target M1 and write acceptance evidence.

The runner is offline-only. It never changes network settings, downloads data,
or ejects the SSD. The operator performs those physical checks and records the
results when prompted.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PORT = int(os.environ.get("MAP_TEST_PORT", "8767"))
ORIGIN = f"http://127.0.0.1:{PORT}"
PYTHON = ROOT / "projects/offline-lab/.venv/bin/python"
CHROME = Path(os.environ.get(
    "CHROME_PATH", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
))
HARNESS = ROOT / "scripts/validate_map_viewer.mjs"
LOOPBACK_HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class AcceptanceError(RuntimeError):
    pass


def command(args: list[str], *, timeout: int = 10) -> str:
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise AcceptanceError(
            f"Command failed ({result.returncode}): {' '.join(args)}\n"
            f"{result.stderr.strip()}"
        )
    return result.stdout.strip()


def optional_command(args: list[str]) -> str:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=5)
        return result.stdout.strip() if result.returncode == 0 else "unavailable"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def hardware_record() -> dict:
    model = "unavailable"
    try:
        chip = command(["sysctl", "-n", "machdep.cpu.brand_string"])
        memory_bytes = int(command(["sysctl", "-n", "hw.memsize"]))
        model = optional_command(["sysctl", "-n", "hw.model"])
    except AcceptanceError:
        # Some managed shells deny sysctl. system_profiler is the read-only
        # fallback; only allowlisted hardware fields are copied to evidence.
        details = json.loads(command(["system_profiler", "SPHardwareDataType", "-json"], timeout=30))
        overview = details["SPHardwareDataType"][0]
        chip = overview.get("chip_type", "unavailable")
        memory_text = overview.get("physical_memory", "0 GB").split()[0]
        memory_bytes = round(float(memory_text) * 1_000_000_000)
        model = overview.get("machine_model", "unavailable")
    if "Apple M1" not in chip or not (7_500_000_000 <= memory_bytes <= 8_700_000_000):
        raise AcceptanceError(
            f"This gate must run on the 8 GB Apple M1; detected {chip}, {memory_bytes} bytes RAM."
        )
    return {
        "chip": chip,
        "memoryBytes": memory_bytes,
        "macOS": command(["sw_vers", "-productVersion"]),
        "macOSBuild": command(["sw_vers", "-buildVersion"]),
        "machineModel": model,
    }


def network_snapshot() -> dict:
    ports = optional_command(["networksetup", "-listallhardwareports"])
    devices = []
    current_port = None
    for line in ports.splitlines():
        if line.startswith("Hardware Port:"):
            current_port = line.split(":", 1)[1].strip()
        elif line.startswith("Device:") and current_port:
            devices.append({"port": current_port, "device": line.split(":", 1)[1].strip()})
            current_port = None

    active = []
    for device in optional_command(["ifconfig", "-l"]).split():
        if device == "lo0":
            continue
        info = optional_command(["ifconfig", device])
        if re.search(r"\bstatus: active\b", info):
            active.append(device)

    wifi = []
    for item in devices:
        if item["port"].lower() in {"wi-fi", "wifi", "airport"}:
            wifi.append({
                **item,
                "power": optional_command(["networksetup", "-getairportpower", item["device"]]),
            })
    route = optional_command(["route", "-n", "get", "default"])
    route_device = next((line.split(":", 1)[1].strip() for line in route.splitlines()
                         if line.strip().startswith("interface:")), None)
    return {"hardwarePorts": devices, "activeNonLoopbackInterfaces": active,
            "wifiPower": wifi, "defaultRouteInterface": route_device}


def confirm(prompt: str) -> bool:
    return input(f"{prompt} [y/N] ").strip().lower() in {"y", "yes"}


def ask_text(prompt: str) -> str:
    return input(f"{prompt}: ").strip()


def prepare_output() -> Path:
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    output = ROOT / "docs/evidence/maps/map01/m1" / stamp
    output.mkdir(parents=True, exist_ok=False)
    return output


def verify_local_prerequisites(output: Path) -> dict:
    if not ROOT.is_relative_to(Path("/Volumes/OFFLINE-KIT")):
        raise AcceptanceError(f"Checkout is not on /Volumes/OFFLINE-KIT: {ROOT}")
    if not (ROOT / "frontend/dist/index.html").is_file():
        raise AcceptanceError("Compiled UI is missing; restore/build it from staged offline artifacts first.")
    if not (ROOT / "maps/packages/global-overview").is_dir():
        raise AcceptanceError("Verified global overview package is missing from maps/packages/global-overview.")
    if not PYTHON.is_file() or not os.access(PYTHON, os.X_OK):
        raise AcceptanceError(f"Offline app Python environment is unavailable: {PYTHON}")
    command([str(PYTHON), "-c", "import fastapi, uvicorn"])
    if not CHROME.is_file() or not os.access(CHROME, os.X_OK):
        raise AcceptanceError(f"Chrome is unavailable at {CHROME}; set CHROME_PATH to the staged browser.")
    node = shutil.which("node")
    if not node:
        raise AcceptanceError("Node is unavailable; select the staged Node tool on PATH.")
    node_version = command([node, "--version"])
    expected_node = "v" + (ROOT / "frontend/.node-version").read_text(encoding="utf-8").strip()
    if node_version != expected_node:
        raise AcceptanceError(f"Use the staged pinned Node version {expected_node}; found {node_version}.")
    env = os.environ.copy()
    module = env.get("PLAYWRIGHT_MODULE", "playwright")
    probe = subprocess.run(
        [node, "--input-type=module", "-e", "await import(process.env.PLAYWRIGHT_MODULE || 'playwright')"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=15,
    )
    if probe.returncode:
        raise AcceptanceError(
            "The staged Playwright Node module is unavailable. Set PLAYWRIGHT_MODULE to its local "
            f"index.mjs path. Details: {probe.stderr.strip()}"
        )

    from prepare_map_overview import verify
    manifest_path = ROOT / "config/map-viewer.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    verify(ROOT / "maps/packages/global-overview", manifest)
    try:
        commit = command(["git", "rev-parse", "HEAD"], timeout=10)
        dirty = bool(command(["git", "status", "--porcelain"], timeout=10))
    except AcceptanceError:
        commit, dirty = "unavailable", True
    browser_version = command([str(CHROME), "--version"])
    return {
        "commit": commit,
        "dirtyCheckout": dirty,
        "manifestSha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "verifiedGlobalPackageBytes": sum(asset["bytes"] for asset in manifest["assets"].values()),
        "python": command([str(PYTHON), "--version"]),
        "node": node_version,
        "browser": browser_version,
        "playwrightModule": module,
        "networkBefore": network_snapshot(),
        "evidenceDirectory": str(output),
    }


def run_m4_query(output: Path) -> dict:
    args = [str(PYTHON), str(ROOT / "scripts/maps.py"), "name", "Atlanta", "--region", "us-georgia"]
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=30,
                            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"})
    (output / "m4-query.stdout.json").write_text(result.stdout, encoding="utf-8")
    (output / "m4-query.stderr.log").write_text(result.stderr, encoding="utf-8")
    try:
        data = json.loads(result.stdout)
        result_count = len(data.get("results", []))
        provenance = data.get("provenance", {})
    except (json.JSONDecodeError, AttributeError, TypeError):
        result_count, provenance = 0, {}
    return {"passed": result.returncode == 0 and result_count > 0 and provenance.get("region") == "us-georgia",
            "command": "projects/offline-lab/.venv/bin/python scripts/maps.py name Atlanta --region us-georgia",
            "returnCode": result.returncode, "resultCount": result_count,
            "provenanceRegion": provenance.get("region")}


def wait_for_server(process: subprocess.Popen, log_path: Path, started_at: float) -> dict:
    deadline = time.monotonic() + 30
    last_error = "not started"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            with LOOPBACK_HTTP.open(ORIGIN + "/api/health", timeout=1) as response:
                response.read()
            with LOOPBACK_HTTP.open(ORIGIN + "/api/maps/status", timeout=5) as response:
                status = json.loads(response.read())
            if not status.get("ready"):
                raise AcceptanceError(f"Map endpoint is not ready: {status}")
            return {"ready": True, "elapsedMs": round((time.monotonic() - started_at) * 1000),
                    "mapStatus": status}
        except (OSError, urllib.error.URLError, json.JSONDecodeError, AcceptanceError) as exc:
            last_error = str(exc)
            time.sleep(0.25)
    raise AcceptanceError(
        f"Loopback UI did not become ready: {last_error}. Server log: {log_path}"
    )


def stop_server(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def verify_reconnected_ssd(output: Path) -> dict:
    log_path = output / "recovery-server.log"
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
            return {"ready": False, "detail": f"Port {PORT} is in use; did not probe an unidentified server."}
    except OSError:
        pass
    env = os.environ.copy()
    env.update({"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1"})
    started = time.monotonic()
    log_file = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [str(PYTHON), "-m", "uvicorn", "offline_kit.web:app", "--host", "127.0.0.1",
         "--port", str(PORT)], cwd=ROOT, env=env, stdout=log_file, stderr=subprocess.STDOUT,
    )
    try:
        info = wait_for_server(process, log_path, started)
        return {"ready": bool(info["mapStatus"].get("ready")), "startup": info}
    except (AcceptanceError, OSError, subprocess.SubprocessError) as exc:
        return {"ready": False, "detail": str(exc)}
    finally:
        stop_server(process)
        log_file.close()


def wait_for_reconnected_volume() -> dict:
    expected = ROOT / "config/map-viewer.json"
    while not expected.is_file():
        input("Reconnect OFFLINE-KIT at /Volumes/OFFLINE-KIT, then press Enter to continue: ")
    info = os.stat(ROOT)
    return {"mounted": True, "deviceId": info.st_dev, "rootPath": str(ROOT)}


def manual_record(hardware: dict, preflight: dict, cold_start_ms: int | None,
                  fixture_passed: bool) -> dict:
    print("\nAutomated browser checks are finished and the test server has stopped.")
    print("Record only outcomes. Do not enter private prompts or personal file contents.\n")
    answers = {
        "operatorLabel": ask_text("Operator initials or role label (avoid full name)"),
        "networkAdaptersDisabled": preflight["networkConfirmed"],
        "attributionVisible": confirm("Were OSM/Protomaps/Natural Earth attribution and labels/glyphs visible?"),
        "retryAndReopenPassed": confirm("Did Retry and closing/reopening Maps work without errors?"),
        "missingCorruptFixturesPassed": fixture_passed,
        "ssdEjectUnavailable": confirm("Using the normal safe-eject workflow, did Maps report unavailable after SSD ejection?"),
    }
    answers["memoryPressureAccepted"] = confirm(
        "Review pressureLevel samples in browser.json. Was there no sustained warning/critical pressure?"
    )
    reconnect = ask_text("After reconnecting the SSD, enter 'ready', 'ready after app restart', or 'failed'").lower()
    answers["ssdReconnectRecovery"] = reconnect
    answers["m4SmokePassed"] = bool(preflight["m4Query"]["passed"] and confirm(
        "Did the offline Atlanta query return the expected result and M4 provenance?"
    ))
    answers["catalogAndChatPassed"] = confirm("Did local catalog browse and local Chat smoke checks pass offline?")
    answers["m4QueryCommand"] = preflight["m4Query"]["command"]
    answers["m4QueryResult"] = f"{preflight['m4Query']['resultCount']} result(s); provenance region {preflight['m4Query']['provenanceRegion']}"
    answers["coldStartMs"] = cold_start_ms
    answers["networkStateSource"] = "Operator confirmed all non-loopback network adapters disabled; interface snapshot is in browser.json"
    answers["passed"] = (
        bool(answers["operatorLabel"]) and answers["networkAdaptersDisabled"] and answers["attributionVisible"] and
        answers["retryAndReopenPassed"] and answers["missingCorruptFixturesPassed"] and
        answers["memoryPressureAccepted"] and
        answers["ssdEjectUnavailable"] and reconnect in {"ready", "ready after app restart"} and
        answers["m4SmokePassed"] and answers["catalogAndChatPassed"] and
        bool(answers["m4QueryCommand"]) and bool(answers["m4QueryResult"]) and
        cold_start_ms is not None and cold_start_ms <= 30_000
    )
    return answers


def main() -> int:
    if sys.platform != "darwin":
        raise AcceptanceError("This runner requires macOS.")
    if not 1 <= PORT <= 65535:
        raise AcceptanceError("MAP_TEST_PORT must be between 1 and 65535.")
    hardware = hardware_record()
    output = prepare_output()
    preflight = {"hardware": hardware, "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    try:
        details = verify_local_prerequisites(output)
        preflight.update(details)
        print("Detected target:", hardware["chip"], f"{hardware['memoryBytes'] / (1024**3):.1f} GiB",
              "macOS", hardware["macOS"])
        print("Evidence will be written to:", output)
        print("Interface snapshot:", json.dumps(details["networkBefore"], indent=2))
        preflight["networkConfirmed"] = confirm(
            "Have you disabled Wi-Fi, Ethernet, VPN, and cellular tethering? This script will not do it."
        )
        (output / "preflight.json").write_text(json.dumps(preflight, indent=2) + "\n")
        if not preflight["networkConfirmed"]:
            raise AcceptanceError("External networking must be disabled before the M1 acceptance run.")

        fixture_env = os.environ.copy()
        fixture_env.update({"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
                            "PYTHONNOUSERSITE": "1"})
        fixture_run = subprocess.run(
            [str(PYTHON), "-B", "-m", "unittest", "tests.test_map_viewer", "-v"],
            cwd=ROOT, env=fixture_env, capture_output=True, text=True, timeout=120,
        )
        (output / "map-fixture-tests.log").write_text(
            fixture_run.stdout + "\n" + fixture_run.stderr, encoding="utf-8"
        )
        preflight["mapFixtureTests"] = {"passed": fixture_run.returncode == 0,
                                        "command": "python -B -m unittest tests.test_map_viewer -v",
                                        "returnCode": fixture_run.returncode}
        preflight["m4Query"] = run_m4_query(output)
        (output / "preflight.json").write_text(json.dumps(preflight, indent=2) + "\n")

        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
                raise AcceptanceError(f"Port {PORT} is already in use; stop the identified local server and retry.")
        except OSError:
            pass

        log_file = (output / "server.log").open("w", encoding="utf-8")
        env = os.environ.copy()
        env.update({"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONNOUSERSITE": "1"})
        start_epoch_ms = round(time.time() * 1000)
        server_started = time.monotonic()
        server = subprocess.Popen(
            [str(PYTHON), "-m", "uvicorn", "offline_kit.web:app", "--host", "127.0.0.1",
             "--port", str(PORT)], cwd=ROOT, env=env, stdout=log_file, stderr=subprocess.STDOUT,
        )
        try:
            server_info = wait_for_server(server, output / "server.log", server_started)
            preflight["server"] = server_info
            harness_env = env.copy()
            harness_env.update({"MAP_TEST_LABEL": "m1-acceptance",
                                "MAP_TEST_HARDWARE": "Apple M1 / 8 GiB",
                                "MAP_TEST_NETWORK": "wifi-disabled",
                                "MAP_TEST_ORIGIN": ORIGIN,
                                "MAP_TEST_SERVER_STARTED_AT_MS": str(start_epoch_ms),
                                "MAP_TEST_OUTPUT": str(output),
                                "CHROME_PATH": str(CHROME)})
            result = subprocess.run([shutil.which("node") or "node", str(HARNESS)], cwd=ROOT,
                                    env=harness_env, capture_output=True, text=True, timeout=180)
            (output / "harness.stdout.json").write_text(result.stdout)
            (output / "harness.stderr.log").write_text(result.stderr)
        finally:
            stop_server(server)
            log_file.close()

        report_path = output / "browser.json"
        if report_path.exists():
            report = json.loads(report_path.read_text(encoding="utf-8"))
        else:
            report = {"passed": False, "error": "Browser harness did not produce browser.json"}
        report.update({"device": hardware, "commit": details["commit"],
                       "dirtyCheckout": details["dirtyCheckout"],
                       "mapManifestSha256": details["manifestSha256"],
                       "networkSnapshot": {"before": details["networkBefore"],
                                           "after": network_snapshot()},
                       "serverStartup": preflight.get("server")})
        (output / "browser.json").write_text(json.dumps(report, indent=2) + "\n")

        manual = manual_record(hardware, preflight, report.get("coldStartMs"),
                               preflight["mapFixtureTests"]["passed"])
        preflight["ssdAfterReconnect"] = wait_for_reconnected_volume()
        recovery = verify_reconnected_ssd(output)
        manual["ssdReconnectStatusApiReady"] = recovery["ready"]
        manual["ssdReconnectProbe"] = recovery
        manual["passed"] = bool(manual["passed"] and recovery["ready"])
        report["manualChecks"] = manual
        report["m1AcceptancePassed"] = bool(
            report.get("automatedPassed") and manual.get("passed") and
            manual.get("ssdReconnectStatusApiReady") and
            report.get("coldStartMs") is not None and report["coldStartMs"] <= 30_000 and
            report.get("networkMode") == "wifi-disabled"
        )
        report["passed"] = report["m1AcceptancePassed"]
        (output / "manual-checks.json").write_text(json.dumps(manual, indent=2) + "\n")
        (output / "browser.json").write_text(json.dumps(report, indent=2) + "\n")
        (output / "preflight.json").write_text(json.dumps(preflight, indent=2) + "\n")
        print(json.dumps({"passed": report["passed"], "coldStartMs": report.get("coldStartMs"),
                          "firstRenderMs": report.get("firstRenderMs"),
                          "swapGrowthBytes": report.get("swapGrowthBytes"),
                          "evidenceDirectory": str(output)}, indent=2))
        return 0 if report["passed"] else 1
    except (AcceptanceError, OSError, ValueError, subprocess.SubprocessError) as exc:
        preflight["error"] = str(exc)
        (output / "preflight.json").write_text(json.dumps(preflight, indent=2) + "\n")
        raise


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AcceptanceError as exc:
        sys.exit(f"MAP-01 M1 acceptance stopped: {exc}")
