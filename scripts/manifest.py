#!/usr/bin/env python3
"""Validation and migration for the OFFLINE-KIT content manifest.

The loader is deliberately pure: reading a v1 manifest produces an in-memory
v2 representation and never rewrites the user's registry.  ``migrate`` is the
explicit, reversible write path.
"""
import argparse
import json
import os
import sys
from pathlib import Path
import tempfile


# Keep the historical script API while sharing legacy parsing with the v3 loader.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from offline_kit.content_manifest_legacy import (  # noqa: E402
    SCHEMA_VERSION, ManifestError, migrate_v1, validate_v2, normalize, load_manifest,
)
from offline_kit.content_catalog import load_catalog, migrate_catalog, read_catalog_json  # noqa: E402


def write_migration(input_path, output_path, backup=False, target_version=2):
    """Write an explicit migration atomically, preserving existing output files."""
    input_path, output_path = Path(input_path), Path(output_path)
    data = read_catalog_json(input_path)
    if target_version not in (2, 3):
        raise ManifestError("Unsupported migration target")
    migrated = migrate_catalog(data) if target_version == 3 else normalize(data)
    if data.get("schema_version") == target_version:
        raise ManifestError(f"Manifest is already schema_version {target_version}")
    same = input_path.resolve() == output_path.resolve()
    if output_path.is_symlink():
        raise ManifestError("Refusing migration through a symlink output")
    if same and not backup:
        raise ManifestError("In-place migration requires --backup")
    if not same and output_path.exists():
        raise ManifestError("Refusing to overwrite existing output")
    if same:
        backup_path = input_path.with_suffix(input_path.suffix + f".v{data['schema_version']}.bak")
        with backup_path.open('xb') as saved:
            saved.write(input_path.read_bytes())
    output_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.' + output_path.name, dir=output_path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            stream.write(json.dumps(migrated, indent=2, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        if same:
            os.replace(temporary, output_path)
        else:
            # Atomic creation without overwriting a concurrently created output.
            os.link(temporary, output_path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return migrated


def main():
    parser = argparse.ArgumentParser(description="Validate or migrate OFFLINE-KIT content manifests")
    parser.add_argument("command", choices=["validate", "migrate"])
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--backup", action="store_true", help="required for in-place migration; preserves versioned backup")
    parser.add_argument("--target-version", type=int, choices=(2, 3), default=2, help="migration target (default: 2 for CLI compatibility)")
    args = parser.parse_args()
    try:
        if args.command == "validate":
            raw = read_catalog_json(args.input)
            if isinstance(raw, dict) and raw.get("schema_version") == 3:
                load_catalog(args.input)
            else:
                normalize(raw)
            print("VALID:", args.input)
            return 0
        raw = read_catalog_json(args.input)
        migrated = migrate_catalog(raw) if args.target_version == 3 else normalize(raw)
        if raw.get("schema_version") == args.target_version:
            raise ManifestError(f"Manifest is already schema_version {args.target_version}")
        if not args.output:
            print(json.dumps(migrated, indent=2, sort_keys=True))
            return 0
        write_migration(args.input, args.output, args.backup, args.target_version)
        print("MIGRATED:", args.input, "->", args.output)
        return 0
    except (OSError, json.JSONDecodeError, ManifestError) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
