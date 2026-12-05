#!/usr/bin/env python3
"""Offline completeness checks; live source reviews are recorded separately."""
import ast
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def supported_apps(root):
    tree = ast.parse((root / 'src/offline_kit/web.py').read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'DEFAULT_APP_PATHS' for t in node.targets):
            return {ast.literal_eval(k) for k in node.value.keys}
    raise ValueError('Supported app registry not found')


def validate(metadata, supported, manifests):
    errors = []
    apps = metadata.get('apps', {})
    for key in sorted(supported - apps.keys()):
        errors.append(f'{key}: missing metadata')
    def https(value):
        if not isinstance(value, str): return False
        u = urlsplit(value)
        return u.scheme == 'https' and bool(u.hostname) and not u.username and not u.password
    for key, app in apps.items():
        for field in ('name', 'description', 'license'):
            if not isinstance(app.get(field), str) or not app[field].strip():
                errors.append(f'{key}: missing {field}')
        for field in ('website_url', 'license_url'):
            if not https(app.get(field)): errors.append(f'{key}: invalid {field}')
        if app.get('distribution') == 'bundled_macos':
            if app.get('download_url') is not None: errors.append(f'{key}: bundled app has download')
        elif app.get('distribution') != 'download' or not https(app.get('download_url')):
            errors.append(f'{key}: download source required')
        review = app.get('source_review', {})
        try: date.fromisoformat(review.get('checked_on', ''))
        except (TypeError, ValueError): errors.append(f'{key}: source review date required')
        if review.get('status') not in ('verified', 'blocked') or not https(review.get('evidence_url')) or not review.get('note'):
            errors.append(f'{key}: source review evidence required')
    for manifest in manifests:
        for record in manifest.get('artifacts', []):
            key = record.get('app_id')
            if record.get('kind') == 'application_installer' and not key:
                errors.append(f"{record['id']}: app_id required")
            if key and key not in apps: errors.append(f"{record['id']}: unknown app_id")
    return errors


def main():
    metadata = json.loads((ROOT / 'config/app-metadata.json').read_text())
    manifests = [json.loads(p.read_text()) for p in (ROOT / 'config').glob('provisioning*.json')]
    errors = validate(metadata, supported_apps(ROOT), manifests)
    if errors: raise SystemExit('\n'.join(errors))
    print(f"Validated {len(metadata['apps'])} app metadata records and {len(manifests)} provisioning manifests")


if __name__ == '__main__': main()
