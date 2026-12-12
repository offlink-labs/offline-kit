#!/usr/bin/env python3
"""Curated content profiles around scripts/library.py. Standard library only.

Plans are intentionally approximate; install uses the existing downloader's
per-file size caps and checksum metadata. Network access only for install/update.
"""
import argparse
import json
import secrets
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest import load_manifest
from offline_kit.content_catalog import load_catalog
from offline_kit.paths import PathError, checkout_guard, writer_paths
from scripts.storage import StorageError, WorkspaceGuard
from offline_kit.content_plans import build_plan, legacy_view

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "config" / "library-packs.json"
PROFILES = {
    "starter": ["programming", "medical", "survival", "books-classics"],
    "travel": ["medical", "survival", "maps-us-georgia", "maps-us-new-york-city", "maps-uk-london", "maps-es-valencia", "maps-pt-lisbon"],
    "maps": ["maps-us-georgia", "maps-us-new-york-city", "maps-uk-london", "maps-es-valencia", "maps-pt-lisbon"],
}
DEFAULT_CAP_GB = 2.0

def _run_worker(paths, command, **kwargs):
    script = paths.resolve('scripts', 'library.py')
    command = [sys.executable, str(script), *command]
    version, token = paths.handoff()
    command.extend(['--expected-layout-version', str(version), '--expected-workspace-identity', token])
    result = subprocess.run(command, cwd=ROOT, check=False, **kwargs)
    paths.check()
    return result


def main():
    try:
        return _main()
    except (PathError, StorageError) as error:
        print('ERROR:', error, file=sys.stderr)
        return 1


def _main():
    parser = argparse.ArgumentParser(description="OFFLINE-KIT content pack manager")
    parser.add_argument("command", choices=["list", "plan", "install", "update", "verify", "status"])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--profile", default=None, help="starter, travel, maps")
    group.add_argument("--pack", default=None, help="one pack from config/library-packs.json")
    parser.add_argument("--max-gb", type=float, default=DEFAULT_CAP_GB,
                        help="transfer allowance based on per-file maximum sizes (default: 2 GB)")
    parser.add_argument("--enable-kiwix-download", action="store_true",
                        help="allow explicitly selected Kiwix ZIM downloads after review")
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--edition')
    parser.add_argument('--skip-optional', action='store_true')
    parser.add_argument('--plan-id')
    parser.add_argument('--save-plan', action='store_true')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    if args.command in ('install', 'update'):
        # The launcher can plan from a local checkout. Only the child writes,
        # and it always requires an independently validated mounted workspace.
        paths = writer_paths(ROOT, checkout_guard(ROOT))
    if args.plan_id:
        if args.command not in ('install', 'update'):
            parser.error('--plan-id is for install/update retries')
        command = ['download', '--plan-id', args.plan_id,
                   '--max-bytes', str(int(args.max_gb * 1_000_000_000))]
        if args.enable_kiwix_download: command.append('--enable-kiwix-download')
        return _run_worker(paths, command).returncode
    catalog = load_catalog(args.catalog or MANIFEST)
    if args.edition:
        if not args.pack: parser.error('--edition requires --pack')
    selection = [{'id':args.pack, **({'edition':args.edition} if args.edition else {})}] if args.pack else None
    manifest = legacy_view(catalog, selection)
    packs = {p["id"]: dict(p, files=[]) for p in manifest["packs"]}
    for source in manifest["sources"]:
        # Retain this command's established display/budget units while v2 uses
        # bytes as its canonical representation.
        packs[source["pack"]]["files"].append({
            "id": source["id"], "path": source["destination"],
            "max_mb": source["max_bytes"] / 1_000_000,
            "estimated_mb": source.get("estimated_bytes", source["max_bytes"]) / 1_000_000,
            "edition": source.get("edition") or source.get("version"),
            "notice": source.get("notice"),
        })
    if args.command == "list":
        for name, p in packs.items():
            files = p.get("files", [])
            print(f"{name:22} {len(files)} downloadable file(s) | {p['description']}")
            if p.get("manual_url"): print("   select manually:", p["manual_url"])
        print("\nProfiles:", ", ".join(PROFILES))
        return 0
    if args.pack:
        if args.pack not in packs: parser.error("Unknown pack: " + args.pack)
        chosen = [args.pack]
    else:
        profile = args.profile or "starter"
        if profile not in PROFILES: parser.error("Unknown profile: " + profile)
        chosen = PROFILES[profile]
    plan = build_plan(catalog, selection or [{'id':name} for name in chosen],
                      mode='update' if args.command=='update' else 'download',
                      cycle=secrets.token_hex(16) if args.command=='update' else '',
                      include_optional=not args.skip_optional)
    if args.json or args.save_plan:
        if args.command != 'plan': parser.error('--json/--save-plan require plan')
        if args.save_plan:
            from offline_kit.content_install import InstallStore
            store = InstallStore(ROOT, WorkspaceGuard(ROOT))
            with store.locked(): store.save_plan(plan)
        print(json.dumps(plan, indent=2) if args.json else 'Plan: ' + plan['id'])
        return 0
    selected_ids = {e['asset'].get('legacy',{}).get('source_id',e['key']) for e in plan['assets']}
    assets = [(name, f) for name in chosen for f in packs[name].get("files", []) if f['id'] in selected_ids]
    # Conservative estimate: first-run upper bound; existing files may be skipped.
    max_mb = plan['max_bytes'] / 1_000_000
    estimated_mb = sum(float(f.get("estimated_mb", f["max_mb"])) for _, f in assets)
    print(f"Selected: {', '.join(chosen)}")
    print(f"Approx. first-run transfer: {estimated_mb:,.0f} MB (maximum configured: {max_mb:,.0f} MB)")
    for name, f in assets:
        dst = ROOT / f["path"]
        extra = f" edition {f['edition']}" if f.get("edition") else ""
        print(f"  {'EXISTS' if dst.exists() else 'MISSING':7} {name}/{f['id']} -> {f['path']}{extra}")
        if f.get("notice"):
            print(f"    WARNING: {f['notice']}")
    for name in chosen:
        if packs[name].get("manual_url"):
            print(f"  MANUAL {name}: {packs[name]['manual_url']}")
    print(f"Plan: {plan['id']} · storage allowance {plan['storage_bytes'] / 1_000_000:,.0f} MB")
    if args.command == "plan": return 0
    if args.max_gb <= 0: parser.error("--max-gb must be positive")
    if args.command in ("install", "update") and max_mb > args.max_gb * 1000:
        print("Refusing: selected packs exceed maximum possible transfer budget.", file=sys.stderr)
        print("Choose --pack or explicitly raise --max-gb after reviewing the plan.", file=sys.stderr)
        return 2
    old_command = {"install": "download", "update": "update", "verify": "verify", "status": "status"}[args.command]
    command = [old_command]
    for name in chosen:
        command.extend(["--pack", name])
    if args.command in ("install", "update"):
        command.extend(["--max-bytes", str(int(args.max_gb * 1_000_000_000))])
        if args.enable_kiwix_download:
            command.append("--enable-kiwix-download")
    if args.catalog: command.extend(['--catalog', str(args.catalog)])
    if args.edition: command.extend(['--edition', args.edition])
    if args.command in ('install', 'update'):
        command.append('--plan-stdin')
        result = _run_worker(paths, command, input=json.dumps(plan), text=True)
    else:
        result = subprocess.run([sys.executable, str(ROOT / "scripts/library.py"), *command], cwd=ROOT, check=False)
    if result.returncode:
        print("Content operation failed; see detailed output above.", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
