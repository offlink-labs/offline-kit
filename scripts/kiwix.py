#!/usr/bin/env python3
"""Safely inspect or open a locally stored Kiwix ZIM with the native reader.

This command is deliberately local-only. It never downloads a ZIM or invokes
Kiwix with a network URL.
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest import load_manifest


ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "config" / "library-packs.json"
DEFAULT_SOURCE = "wiktionary-en-simple-nopic-2026-10"
APP_PATHS = (Path("/Applications/Kiwix.app"), Path("/Applications/Kiwix Desktop.app"))


def source_by_id(source_id):
    for source in load_manifest(MANIFEST)["sources"]:
        if source["id"] == source_id and source["connector"] == "kiwix_zim":
            return source
    raise ValueError(f"Unknown Kiwix source: {source_id}")


def local_zim(source):
    root = ROOT.resolve()
    path = (ROOT / source["destination"]).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError("Kiwix destination escapes the workspace") from exc
    if path.suffix.lower() != ".zim":
        raise ValueError("Kiwix source must have a .zim destination")
    return path


def installed_app():
    user_paths = tuple(Path.home() / 'Applications' / path.name for path in APP_PATHS)
    return next((path for path in (*user_paths, *APP_PATHS) if path.is_dir()), None)


def status(source_id):
    source = source_by_id(source_id)
    zim, app = local_zim(source), installed_app()
    print("SOURCE:", source["id"])
    print("EDITION:", source["edition"])
    print("LICENSE:", source["license"])
    print("ZIM:", zim)
    print("ZIM STATUS:", f"present ({zim.stat().st_size / 1_000_000:.1f} MB)" if zim.is_file() else "missing")
    print("KIWIX READER:", str(app) if app else "not found in ~/Applications or /Applications")
    return 0 if zim.is_file() and app else 1


def open_zim(source_id):
    source = source_by_id(source_id)
    zim, app = local_zim(source), installed_app()
    if not zim.is_file():
        raise RuntimeError(f"ZIM is missing: {zim}")
    if not app:
        raise RuntimeError("Kiwix reader is not installed in ~/Applications or /Applications")
    subprocess.run(["open", "-a", str(app), str(zim)], check=True)
    print("OPENED:", zim)
    return 0


def main():
    parser = argparse.ArgumentParser(description="Inspect or open local Kiwix ZIM archives")
    parser.add_argument("command", choices=("status", "open"))
    parser.add_argument("--source", default=DEFAULT_SOURCE)
    args = parser.parse_args()
    try:
        return status(args.source) if args.command == "status" else open_zim(args.source)
    except (OSError, ValueError, RuntimeError) as error:
        print("ERROR:", error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
