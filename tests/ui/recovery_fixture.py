"""Interactive disposable M6 failures; never remove real models or unmount disks."""
from contextlib import closing, contextmanager
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time

import uvicorn

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'src'))
from offline_kit.web import create_app
from offline_kit.ui_memory import UIMemory, MemoryErrorSafe


class RecoveryFixture:
    """Only constructed inside owned temporary storage by recovery_fixture()."""

    def __init__(self, parent):
        self.root = parent / 'kit'
        self.hidden_root = parent / 'disconnected-kit'
        self.hidden_catalog = parent / 'catalog.saved'
        self.mode = 'ready'
        self.answers = 0
        for directory in ('index', 'config', 'knowledge'):
            (self.root / directory).mkdir(parents=True)
        self.source = 'knowledge/recovery-guide.txt'
        (self.root / self.source).write_text('The recovery cabinet contains seven blue notebooks.\n')
        self.source_digest = hashlib.sha256((self.root / self.source).read_bytes()).hexdigest()
        self.db = self.root / 'index/catalog.sqlite'
        with closing(sqlite3.connect(self.db)) as con:
            con.executescript('''
                CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,kind TEXT,
                    source_url TEXT,source_version TEXT,license TEXT,parse_status TEXT,
                    indexed_at REAL,source_id TEXT,duplicate_of INTEGER);
                CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);
                INSERT INTO files VALUES(1,'knowledge/recovery-guide.txt','Recovery guide',
                    'knowledge','https://example.invalid/recovery','Fixture edition','CC0 fixture',
                    'indexed',123,'recovery',NULL);
                INSERT INTO files_fts(rowid,name,path,body) VALUES(1,'Recovery guide',
                    'knowledge/recovery-guide.txt','recovery cabinet seven blue notebooks');
            ''')
            con.commit()
        (self.root / 'config/ai.json').write_text(json.dumps({'rag': {
            'ollama_host': '127.0.0.1:11434', 'default_model': 'fixture:1b'}}))
        (self.root / 'config/library-packs.json').write_text(json.dumps({
            'schema_version': 2, 'packs': [], 'sources': []}))
        UIMemory(self.root).update_runtime_preferences({'model': 'fixture:1b'})
        self.app = create_app(
            self.root, REPO / 'frontend/dist', login_password='fixture-only', app_paths={},
            launcher=lambda *_: None, revealer=lambda *_: None,
            job_runner=lambda *_: False,
            model_list_probe=lambda: [] if self.mode == 'missing-model' else ['fixture:1b'],
            answer_responder=self.answer)

    def answer(self, *_):
        # The model is simulated. Do not invent an answer when fixture sources are absent.
        if not self.db.is_file():
            raise MemoryErrorSafe('Fixture catalog unavailable; restore it in the fixture Terminal')
        self.answers += 1
        return ('The recovery cabinet contains seven blue notebooks.',
                [{'path': self.source, 'title': 'Recovery guide'}])

    def set_mode(self, mode):
        if mode not in ('ready', 'missing-model', 'missing-catalog', 'missing-ssd'):
            raise ValueError('Use missing-model, missing-catalog, missing-ssd, restore, status or quit')
        # Restore first, so scenarios cannot accidentally compound. Keep original inodes.
        if self.hidden_root.exists():
            if self.root.exists() or self.root.is_symlink():
                raise RuntimeError('Fixture root unexpectedly replaced; refusing to overwrite it')
            self.hidden_root.rename(self.root)
        if self.hidden_catalog.exists():
            if self.db.exists() or self.db.is_symlink():
                raise RuntimeError('Fixture catalog unexpectedly replaced; refusing to overwrite it')
            self.hidden_catalog.rename(self.db)
        if hashlib.sha256((self.root / self.source).read_bytes()).hexdigest() != self.source_digest:
            raise RuntimeError('Synthetic source changed during recovery test')
        self.mode = 'ready'
        if mode == 'missing-catalog':
            self.db.rename(self.hidden_catalog)
        elif mode == 'missing-ssd':
            self.root.rename(self.hidden_root)
        self.mode = mode


@contextmanager
def recovery_fixture():
    # No root option: all mutations and cleanup are confined to this fresh local directory.
    with tempfile.TemporaryDirectory(prefix='m6-recovery-') as temporary:
        yield RecoveryFixture(Path(temporary).resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8022)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('Use a port from 1024 through 65535')
    if not sys.stdin.isatty():
        # Piped commands are also supported for the automated CLI/browser checks.
        print('Reading fixture commands from standard input.', flush=True)
    with recovery_fixture() as fixture:
        server = uvicorn.Server(uvicorn.Config(fixture.app, host='127.0.0.1', port=args.port,
                                               log_level='warning'))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError(f'Fixture did not start; check whether port {args.port} is already in use')
                time.sleep(.05)
            print(f'READY http://127.0.0.1:{args.port}/ — synthetic recovery fixture', flush=True)
            print('Commands: missing-model | missing-catalog | missing-ssd | restore | status | quit', flush=True)
            print('After each command, reload Safari. Keep the real SSD connected.', flush=True)
            for line in sys.stdin:
                command = line.strip()
                if command == 'quit':
                    break
                try:
                    if command != 'status':
                        fixture.set_mode('ready' if command == 'restore' else command)
                    print(f'STATE {fixture.mode}; reload Safari', flush=True)
                except (ValueError, RuntimeError, OSError) as exc:
                    print(f'ERROR: {exc}', flush=True)
        except KeyboardInterrupt:
            pass
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            if thread.is_alive():
                raise RuntimeError('Fixture server has not stopped; do not eject yet')
    print('Fixture stopped; temporary data removed.', flush=True)


if __name__ == '__main__':
    main()
