#!/usr/bin/env python3
"""Collect read-only MAP-05 host, package and API evidence for an M1 run.

This is an evidence collector, not an acceptance certificate. It does not
change network settings, install indexes, or mutate the supplied root.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "docs/evidence/maps/map05/accuracy-candidate.json"
MANIFESTS = (REPO / "config/map-gazetteer.json", REPO / "config/map-places.json")


def command(args: list[str], timeout: int = 15) -> dict:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                                check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "error": type(exc).__name__}
    return {"available": result.returncode == 0, "value": result.stdout.strip() if result.returncode == 0 else None}


def hardware() -> dict:
    chip = command(["sysctl", "-n", "machdep.cpu.brand_string"])
    memory = command(["sysctl", "-n", "hw.memsize"])
    os_version = command(["sw_vers", "-productVersion"])
    model = command(["sysctl", "-n", "hw.model"])
    try:
        memory_bytes = int(memory.get("value") or 0)
    except ValueError:
        memory_bytes = 0
    if not chip.get("value") or not memory_bytes:
        details = command(["system_profiler", "SPHardwareDataType", "-json"], timeout=30)
        if details.get("value"):
            try:
                overview = json.loads(details["value"])["SPHardwareDataType"][0]
                chip["value"] = overview.get("chip_type")
                memory_bytes = round(float(overview.get("physical_memory", "0 GB").split()[0]) * 1_000_000_000)
                model["value"] = overview.get("machine_model")
            except (ValueError, KeyError, IndexError, TypeError):
                pass
    return {"chip": chip.get("value"), "memory_bytes": memory_bytes,
            "model": model.get("value"), "macos": os_version.get("value"),
            "target_8gb_m1": chip.get("value") == "Apple M1" and
            7_500_000_000 <= memory_bytes <= 8_700_000_000}


def network_snapshot() -> dict:
    ports = command(["networksetup", "-listallhardwareports"])
    wifi_devices = []
    current = None
    for line in (ports.get("value") or "").splitlines():
        if line.startswith("Hardware Port:"):
            current = line.split(":", 1)[1].strip().lower()
        elif line.startswith("Device:") and current in {"wi-fi", "wifi", "airport"}:
            wifi_devices.append(line.split(":", 1)[1].strip())
    wifi = {device: command(["networksetup", "-getairportpower", device]).get("value")
            for device in wifi_devices}
    routes = {family: command(args).get("value") for family, args in {
        "ipv4": ["route", "-n", "get", "default"],
        "ipv6": ["route", "-n", "get", "-inet6", "default"],
    }.items()}
    return {"wifi_power": wifi, "default_route_present": {
        family: value is not None for family, value in routes.items()},
            "interfaces": command(["ifconfig", "-l"]).get("value"),
            "memory_pressure": command(["memory_pressure", "-Q"]).get("value"),
            "swap_usage": command(["sysctl", "-n", "vm.swapusage"]).get("value"),
            "vm_stat": command(["vm_stat"]).get("value"),
            "offline_verified": False,
            "note": "Snapshot only; inspect active adapters and physically disconnect external networks."}


def volume(root: Path) -> dict:
    try:
        raw = subprocess.check_output(["diskutil", "info", "-plist", str(root)],
                                      stderr=subprocess.DEVNULL, timeout=15)
        info = plistlib.loads(raw)
        mount = info.get("MountPoint")
        return {"mount_point": mount, "volume_uuid": info.get("VolumeUUID") or info.get("APFSVolumeUUID"),
                "root_device": root.stat().st_dev,
                "root_on_reported_volume": bool(mount) and root.is_relative_to(Path(mount))}
    except (OSError, subprocess.SubprocessError, ValueError, plistlib.InvalidFileException) as exc:
        return {"error": type(exc).__name__, "root_on_reported_volume": False}


def digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_record(root: Path, item: dict) -> dict:
    relative = Path(item["path"])
    if relative.is_absolute() or ".." in relative.parts or not str(relative).startswith("maps/packages/"):
        raise ValueError("Unconfined search package path in trusted manifest")
    path = root / relative
    record = {"id": item.get("region", "global"), "relative_path": str(relative),
              "expected_bytes": item["bytes"], "expected_sha256": item["sha256"],
              "license": item.get("license"), "edition": item.get("edition"),
              "source_snapshot_date": item.get("source_snapshot_date")}
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent != root and parent.is_relative_to(root)):
        return {**record, "state": "unsafe_symlink"}
    if not path.is_file():
        return {**record, "state": "missing"}
    size = path.stat().st_size
    # Reject unexpected giant files before hashing them.
    if size != item["bytes"]:
        return {**record, "state": "size_mismatch", "actual_bytes": size}
    actual_hash = digest_file(path)
    return {**record, "state": "verified" if actual_hash == item["sha256"] else "hash_mismatch",
            "actual_bytes": size, "actual_sha256": actual_hash}


def collect(root: Path, *, run_api: bool) -> dict:
    global_item = json.loads(MANIFESTS[0].read_text())
    regional_manifest = json.loads(MANIFESTS[1].read_text())
    regional_items = [item for item in regional_manifest["packages"] if item.get("bundled_fixture")]
    fixture = json.loads(FIXTURE.read_text())
    report = {"kind": "MAP-05 M1 evidence inputs", "collected_at_utc": datetime.now(timezone.utc).isoformat(),
              "checkout": str(REPO), "root": str(root), "hardware": hardware(),
              "network": network_snapshot(), "volume": volume(root),
              "fixture": {"status": fixture.get("status"), "sha256": digest_file(FIXTURE),
                          "global_cases": len(fixture["global"]), "regional_cases": len(fixture["regional"])},
              "manifest_sha256": {path.name: digest_file(path) for path in MANIFESTS},
              "packages": [package_record(root, item) for item in [global_item, *regional_items]],
              "reviewed_updates": [package_record(root, item) for item in regional_manifest.get("updates", []) if item.get("bundled_fixture")],
              "budgets": {"global_index_bytes": 25 * 1024 * 1024, "regional_index_bytes": 100 * 1024 * 1024,
                          "global_warm_p95_ms": 200, "regional_warm_p95_ms": 250,
                          "global_peak_rss_delta_bytes": 64 * 1024 * 1024,
                          "regional_peak_rss_delta_bytes": 96 * 1024 * 1024},
              "unmeasured": ["browser external requests and DNS", "keyboard accessibility",
                             "search-only peak RSS", "physical mount loss", "independent fixture review"],
              "manual_gate_record": {"fixture_independently_reviewed": None,
                                     "physical_network_disconnected": None,
                                     "system_dns_trace_path": None,
                                     "physical_mount_loss_result": None,
                                     "search_peak_rss_delta_bytes": None,
                                     "reviewer_notes": None}}
    git = command(["git", "-C", str(REPO), "rev-parse", "HEAD"])
    report["commit"] = git.get("value")
    report["dirty_checkout"] = bool(command(["git", "-C", str(REPO), "status", "--porcelain"]).get("value"))
    if run_api:
        if not report["hardware"]["target_8gb_m1"]:
            report["api_evaluator"] = {"blocked_reason": "API collection requires the target 8 GB M1"}
            return report
        if any(item["state"] != "verified" for item in report["packages"] + report["reviewed_updates"]):
            report["api_evaluator"] = {"blocked_reason": "Install the global index and Atlanta demo v1, then update to v2"}
            return report
        with tempfile.TemporaryDirectory(prefix="map05-eval-") as temp:
            detail = Path(temp) / "api.json"
            result = subprocess.run([sys.executable, str(REPO / "scripts/evaluate_map05_fixture.py"),
                                     "--root", str(root), "--fixture", str(FIXTURE),
                                     "--output", str(detail)],
                                    cwd=REPO, capture_output=True, text=True, timeout=180,
                                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"})
            report["api_evaluator"] = {"exit_code": result.returncode,
                                       "summary": result.stdout.strip()[:2000],
                                       "error": result.stderr.strip()[:2000],
                                       "detail": json.loads(detail.read_text()) if detail.is_file() else None}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Mounted SSD checkout containing verified indexes")
    parser.add_argument("--output", type=Path, required=True, help="New JSON report path outside the source root")
    parser.add_argument("--inventory-only", action="store_true", help="Collect host and package inventory without API queries")
    args = parser.parse_args()
    root = args.root.absolute()
    output = args.output.absolute()
    if not root.is_dir() or root.is_symlink():
        parser.error("--root must be an existing non-symlink directory")
    if output.is_relative_to(root) or output.exists() or output.is_symlink() or not output.parent.is_dir():
        parser.error("--output must be a new path in an existing directory outside --root")
    try:
        report = collect(root, run_api=not args.inventory_only)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"MAP-05 collection failed: {exc}\n")
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps({"output": str(output), "target_8gb_m1": report["hardware"]["target_8gb_m1"],
                      "verified_packages": [item["id"] for item in report["packages"] if item["state"] == "verified"]}))
    return 0 if args.inventory_only or report["api_evaluator"].get("exit_code") == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
