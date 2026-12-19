"""Build the prepared setup-online kit from a clean release checkout.

Run python3 scripts/package_setup_bundle.py OUTPUT.tar.gz with the same
reviewed build tools and dependency cache used by make ui-build.
"""
import argparse
import ast
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

import build_ui
import package_ui_bundle
import prepare_map_overview

ROOT = Path(__file__).resolve().parents[1]
INPUTS = (
    'bootstrap.sh', 'Makefile', 'GETTING_STARTED.md', 'TECHNICAL_GUIDE.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md',
    'docs/onboarding', 'docs/RECOVERY.md', 'docs/OFFLINE_REBUILD.md', 'docs/troubleshooting.md',
    'docs/releases/v0.1.0-alpha.4.md', 'docs/releases/v0.1.0-alpha.5.md',
    'docs/releases/v0.1.0-alpha.6-rc.1.md', 'docs/releases/v0.1.0-alpha.6-rc.2.md', 'docs/knowledge/knowledge-index.md',
    'docs/privacy.md', 'docs/UI_PRIVACY_AND_RETENTION.md', 'docs/ui/LOCAL_DIAGNOSTICS.md',
    'resources/maps/DATA_NOTICE.md',
    'scripts', 'src', 'templates', 'config', 'schemas', 'packages/contracts', 'resources/sample-library',
    'frontend', 'packages/ui', 'docs/product/fixtures/alpha/catalog.json',
    'docs/site', 'docs/manual/reference-files.txt', 'docs/M7_PORTABILITY_RECOVERY.md',
    'tests/ui/check_packaged_manual.py', *build_ui.BOUND_INPUTS,
    'docs/COMMAND_LINE_TOOLS.md', 'docs/OLLAMA_OFFLINE_SETUP.md', 'docs/CONTENT.md',
    'knowledge/ADD_YOUR_FIRST_FILE.md', 'knowledge/DOWNLOAD_YOUR_FIRST_CONTENT_PACK.md',
    'docs/maps/CUSTOM_AREAS.md', 'docs/ai/local-chat.md', 'docs/ai/models.md', 'docs/knowledge/search.md', 'knowledge/START_HERE.md',
)
REQUIRED = {'src/offline_kit/search_navigation.py', 'knowledge/START_HERE.md',
            'bootstrap.sh', 'scripts/serve_ui_offline.sh', 'scripts/onboarding_storage.sh', 'scripts/relocate_venv.py',
            'docs/onboarding/TROUBLESHOOTING.md', 'docs/onboarding/STORAGE_COMPATIBILITY.md',
            'frontend/dist/index.html'}


def handbook_inputs(root):
    """Use the handbook's maintained destinations and attachments as build inputs."""
    tree = ast.parse((root / 'docs/site/prepare.py').read_text())
    pages = next(ast.literal_eval(node.value) for node in tree.body
                 if isinstance(node, ast.Assign) and any(
                     isinstance(target, ast.Name) and target.id == 'PAGES' for target in node.targets))
    names = set(pages) | set((root / 'docs/manual/reference-files.txt').read_text().splitlines())
    names.add('docs/manual/required-attachments.json')
    for name in names:
        path = root / name
        if (not name or Path(name).is_absolute() or '..' in Path(name).parts
                or path.resolve() != path or not path.is_file()):
            raise ValueError('Missing or unsafe handbook input: ' + name)
    return names


def overview_assets(root):
    """Require the pinned offline overview, even though map binaries are Git-ignored."""
    config = json.loads((root / 'config/map-viewer.json').read_text())
    folder = root / 'maps/packages/global-overview'
    for name in config['assets']:
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Unsafe overview asset path')
    prepare_map_overview.verify(folder, config)
    return {'maps/packages/global-overview/' + name: metadata
            for name, metadata in config['assets'].items()}


def build(output, *, prepared=False):
    if output.exists():
        raise FileExistsError(output)
    subprocess.run(['git', 'diff', '--quiet', 'HEAD'], cwd=ROOT, check=True)
    handbook = handbook_inputs(ROOT)
    paths = subprocess.check_output(['git', 'ls-files', '-z', '--', *INPUTS, *sorted(handbook)], cwd=ROOT)
    names = {os.fsdecode(name) for name in paths.split(b'\0') if name}
    missing = (REQUIRED - {'frontend/dist/index.html'} | handbook) - names
    if missing:
        raise ValueError('Missing tracked release inputs: ' + ', '.join(sorted(missing)))
    map_assets = overview_assets(ROOT)
    gazetteer = json.loads((ROOT / 'config/map-gazetteer.json').read_text())
    if gazetteer['path'] != 'maps/packages/gazetteer/natural-earth-5.1.2-5.1.1/places.sqlite':
        raise ValueError('Unexpected gazetteer path')
    map_assets[gazetteer['path']] = gazetteer
    names.update(map_assets)
    if not prepared:
        subprocess.run(['make', 'ui-build'], cwd=ROOT, check=True)
    package_ui_bundle.main()
    with tempfile.NamedTemporaryFile(dir=output.parent) as temporary:
        with gzip.GzipFile(fileobj=temporary, filename='', mode='wb', mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w|') as archive:
                package_ui_bundle._add_bytes(archive, 'offline-kit/maps/packages/global-overview/NOTICE.md',
                                             (ROOT / 'resources/maps/DATA_NOTICE.md').read_bytes())
                for name in sorted(names):
                    if name == gazetteer['path']:
                        with gzip.open(ROOT / 'resources/maps/places.sqlite.gz', 'rb') as stream:
                            data = stream.read(gazetteer['bytes'] + 1)
                        if (len(data) != gazetteer['bytes'] or
                                hashlib.sha256(data).hexdigest() != gazetteer['sha256']):
                            raise ValueError('Incorrect Natural Earth gazetteer')
                        package_ui_bundle._add_bytes(archive, 'offline-kit/' + name, data)
                        continue
                    path = ROOT / name
                    if path.resolve() != path or not path.is_file():
                        raise ValueError(f'Expected a regular release file: {name}')
                    info = tarfile.TarInfo('offline-kit/' + name)
                    info.size = path.stat().st_size
                    info.mode = 0o755 if os.access(path, os.X_OK) else 0o644
                    if name in map_assets:
                        data = path.read_bytes()
                        expected = map_assets[name]
                        if len(data) != expected['bytes'] or hashlib.sha256(data).hexdigest() != expected['sha256']:
                            raise ValueError('Overview changed during packaging: ' + name)
                        package_ui_bundle._add_bytes(archive, info.name, data)
                    else:
                        with path.open('rb') as source:
                            archive.addfile(info, source)
                with tarfile.open(package_ui_bundle.OUTPUT) as ui:
                    for member in ui.getmembers():
                        if member.name.startswith('manual/'):
                            destination = member.name
                        elif member.name.startswith('ui/'):
                            destination = 'frontend/dist/' + member.name.removeprefix('ui/')
                        elif member.name == 'THIRD_PARTY_NOTICES.txt':
                            destination = 'frontend/dist/' + member.name
                        else:
                            continue
                        package_ui_bundle._add_bytes(archive, 'offline-kit/' + destination,
                                                     ui.extractfile(member).read())
        temporary.flush()
        os.chmod(temporary.name, 0o644)
        os.link(temporary.name, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--prepared', action='store_true', help='Use the already qualified and built frontend')
    args = parser.parse_args()
    build(args.output, prepared=args.prepared)
