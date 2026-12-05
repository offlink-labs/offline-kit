import path from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';

export async function startServer(repo, tmp, {regionalCatalog} = {}) {
  const program = `import os, socket, sys, uvicorn
from pathlib import Path
from offline_kit.web import create_app
options = {"static_dir": Path(os.environ.get("MAP05_STATIC_DIR", "frontend/dist"))}
if len(sys.argv) > 2:
    import json
    from functools import partial
    from unittest.mock import patch
    from offline_kit.map_search import register_map_search
    register_fixture = partial(register_map_search, regional_manifest=json.loads(Path(sys.argv[2]).read_text()))
    with patch("offline_kit.map_search.register_map_search", register_fixture):
        app = create_app(Path(sys.argv[1]), **options)
else:
    app = create_app(Path(sys.argv[1]), **options)
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    print(sock.getsockname()[1], flush=True)
    uvicorn.Server(uvicorn.Config(app, log_level="error")).run(sockets=[sock])`;
  const proc = spawn(process.env.MAP05_PYTHON || 'python3', ['-B', '-c', program, tmp, ...(regionalCatalog ? [regionalCatalog] : [])],
    {cwd: repo, env: {...process.env, PYTHONPATH: path.join(repo,'src')}, stdio:['ignore','pipe','inherit']});
  const done = once(proc, 'exit');
  try {
    const lines = createInterface({input:proc.stdout});
    const line = await Promise.race([once(lines,'line'), done.then(() => { throw Error('Server startup failed'); })]);
    lines.close();
    const origin = 'http://127.0.0.1:' + Number(line[0]);
    for (let i=0; i<60; i++) {
      try { if ((await fetch(origin+'/api/health')).ok) return {origin,proc,done}; } catch {}
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    throw Error('Server readiness timed out');
  } catch(error) {proc.kill('SIGTERM'); await done; throw error;}
}
