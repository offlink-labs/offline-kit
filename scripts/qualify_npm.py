"""Assemble the kit's pinned npm tree from exact upstream npm registry archives."""
import hashlib
import io
import json
import tarfile


def files(data, pin):
    if hashlib.sha256(data).hexdigest() != pin:
        raise ValueError("npm input archive checksum mismatch")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            parts = member.name.split("/")
            if (parts[0] != "package" or any(p in ("", ".", "..") for p in parts)
                    or "\\" in member.name or not (member.isfile() or member.isdir())):
                raise ValueError("Invalid entry in pinned npm input")
            if member.isfile():
                yield "/".join(parts[1:]), member.mode, archive.extractfile(member).read()


def assemble(root, base, record, read_component):
    pins = json.loads((root / "config/npm-toolchain-components.json").read_text())
    tree = {path: (mode, data) for path, mode, data in files(base, record["sha256_local"])}
    for pin in pins:
        prefix = pin["location"] + "/"
        tree = {p: value for p, value in tree.items() if not p.startswith(prefix)}
        members = list(files(read_component(pin), pin["sha256"]))
        for path, mode, raw in members:
            tree[prefix + path] = (mode, raw)
        metadata = json.loads(tree[prefix + "package.json"][1])
        if (metadata["name"], metadata["version"]) != (pin["name"], pin["version"]):
            raise ValueError("Unexpected npm component identity")

    # The base archive digest pins the exact pacote source this adapter replaces.
    path = "node_modules/pacote/lib/fetcher.js"
    mode, source = tree[path]
    start = source.index(b"  #extract (dest, tarball) {")
    end = source.index(b"  // always ensure", start)
    adapter = (root / "scripts/npm-toolchain/pacote-extract.js").read_bytes()
    tree[path] = (mode, source[:start] + adapter + b"\n" + source[end:])

    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w", format=tarfile.GNU_FORMAT) as archive:
        for path, (mode, raw) in sorted(tree.items()):
            entry = tarfile.TarInfo("package/" + path)
            entry.size = len(raw)
            entry.mode = 0o755 if mode & 0o111 else 0o644
            archive.addfile(entry, io.BytesIO(raw))
    return output.getvalue()
