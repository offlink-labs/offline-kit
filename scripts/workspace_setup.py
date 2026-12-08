"""One-request JSON-lines bridge for the native workspace setup interface."""
import json
from pathlib import Path
import sys

if not sys.flags.isolated or not sys.dont_write_bytecode:
    raise SystemExit('Workspace setup requires bundled Python with -I -B.')
resource_root = Path(__file__).resolve().parents[1]
expected_python = resource_root.parent / 'python'
if Path(sys.prefix).resolve() != expected_python or not Path(sys.executable).resolve().is_relative_to(expected_python):
    raise SystemExit('Workspace setup requires the adjacent bundled Python.')
sys.path[:0] = [str(resource_root / 'src'), str(resource_root)]
from offline_kit.workspace_setup import WorkspaceSetup, SetupError
from scripts.storage import StorageError


def emit(value):
    print(json.dumps(value), flush=True)


try:
    raw = sys.stdin.buffer.read(64 * 1024 + 1)
    if len(raw) > 64 * 1024:
        raise SetupError('invalid_request', 'The setup request is too large.')
    request = json.loads(raw)
    engine = WorkspaceSetup(resource_root, progress=lambda phase,message:
                            emit({'event':'progress', 'phase':phase, 'message':message}))
    emit({'ok':True, 'result':engine.dispatch(request)})
except SetupError as error:
    emit({'ok':False, 'error':{'code':error.code, 'message':str(error)}})
    raise SystemExit(1)
except (OSError, ValueError, KeyError, TypeError, StorageError):
    emit({'ok':False, 'error':{'code':'setup_unavailable',
          'message':'Setup could not safely access this workspace. Reconnect the drive and try again.'}})
    raise SystemExit(1)
