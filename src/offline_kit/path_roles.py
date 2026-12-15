"""Closed directory and file names for existing legacy and packaged layouts.

A role identifies a location, never permission to read, write or launch it.
External backup targets, sibling bundle resources and user-selected files stay
with their existing owners. No role may escape its authority to reach them.
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


@dataclass(frozen=True, slots=True)
class Role:
    authority: str
    relative: str
    directory: bool


def _table(mode: str) -> Mapping[str, Role]:
    # A legacy checkout supplies code. An explicitly selected workspace can
    # still carry a different source registry. Packaged defaults always ship.
    source = 'resources' if mode == 'packaged' else 'workspace'
    table = {
        'workspace': Role('workspace', '.', True),
        'resources': Role('resources', '.', True),
        'static': Role('static', '.', True),
        'static_index': Role('static', 'index.html', False),
        'static_assets': Role('static', 'assets', True),
        'scripts': Role('resources', 'scripts', True),
        'schemas': Role('resources', 'schemas', True),
        'contracts': Role('resources', 'packages/contracts', True),
        'app_metadata': Role('resources', 'config/app-metadata.json', False),
        'source_registry': Role(source, 'config/library-packs.json', False),
        'kit': Role('workspace', 'kit.json', False),
        'ai_config': Role('workspace', 'config/ai.json', False),
        'repository_registry': Role('workspace', 'config/repositories.json', False),
        'knowledge_repos': Role('workspace', 'knowledge/repos', True),
        'sample_install': Role('workspace', 'knowledge/docs/offline-kit-sample', True),
        'staged_installers': Role('workspace', 'installers/staged', True),
        'map_imports': Role('workspace', 'maps/imports', True),
        'map_packages': Role('workspace', 'maps/packages', True),
        'map_registry': Role('workspace', 'maps/packages/regions/registry.json', False),
        'catalog': Role('workspace', 'index/catalog.sqlite', False),
        'library_state': Role('workspace', 'index/library-state.json', False),
        'semantic_vectors': Role('workspace', 'index/semantic-vectors.json', False),
        'ui_state': Role('workspace', 'runtime/ui/state.sqlite', False),
        'onboarding_progress': Role('workspace', 'runtime/onboarding/progress.json', False),
        'content': Role('workspace', 'runtime/content', True),
        'install_registry': Role('workspace', 'runtime/content/registry.json', False),
        'content_index': Role('workspace', 'runtime/content/index.json', False),
        'product_identities': Role('workspace', 'metadata/product/identities.json', False),
        'previous_identities': Role('workspace', 'metadata/product/identities.previous.json', False),
    }
    for name in ('knowledge', 'models', 'datasets', 'maps', 'projects', 'repositories',
                 'index', 'config', 'runtime', 'metadata', 'cache', 'logs', 'backups', 'installers'):
        table[name] = Role('workspace', name, True)
    for name in ('plans', 'operations', 'transfers', 'objects', 'receipts'):
        table[name] = Role('workspace', 'runtime/content/' + name, True)
    if mode == 'legacy':
        table.update(
            bin=Role('resources', 'bin', True),
            python=Role('resources', 'python', True),
            index_tools=Role('resources', 'python/index-tools', True),
            bootstrap=Role('resources', 'bootstrap.sh', False),
            evaluation=Role('resources', 'tests/fixtures/m5-evaluation.json', False),
        )
    else:
        table['host'] = Role('host', '.', True)
    return MappingProxyType(table)


_LEGACY = _table('legacy')
_PACKAGED = _table('packaged')


def roles(mode: str) -> Mapping[str, Role]:
    """Select a fixed mapping without consulting the environment or filesystem."""
    if mode == 'legacy':
        return _LEGACY
    if mode == 'packaged':
        return _PACKAGED
    raise ValueError('Unsupported path mode')
