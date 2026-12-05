"""Exercise a disposable MAP-04 Safari simulator session on loopback."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
from threading import Thread
import time
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('atlanta', type=Path)
    parser.add_argument('session', help='existing local Safari WebDriver simulator session ID')
    args = parser.parse_args()
    build = args.build.resolve()
    driver = 'http://127.0.0.1:4727/session/' + args.session
    package = next(p for p in json.loads((build / 'packages.json').read_text())
                   if p['id'] == 'atlanta-area-candidate')
    if hashlib.sha256(args.atlanta.read_bytes()).hexdigest() != package['sha256']:
        raise ValueError('Expected the pinned Atlanta evaluation archive.')

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            name = unquote(urlsplit(self.path).path)
            if name == '/':
                data = b'<title>MAP-04 private test</title><iframe style="width:100%;height:95vh" src="/viewer/index.html"></iframe>'
                mime = 'text/html'
            elif name == '/candidate':
                data, mime = args.atlanta.read_bytes(), 'application/octet-stream'
            elif name.startswith('/viewer/'):
                path = (build / name.removeprefix('/viewer/')).resolve()
                if not path.is_relative_to(build) or not path.is_file():
                    self.send_error(404)
                    return
                data = path.read_bytes()
                mime = mimetypes.guess_type(path)[0] or 'application/octet-stream'
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    def command(endpoint, payload):
        request = Request(driver + '/' + endpoint, data=json.dumps(payload).encode(),
                          headers={'Content-Type': 'application/json'})
        with urlopen(request, timeout=60) as response:
            return json.load(response)['value']

    def js(code):
        return command('execute/sync', {'script': code, 'args': []})

    def wait(code):
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            result = js(code)
            if result:
                return result
            time.sleep(.25)
        raise RuntimeError(js('return (frames[0] || window).document.body.innerText'))

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        origin = 'http://127.0.0.1:' + str(server.server_port)
        try:
            command('url', {'url': origin + '/'})
            wait('return frames[0].document.querySelector("#packs")?.length')
            js('frames[0].document.querySelector("#prepare").click()')
            wait('return !frames[0].document.querySelector("fieldset").disabled')
            # The unscoped fixture parent supplies the File normally chosen via Files.
            js("""fetch('/candidate').then(r => r.blob()).then(blob => {
                const w = frames[0], d = w.document, transfer = new w.DataTransfer();
                d.querySelector('select').value = 'Atlanta area';
                transfer.items.add(new w.File([blob], 'atlanta.pmtiles'));
                d.querySelector('input').files = transfer.files;
                d.querySelector('#save').click();
            })""")
            wait('return frames[0].document.querySelector("#status").textContent.includes("Saved and verified")')
            command('url', {'url': origin + '/viewer/index.html'})
            wait('return document.querySelector("#status")?.textContent.includes("Offline viewer available")')
        finally:
            server.shutdown()
    command('refresh', {})
    wait('return document.querySelector("#status")?.textContent.includes("Offline viewer available")')
    js("document.querySelector('select').value='Atlanta area';document.querySelector('#open').click()")
    wait('return document.querySelector("#status").textContent.includes("Atlanta area ready offline")')
    timing = command('execute/async', {'args': [], 'script': """
        const done = arguments[0];
        (async () => {
          const {openMap} = await import('./storage.js');
          const packs = await (await fetch('./packages.json')).json();
          const file = await openMap(packs.find(p => p.id === 'atlanta-area-candidate'));
          const times = [];
          for (let i=0; i<100; i++) {
            const start = Math.floor((file.size-1048576)*((i*37)%100)/99);
            const t = performance.now();
            if ((await file.slice(start,start+1048576).arrayBuffer()).byteLength !== 1048576)
              throw Error('Short read');
            times.push(performance.now()-t);
          }
          return {reads:times.length, p95Ms:times.sort((a,b)=>a-b)[94]};
        })().then(done, e => done({error:String(e)}));
    """})
    if timing.get('reads') != 100:
        raise RuntimeError(timing)
    print(json.dumps({'context': 'iOS Simulator Safari', 'origin': 'loopback',
                      'packageSha256': package['sha256'], 'workerSha256': hashlib.sha256(
                          (build / 'worker.js').read_bytes()).hexdigest(),
                      'checks': ['selected File saved and verified', 'top-level Safari offline reload',
                                 'Atlanta rendered after host shutdown'], 'rangeReads': timing}, indent=2))


if __name__ == '__main__':
    main()
