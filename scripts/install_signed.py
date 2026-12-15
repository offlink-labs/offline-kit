"""Isolated worker for authenticated packaged Download jobs. No workspace imports."""
import argparse
from pathlib import Path
import sys


def main():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise SystemExit('The signed installer requires isolated app Python')
    resources = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(resources / 'src'), str(resources)]
    from scripts import library
    from scripts.storage import expected_mount, WorkspaceGuard
    from offline_kit.content_catalog import load_catalog
    from offline_kit.content_install import InstallStore, install_plan, recover_projection
    from offline_kit.signed_downloads import check_install, PREFIX, require

    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--expected-layout-version', type=int, required=True)
    parser.add_argument('--expected-workspace-identity', required=True)
    parser.add_argument('--plan-id', required=True)
    parser.add_argument('--max-bytes', type=int, required=True)
    args = parser.parse_args()
    root = args.workspace
    require(root.is_absolute() and root.resolve(strict=True) == root)
    store = InstallStore(root, WorkspaceGuard(root))
    store.paths.verify_handoff(args.expected_layout_version, args.expected_workspace_identity)
    store.bundled_catalog = load_catalog(resources / 'config/library-packs.json')
    # This process owns exactly one transfer. Bind only mutable data to the SSD.
    library.ROOT = root
    library.MOUNT_ROOT = expected_mount(root)
    library.STATEFILE = root / 'index/library-state.json'
    with store.locked():
        plan = store.plan(args.plan_id)
        require(len(plan['selections']) == 1 and plan['selections'][0]['id'].startswith(PREFIX))
        require(plan['max_bytes'] <= args.max_bytes <= 2_000_000_000)
        check_install(store, plan)
        result = recover_projection(store, plan['id'], library) or install_plan(
            store, plan, library, max_bytes=args.max_bytes)
        return 0 if result['state'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
