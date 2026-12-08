"""Serve only the pinned browser engine and reviewed English/Spanish model files."""
import hashlib
import io
import json
import os
import tarfile
from pathlib import Path

from fastapi import HTTPException, Response

from scripts.prepare_bergamot_runtime import ARCHIVE_SHA256, DEFAULT_ARCHIVE

ENGINE_FILES = {
    'translator.js', 'worker/translator-worker.js',
    'worker/bergamot-translator-worker.js', 'worker/bergamot-translator-worker.wasm',
}


def register_translation(app, root, identity, open_item):
    manifest = json.loads((Path(__file__).resolve().parents[2] / 'config/bergamot-assets.json').read_text())
    models = {entry['file']: entry for assets in manifest['pairs'].values() for entry in assets.values()}

    def verified(relative, digest, limit):
        with open_item(root, identity, relative, relative.split('/')[0], {'datasets', 'installers'}) as (fd, _, st):
            if st.st_size > limit:
                raise HTTPException(409, 'Translation file exceeds its size limit')
            with os.fdopen(os.dup(fd), 'rb') as stream:
                data = stream.read(limit + 1)
        if hashlib.sha256(data).hexdigest() != digest:
            raise HTTPException(409, 'Translation file failed its integrity check')
        return data

    def engine():
        return verified(DEFAULT_ARCHIVE, ARCHIVE_SHA256, 1852075)

    def model(name):
        return verified('datasets/translation/bergamot/' + name, models[name]['sha256'], 25_000_000)

    @app.get('/api/translation/status')
    def status():
        def available(read, *args):
            try:
                read(*args)
                return True
            except HTTPException as exc:
                if exc.status_code not in (404, 409):
                    raise
                return False
        installed = available(engine)
        return {'pairs': {pair: installed and all(available(model, entry['file']) for entry in assets.values())
                          for pair, assets in manifest['pairs'].items()}}

    @app.get('/api/translation/models/{name}')
    def model_file(name: str):
        if name not in models:
            raise HTTPException(404)
        return Response(model(name), media_type='application/octet-stream')

    @app.get('/api/translation/engine/{name:path}')
    def engine_file(name: str):
        if name not in ENGINE_FILES:
            raise HTTPException(404)
        with tarfile.open(fileobj=io.BytesIO(engine()), mode='r:gz') as archive:
            data = archive.extractfile('package/' + name).read()
        return Response(data, media_type='application/wasm' if name.endswith('.wasm') else 'text/javascript',
                        headers={'Content-Security-Policy': "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'"})
