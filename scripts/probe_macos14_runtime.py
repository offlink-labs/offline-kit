"""Run with the candidate Python under a macOS deny-network sandbox.

This probe deliberately requires network denial, not just network availability
being absent. It never imports code from the working Offline Kit workspace.
"""
import asyncio
import bz2
import ctypes
import errno
import hashlib
import importlib.metadata
import json
from pathlib import Path
import socket
import sqlite3
import ssl
import sys
import xml.parsers.expat
import zlib

import duckdb
import fastapi
import pydantic_core
import uvicorn


def main():
    root = Path(sys.prefix).resolve()
    assert sys.flags.isolated and sys.dont_write_bytecode
    for module in (duckdb, fastapi, pydantic_core, uvicorn):
        assert Path(module.__file__).resolve().is_relative_to(root)
    for module in (bz2, zlib):
        assert module.decompress(module.compress(b'blue travel pouch')) == b'blue travel pouch'
    xml.parsers.expat.ParserCreate().Parse('<sample>offline</sample>', True)
    assert hashlib.sha256(b'abc').hexdigest() == 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'
    assert len(hashlib.pbkdf2_hmac('sha256', b'password', b'salt', 10)) == 32
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE VIRTUAL TABLE docs USING fts5(body)')
        db.execute('INSERT INTO docs VALUES (?)', ('blue travel pouch',))
        assert db.execute("SELECT body FROM docs WHERE docs MATCH 'pouch'").fetchone()[0] == 'blue travel pouch'
    db = duckdb.connect(':memory:')
    assert db.execute('select 6 * 7').fetchone()[0] == 42
    db.close()
    context = ssl.create_default_context()
    trust_count = len(context.get_ca_certs())
    assert trust_count > 0, 'No default CA trust anchors'
    with socket.socket() as sock:
        sock.settimeout(1)
        try:
            result = sock.connect_ex(('127.0.0.1', 9))
        except PermissionError as error:
            result = error.errno
        assert result in (errno.EPERM, errno.EACCES), 'Network-denial policy was not enforced'
    app = fastapi.FastAPI()

    @app.get('/sample')
    def sample():
        return {'title': 'Offline sample', 'ready': True}

    async def asgi_check():
        messages = []
        async def receive():
            return {'type':'http.request', 'body':b'', 'more_body':False}
        async def send(message):
            messages.append(message)
        await app({'type':'http', 'asgi':{'version':'3.0'}, 'http_version':'1.1',
                   'method':'GET', 'scheme':'http', 'path':'/sample', 'raw_path':b'/sample',
                   'query_string':b'', 'root_path':'', 'headers':[],
                   'server':('127.0.0.1',0), 'client':('127.0.0.1',1)}, receive, send)
        assert messages[0]['status'] == 200
        assert json.loads(b''.join(m.get('body', b'') for m in messages))['ready'] is True
    asyncio.run(asgi_check())
    dyld = ctypes.CDLL(None)
    dyld._dyld_image_count.restype = ctypes.c_uint32
    dyld._dyld_get_image_name.argtypes = [ctypes.c_uint32]
    dyld._dyld_get_image_name.restype = ctypes.c_char_p
    external = []
    for index in range(dyld._dyld_image_count()):
        name = dyld._dyld_get_image_name(index).decode()
        if not Path(name).resolve().is_relative_to(root) and not name.startswith(('/usr/lib/', '/System/Library/')):
            external.append(Path(name).name)
    assert not external, 'Loaded native libraries outside the bundle'
    print(json.dumps({'passed':True, 'python':sys.version.split()[0], 'openssl':ssl.OPENSSL_VERSION,
                      'sqlite':sqlite3.sqlite_version, 'network_denial_enforced':True,
                      'external_native_images':external, 'system_ca_count':trust_count,
                      'fts5':True, 'asgi':True, 'compression':True, 'xml':True, 'duckdb':True,
                      'packages':{d.metadata['Name']:d.version for d in importlib.metadata.distributions()}}))


if __name__ == '__main__':
    main()
