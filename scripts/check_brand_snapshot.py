"""Check bundled primitive provenance and approved semantic mappings without network."""
from pathlib import Path
import hashlib
import json
import re

root = Path(__file__).resolve().parents[1]
brand = root / 'packages/ui/brand'
raw = (brand / 'offlink-v0.3.json').read_bytes()
manifest = json.loads((brand / 'manifest.json').read_text())
assert hashlib.sha256(raw).hexdigest() == manifest['sha256'], 'Snapshot checksum changed'
tokens = json.loads(raw)
css = (root / 'packages/ui/src/offlink-tokens.css').read_text()
light = css.split(':root[data-brand="offlink"] {', 1)[1].split('}', 1)[0]
for role, primitive in {
    'accent-fill': 'highlighterYellow', 'on-accent': 'black',
    'signature-background': 'black', 'signature-text': 'white',
    'signature-accent': 'lime', 'signature-on-accent': 'black',
    'selected': 'lime', 'selected-text': 'black', 'tint': 'paleGreen', 'on-tint': 'black',
}.items():
    actual = re.search(r'--ui-' + role + r':([^;]+);', light).group(1).strip()
    assert actual.lower() == tokens['color']['brand'][primitive]['$value'].lower(), role
assert manifest['commit'] in css, 'CSS source pin mismatch'
print('PASS: primitive snapshot checksum, source pin and 10 brand role mappings')
