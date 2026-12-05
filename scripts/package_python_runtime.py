#!/usr/bin/env python3
"""Create a deterministic gzip tarball of a relocatable CPython runtime."""

from __future__ import annotations

import argparse
import gzip
import os
import pathlib
import tarfile
import tempfile


def _filter_member(member: tarfile.TarInfo) -> tarfile.TarInfo | None:
    path = pathlib.PurePosixPath(member.name)
    if "__pycache__" in path.parts or path.suffix == ".pyc":
        return None
    member.uid = member.gid = 0
    member.uname = member.gname = ""
    member.mtime = 0
    member.pax_headers = {}
    return member


def package(prefix: pathlib.Path, output: pathlib.Path, archive_name: str) -> None:
    prefix = prefix.resolve(strict=True)
    if not prefix.is_dir():
        raise ValueError(f"runtime prefix is not a directory: {prefix}")
    if not archive_name or pathlib.PurePosixPath(archive_name).name != archive_name:
        raise ValueError("archive name must be one path component")

    output.parent.mkdir(parents=True, exist_ok=True)
    if output.resolve().is_relative_to(prefix):
        raise ValueError("output archive must be outside the runtime prefix")
    with tempfile.NamedTemporaryFile(dir=output.parent, prefix=output.name + ".", delete=False) as raw:
        temporary = pathlib.Path(raw.name)
        try:
            with gzip.GzipFile(
                filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9
            ) as compressed:
                with tarfile.open(
                    fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT
                ) as archive:
                    def validate_link(member: tarfile.TarInfo) -> None:
                        if member.islnk():
                            raise ValueError(f"hard links are not supported: {member.name}")
                        if not member.issym():
                            return
                        link = pathlib.Path(member.linkname)
                        if link.is_absolute():
                            raise ValueError(f"absolute link in runtime: {member.name}")
                        relative = pathlib.Path(*pathlib.PurePosixPath(member.name).parts[1:])
                        resolved = (prefix / relative.parent / link).resolve()
                        if not resolved.is_relative_to(prefix):
                            raise ValueError(f"link escapes runtime prefix: {member.name}")

                    def checked_filter(member: tarfile.TarInfo) -> tarfile.TarInfo | None:
                        validate_link(member)
                        return _filter_member(member)

                    archive.add(prefix, arcname=archive_name, filter=checked_filter)
            raw.flush()
            os.fsync(raw.fileno())
            os.replace(temporary, output)
        finally:
            temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=pathlib.Path, help="runtime prefix directory")
    parser.add_argument("output", type=pathlib.Path, help="output .tar.gz path")
    parser.add_argument("--name", required=True, help="top-level archive directory")
    args = parser.parse_args()
    package(args.prefix, args.output, args.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
