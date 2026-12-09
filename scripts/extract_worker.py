#!/usr/bin/env python3
"""Resource-limited parser process; accepts one inherited, read-only file descriptor."""
import json
import os
import resource
import sys


def book_tags(path, filename, pdf_reader):
    import zipfile
    from xml.etree import ElementTree
    title, authors = '', []
    if filename.lower().endswith('.mobi'):
        from offline_kit.mobi_metadata import mobi_metadata
        with path.open('rb') as source:
            title, authors, _ = mobi_metadata(source)
    elif filename.lower().endswith('.pdf'):
        if pdf_reader:
            info = pdf_reader(path).metadata
            if info:
                title, authors = info.title, [info.author]
    else:
        with zipfile.ZipFile(path) as archive:
            def xml(member):
                info = archive.getinfo(member)
                if info.file_size > 512_000:
                    raise ValueError('Oversized EPUB metadata')
                return ElementTree.fromstring(archive.read(info))
            descriptor = xml('META-INF/container.xml').find('.//{*}rootfile')
            if descriptor is not None:
                metadata = xml(descriptor.attrib['full-path']).find('{*}metadata')
                if metadata is not None:
                    dc = '{http://purl.org/dc/elements/1.1/}'
                    title = metadata.findtext(dc + 'title')
                    authors = [v.text for v in metadata.findall(dc + 'creator')]
    return (str(title or '').strip()[:512],
            [a.strip()[:512] for a in authors if isinstance(a, str) and a.strip()][:64])


def main():
    # Linux enforces heap/address-space limits. macOS rejects these rlimits;
    # the parent monitors resident memory and terminates over-budget workers.
    memory = 512 * 1024 * 1024
    if sys.platform != 'darwin':
        resource.setrlimit(resource.RLIMIT_DATA, (memory, memory))
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (100 * 1024 * 1024, 100 * 1024 * 1024))
    import index
    from pathlib import Path
    fd, size, filename = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    if len(sys.argv) == 6 and sys.argv[5] == '--book-tags':
        try:
            result = book_tags(Path(f'/dev/fd/{fd}'), filename, index.PdfReader)
        except Exception:
            result = ('', [])
        print(json.dumps(result))
        return
    try:
        result = index._extract_text(Path(f'/dev/fd/{fd}'), size, filename, member=sys.argv[4] if len(sys.argv) > 4 else None)
    except MemoryError:
        result = ('', 'resource_limited', None, 'parser memory budget exceeded')
    except OSError:
        # Preserve scan-wide rollback for actual source/storage failures.
        sys.exit(74)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
