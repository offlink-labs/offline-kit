"""Loopback-only music fixture server; all content is temporary generated audio."""
from pathlib import Path
import os
import sys
import tempfile
import uvicorn

repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo), str(repo / 'src'), str(repo / 'tests')]
from music_fixture import populate
from offline_kit.web import create_app

with tempfile.TemporaryDirectory(prefix='offkit-music-browser-') as temporary:
    root = Path(temporary)
    populate(root)
    dist = Path(os.environ.get('MUSIC_DIST', repo / 'frontend/dist'))
    app = create_app(root, dist, app_paths={}, login_password='fixture-only',
                     model_probe=lambda _: False, model_list_probe=lambda: [])
    uvicorn.run(app, host='127.0.0.1', port=int(os.environ.get('MUSIC_FIXTURE_PORT', '8031')), log_level='warning')
