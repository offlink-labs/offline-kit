"""Keep application internals and map rendering assets out of user content views."""
from pathlib import PurePosixPath


def visible_catalog_path(path: str) -> bool:
    parts = PurePosixPath(path).parts
    if not parts:
        return False
    lowered = tuple(part.casefold() for part in parts)
    if lowered[:3] == ('knowledge', 'docs', 'offline-kit-sample') and len(lowered) == 4:
        return lowered[3] in {'how-it-works.md', 'packing-list.md', 'welcome.md'}
    if lowered[-1].endswith('.pbf') and 'fonts' in lowered[:-1]:
        return False
    if any(part == 'offline-lab' or part.startswith(('offline-kit', 'offlink-studio-offline-kit'))
           for part in lowered[1:-1]):
        return False
    if lowered[-1].startswith('offlink-') and 'verification' in lowered[-1]:
        return False
    return True
