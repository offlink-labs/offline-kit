"""Bridge direct checkout scripts and trusted packaged sessions to the resolver."""
from pathlib import Path
import sys

_CHECKOUT = Path(__file__).resolve().parents[1]

# Direct script invocation lacks both the src tree and the scripts namespace.
# Resolve imports from this checkout, never from a supplied workspace or bundle.
sys.path[:0] = [str(_CHECKOUT / 'src'), str(_CHECKOUT)]
try:
    from offline_kit.paths import PathError, Paths, ReadPaths, checkout_guard, writer_paths
    from offline_kit.runtime_context import RuntimeContext
    from scripts.storage import StorageError
finally:
    del sys.path[:2]


def session_paths(*, workspace=None, runtime_context=None):
    """Use one explicit selection without rebinding any caller's module globals."""
    if runtime_context is not None:
        if workspace is not None:
            raise ValueError('Conflicting workspace selections')
        return Paths.packaged(runtime_context)
    return Paths.legacy(_CHECKOUT, workspace=workspace)


def read_paths(root):
    """Inspect an existing legacy checkout selected by the calling consumer."""
    return ReadPaths.checkout(root)
