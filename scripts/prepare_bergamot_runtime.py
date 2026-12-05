#!/usr/bin/env python3
"""Verify and unpack the staged Bergamot npm archive with its tiny worker shim."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE_SHA256 = "9011be93222d839d7448ffdf00549d53ce8f541fd782ffc79779d1756397c41f"
SHIM_SHA256 = "dbf8353f77358bc12169b7bb7301e1978d5b503e002ee927229a8993672818fc"
DEFAULT_ARCHIVE = "installers/staged/browsermt-bergamot-translator-0.4.9.tgz"
DEFAULT_DESTINATION = "runtime/bergamot/package"


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def confined(path):
    resolved = path.resolve()
    if ROOT.resolve() not in resolved.parents:
        raise ValueError("Configured path escapes the repository/SSD root")
    return resolved


def prepare(archive, destination):
    archive = confined(archive)
    destination = confined(destination)
    if not archive.is_file() or digest(archive) != ARCHIVE_SHA256:
        raise ValueError("Staged Bergamot npm archive is missing or its SHA-256 does not match")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bergamot-package-", dir=destination.parent) as temp:
        staging = Path(temp)
        with tarfile.open(archive, "r:gz") as package:
            members = package.getmembers()
            for member in members:
                path = PurePosixPath(member.name)
                if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != "package":
                    raise ValueError(f"Unsafe path in npm package: {member.name}")
                if not (member.isfile() or member.isdir()):
                    raise ValueError(f"Unexpected link or special file in npm package: {member.name}")
            package.extractall(staging, members=members, filter="data")
        package_dir = staging / "package"
        worker_manifest = package_dir / "worker" / "package.json"
        worker_manifest.parent.mkdir(parents=True, exist_ok=True)
        worker_manifest.write_text('{"type":"commonjs"}\n', encoding="utf-8")
        if digest(worker_manifest) != SHIM_SHA256:
            raise ValueError("Worker CommonJS shim differs from the reviewed patch")
        metadata = json.loads((package_dir / "package.json").read_text(encoding="utf-8"))
        if metadata.get("name") != "@browsermt/bergamot-translator" or metadata.get("version") != "0.4.9":
            raise ValueError("Unexpected package identity or version")
        old = destination.with_name(destination.name + ".previous")
        if old.exists():
            shutil.rmtree(old)
        if destination.exists():
            destination.rename(old)
        package_dir.rename(destination)
        if old.exists():
            shutil.rmtree(old)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", default=DEFAULT_ARCHIVE, help="SSD-relative, pre-staged npm archive")
    parser.add_argument("--destination", default=DEFAULT_DESTINATION, help="SSD-relative runtime directory")
    args = parser.parse_args()
    try:
        output = prepare(ROOT / args.archive, ROOT / args.destination)
    except (OSError, ValueError, tarfile.TarError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(f"Prepared verified Bergamot 0.4.9 package at {output.relative_to(ROOT)}")
    print(f"Applied worker shim SHA-256 {SHIM_SHA256}")


if __name__ == "__main__":
    main()
