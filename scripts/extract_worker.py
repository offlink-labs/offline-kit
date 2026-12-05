#!/usr/bin/env python3
"""Resource-limited parser process; accepts one inherited, read-only file descriptor."""
import json
import os
import resource
import sys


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
