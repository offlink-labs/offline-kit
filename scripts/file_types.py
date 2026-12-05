"""Shared source/text formats for offline indexing and safe previews."""
import json
from pathlib import Path

_FORMATS = json.loads((Path(__file__).resolve().parents[1] / 'packages/contracts/category-formats.json').read_text())['categories']['Repos']
TEXT_EXTENSIONS = set(_FORMATS['extensions']) - {'.ipynb'}
TEXT_NAMES = set(_FORMATS['filenames'])


def private_file(name):
    name = name.lower()
    return (name in {'.env', '.netrc', '.npmrc', '.pypirc', '.git-credentials',
                     'id_rsa', 'id_ecdsa', 'id_ed25519', 'id_ed25519_sk', 'credentials.json',
                     'secrets.json', 'authorized_keys'}
            or name.startswith(('.env.', 'credentials.', 'secrets.'))
            or name.endswith(('.pem', '.key', '.p12', '.pfx', '.kdbx', '.sqlite', '.db')))


def private_directory(name):
    return name.lower() in {'.ssh', '.aws', '.gnupg', 'credentials', 'secrets'}
