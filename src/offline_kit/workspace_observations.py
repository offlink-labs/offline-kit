"""Authenticated, session-local projection of the two bounded workspace checks."""
from datetime import datetime, timezone
import secrets

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from . import workspace_health as health


def _public(result):
    """Accept only exact probe states. Operator findings and arbitrary text never cross this boundary."""
    if (type(health.WORKSPACE_HEALTH_VERSION) is not int or
            health.WORKSPACE_HEALTH_VERSION != 1 or type(result) is not dict):
        raise ValueError
    capacity = result.get('capacity')
    if capacity is not None:
        if type(capacity) is not dict or set(capacity) != {'free_bytes', 'total_bytes'}:
            raise ValueError
        free, total = capacity['free_bytes'], capacity['total_bytes']
        if type(free) is not int or type(total) is not int or not 0 <= free <= total <= 2**53 - 1 or not total:
            raise ValueError
        capacity = dict(free_bytes=free, total_bytes=total)
    if type(result.get('read_only')) is not bool:
        raise ValueError
    for code, state in [('disconnected', 'disconnected'), ('workspace_changed', 'changed'),
                        ('unsupported', 'connected'), ('access_denied', 'connected'), ('interrupted_activation', 'connected')]:
        blocked = health.blocked_result(code, state)
        if result == blocked:
            return blocked
    catalog = result.get('catalog')
    if catalog not in ('available', 'missing', 'unsafe'):
        raise ValueError
    public = health.catalog_result(catalog, capacity, read_only=result['read_only'])
    if result != public:
        raise ValueError
    return public


def register_workspace_observations(app, root, identity, check_session):
    async def observe(request, scope):
        # No parameters, aliases, policy overrides, bodies or caller-chosen paths.
        path = '/api/workspace/' + scope
        if request.scope['query_string'] or request.scope.get('raw_path', path.encode()) != path.encode():
            raise HTTPException(400, 'Invalid workspace request')
        async for chunk in request.stream():
            if chunk:
                raise HTTPException(400, 'Invalid workspace request')
        try:
            result = await run_in_threadpool(health.inspect_workspace, root, identity, scope)
            public = _public(result)
        except (OSError, ValueError, TypeError, RuntimeError, KeyError):
            public = None
        check_session(request)
        if public is None:
            return JSONResponse({'code': 'workspace_check_unavailable'}, status_code=503)
        return dict(schema_version=1, request_id=secrets.token_hex(16), scope=scope,
                    observed_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), **public)

    @app.get('/api/workspace/status')
    async def workspace_status(request: Request):
        return await observe(request, 'status')

    @app.get('/api/workspace/verify')
    async def workspace_verify(request: Request):
        return await observe(request, 'verify')


def register_workspace_size(app, root, identity, mode, require_write, check_session):
    """The authenticated response stream owns the scan. No global job IDs or stored results."""
    import json
    import threading
    from starlette.responses import StreamingResponse
    from . import workspace_size

    class ScanResponse(StreamingResponse):
        async def stream_response(self, send):
            try:
                await super().stream_response(send)
            finally:
                # A disconnect while send() is suspended leaves the iterator
                # parked at yield. Release its descriptors and slot immediately.
                await self.body_iterator.aclose()

    active = threading.Lock()

    def line(value):
        return json.dumps(value, separators=(',', ':')) + '\n'

    @app.post('/api/workspace/size')
    async def calculate(request: Request):
        require_write(request)
        if request.scope['query_string'] or request.scope.get('raw_path') != b'/api/workspace/size':
            raise HTTPException(400, 'Invalid workspace request')
        async for chunk in request.stream():
            if chunk:
                raise HTTPException(400, 'Invalid workspace request')
        check_session(request)
        token = secrets.token_hex(16)

        async def stream():
            if not active.acquire(blocking=False):
                yield line({'error': 'busy'})
                return
            scan = workspace_size.measure(root, identity, mode)
            try:
                initial = _public(await run_in_threadpool(health.inspect_workspace, root, identity, 'status'))
                if initial['coverage'] == 'unavailable':
                    yield line({'error': 'invalidated'})
                    return
                check_session(request)
                yield line({'request_id': token, 'entries': 0})
                while True:
                    # Only one batch can be in flight. Starlette cancels this
                    # iterator on disconnect, including an explicit browser abort.
                    batch = await run_in_threadpool(next, scan)
                    check_session(request)
                    if type(batch) is not int:
                        break
                    yield line({'request_id': token, 'entries': batch})
                categories, partial = batch
                current = _public(await run_in_threadpool(health.inspect_workspace, root, identity, 'status'))
                check_session(request)
                if current['coverage'] == 'unavailable':
                    yield line({'error': 'invalidated'})
                    return
                if not any(categories.values()):
                    yield line({'error': 'unavailable'})
                    return
                if partial:
                    current['coverage'] = 'partial'
                    current['issues'].append(dict(code='partial', severity='warning', action='retry'))
                yield line(dict(schema_version=1, request_id=token, scope='size', categories=categories,
                                observed_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                                **current))
            except workspace_size.Limit:
                yield line({'error': 'limit'})
            except (HTTPException, OSError, RuntimeError, ValueError, TypeError, KeyError):
                yield line({'error': 'invalidated'})
            finally:
                try:
                    scan.close()
                finally:
                    active.release()

        return ScanResponse(stream(), media_type='application/x-ndjson',
                            headers={'Cache-Control': 'no-store'})
