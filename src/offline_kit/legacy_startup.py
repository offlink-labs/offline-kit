"""Read-only readiness checks for the original checkout-based browser launcher.

Native packaged workspaces use WorkspaceSetup. This service does not infer a
packaged identity, install software, start listeners, or initialize databases.
"""
import argparse
from contextlib import closing
import importlib
import json
from pathlib import Path
import sqlite3
import sys

from .paths import PathError, ReadPaths


class StartupError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def inspect_startup(root):
    try:
        paths = ReadPaths.checkout(Path(root))
        paths.check()
        index = paths.resolve('static_index')
        if not index.is_file() or not index.stat().st_size:
            raise StartupError('ui_missing', 'Compiled UI is missing. Restore the verified staged UI bundle before launching.')
        try:
            importlib.import_module('fastapi')
            importlib.import_module('uvicorn')
            with closing(sqlite3.connect(':memory:')) as database:
                database.execute('CREATE VIRTUAL TABLE probe USING fts5(content)')
        except (ImportError, OSError, sqlite3.Error):
            raise StartupError('runtime_unavailable', 'The local Python environment cannot load the UI tools. Restore the locked offline runtime and retry.') from None
        warnings = []
        if not paths.resolve('catalog').is_file():
            warnings.append({'code':'catalog_missing',
                             'message':'The search index is missing. Open Settings and rebuild the index.'})
        if not paths.resolve('models', 'ollama/manifests').is_dir():
            warnings.append({'code':'models_missing',
                             'message':'Local model files are missing. The library and recovery tools remain available; use the offline setup guide to restore chat.'})
        paths.check()
        return {'schema_version':1, 'mode':'legacy', 'status':'degraded' if warnings else 'ready',
                'automatic_download_bytes':0, 'warnings':warnings}
    except PathError as error:
        raise StartupError(error.code, 'The workspace could not be checked safely. Reconnect the selected drive and retry from its current folder.') from None
    except OSError:
        raise StartupError('workspace_unavailable', 'The workspace could not be read. Reconnect the selected drive and check its permissions.') from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--json', action='store_true', help='Print the structured readiness result')
    args = parser.parse_args()
    try:
        report = inspect_startup(args.root)
    except StartupError as error:
        print(f'OFFLINE-KIT UI [{error.code}]: {error}', file=sys.stderr)
        return 1
    for warning in report['warnings']:
        print(f'OFFLINE-KIT UI [{warning["code"]}]: {warning["message"]}', file=sys.stderr)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
