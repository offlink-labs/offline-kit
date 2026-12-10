"""Explicit estimates and cancellable custom map installs. No startup traffic."""
import json
import os
import shutil
import threading
import time
import uuid
from contextlib import ExitStack
from fastapi import HTTPException, Request

from .world import CREDIT, extract, plan
from .preview import HEADROOM
from ..map_packages import _open_safe_child, _SAFE_DIR_FLAGS


def save(manager, item, name, job, cancel):
    manager.root_guard()
    if shutil.disk_usage(manager.root).free < item['size']*2 + HEADROOM:
        raise ValueError('Not enough space for the original, installed copy and reserve.')
    key = 'area-' + uuid.uuid4().hex
    edition = item['src'].day.isoformat()
    with ExitStack() as stack:
        def own(fd):
            stack.callback(os.close, fd)
            return fd
        root = own(os.open(manager.root, _SAFE_DIR_FLAGS))
        device = os.fstat(root).st_dev
        maps = own(_open_safe_child(root, 'maps', device))
        imports = own(_open_safe_child(maps, 'imports', device, create=True))
        os.mkdir(key, 0o700, dir_fd=imports)
        folder = own(_open_safe_child(imports, key, device))
        os.mkdir('.partial', 0o700, dir_fd=folder)
        stage = own(_open_safe_child(folder, '.partial', device))
        def create(filename):
            fd = os.open(filename, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=stage)
            return os.fdopen(fd, 'w+b')
        try:
            job.update(state='Downloading')
            with create('region.pmtiles') as stream:
                digest = extract(item, stream, cancel.is_set, lambda n: job.update(done=n))
                os.fsync(stream.fileno())
            manifest = dict(id=key, name=name, edition=edition, source_snapshot_date=edition,
                            bounds=item['bounds'], min_zoom=0, max_zoom=item['zoom'],
                            bytes=item['size'], sha256=digest, license='ODbL 1.0 (OpenStreetMap)',
                            attribution=CREDIT, renderer_profile='protomaps',
                            build_recipe=f"Protomaps PMTiles v3 cutout {item['src'].url} {item['src'].etag}")
            with create('manifest.json') as stream:
                stream.write(json.dumps(manifest).encode())
                stream.flush()
                os.fsync(stream.fileno())
            manager.root_guard()
            if cancel.is_set():
                raise ValueError('Download cancelled.')
            job.update(state='Installing')
            os.rename('.partial', edition, src_dir_fd=folder, dst_dir_fd=folder)
        except Exception:
            for filename in ('manifest.json', 'region.pmtiles'):
                try:
                    os.unlink(filename, dir_fd=stage)
                except FileNotFoundError:
                    pass
            os.rmdir('.partial', dir_fd=folder)
            os.rmdir(key, dir_fd=imports)
            raise
    manager.install_import(key, edition, True, digest)
    job.update(state='Installed', region=key)


def register_world(app, manager, require_write):
    lock = threading.Lock()
    pending = {}
    job = {}
    cancel = threading.Event()

    @app.post('/api/maps/custom/estimate')
    def estimate(body: dict, request: Request):
        require_write(request)
        if body.get('consent') is not True:
            raise HTTPException(400, 'Confirm the online size check.')
        if not lock.acquire(False):
            raise HTTPException(409, 'Another size check is running.')
        try:
            manager.root_guard()
            item = plan(body.get('bounds'), body.get('zoom'))
            token = uuid.uuid4().hex
            pending.clear()
            pending[token] = (time.monotonic() + 900, item)
            return dict(token=token, bounds=item['bounds'], zoom=item['zoom'], count=item['count'],
                        edition=item['src'].day.isoformat(), transfer=item['transfer'],
                        required=item['size']*2+HEADROOM, free=shutil.disk_usage(manager.root).free)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except (OSError, KeyError, TypeError, IndexError) as exc:
            raise HTTPException(502, 'Could not read the Protomaps index. Check your connection and retry.') from exc
        finally:
            lock.release()

    def run(token, item, name):
        gate = manager.admission
        try:
            if gate and not gate.enter(token, cancel):
                raise ValueError('Download cancelled.')
            save(manager, item, name, job, cancel)
        except Exception as exc:
            detail = (str(exc) if isinstance(exc, ValueError) else
                      'Check the SSD and try Scan imports to install the saved copy.' if job['state']=='Installing'
                      else 'Transfer stopped. Check your connection and SSD, then check size again.')
            job.update(state='Stopped', error=detail)
        finally:
            if gate:
                gate.release(token)

    @app.post('/api/maps/custom/download', status_code=202)
    def download(body: dict, request: Request):
        require_write(request)
        name, token = body.get('name'), body.get('token')
        if (body.get('consent') is not True or not isinstance(token, str)
                or not isinstance(name, str) or not 1 <= len(name.strip()) <= 72 or not name.isprintable()):
            raise HTTPException(400, 'Name the area and confirm download and installation.')
        with lock:
            if job.get('state') in ('Queued', 'Downloading', 'Installing'):
                raise HTTPException(409, 'Finish the current area first.')
            if token not in pending or time.monotonic() > pending[token][0]:
                raise HTTPException(409, 'Check size again to refresh this estimate.')
            if manager.admission:
                manager.admission.reserve(token)
            _, item = pending.pop(token)
            cancel.clear()
            job.clear()
            job.update(token=token, name=name.strip(), state='Queued', done=0, total=item['transfer'])
            try:
                threading.Thread(target=run, args=(token, item, name.strip()), daemon=True).start()
            except RuntimeError:
                if manager.admission:
                    manager.admission.release(token)
                job.clear()
                raise
            return job.copy()

    @app.get('/api/maps/custom/status')
    def status():
        return job.copy()

    @app.post('/api/maps/custom/cancel')
    def stop(body: dict, request: Request):
        require_write(request)
        with lock:
            if body.get('token') != job.get('token') or job.get('state') not in ('Queued', 'Downloading'):
                raise HTTPException(409, 'No matching cancellable transfer.')
            cancel.set()
            return {'cancelling': True}
