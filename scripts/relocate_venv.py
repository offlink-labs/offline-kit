"""Rebind a moved kit's Python entry point without following the old mount."""
import os
from pathlib import Path
import tempfile


def relocate(root, old_bin, runtime):
    root = Path(root)
    venv = root / 'projects/offline-lab/.venv'
    config = venv / 'pyvenv.cfg'
    bindir = venv / 'bin'
    current = root / 'python' / runtime / 'bin'
    for path in (config, bindir, current):
        if path.resolve(strict=True) != path or path.stat().st_dev != root.stat().st_dev:
            raise ValueError('Unexpected runtime path or filesystem')
    text = config.read_text()
    old_root = Path(old_bin).parents[2]
    if Path(old_bin) != old_root / 'python' / runtime / 'bin':
        raise ValueError('Invalid staged Python home')
    homes = [line for line in text.splitlines() if line.startswith('home = ')]
    if homes != ['home = ' + old_bin]:
        raise ValueError('Ambiguous Python home')

    # CPython uses python -> python3.12, while uv can link python directly.
    link = bindir / 'python'
    names = {'python', 'python3', 'python3.12'}
    while link.name in names and link.is_symlink():
        names.remove(link.name)
        target = os.readlink(link)
        if target in names:
            link = bindir / target
            continue
        executable = current / Path(target).name
        if executable.name not in ('python', 'python3', 'python3.12'):
            break
        relative = os.path.relpath(executable, bindir)
        if target not in (str(Path(old_bin) / executable.name), relative, str(executable)):
            break
        if executable.resolve(strict=True) != current / 'python3.12':
            break
        # Replace the link first. A retry after interruption accepts the
        # already-relative link and finishes updating the configuration.
        with tempfile.TemporaryDirectory(dir=venv) as scratch:
            tmp = Path(scratch)
            updated = tmp / 'pyvenv.cfg'
            updated.write_text(text.replace(old_bin, str(current)).replace(
                str(old_root / 'projects/offline-lab/.venv'), str(venv)))
            if target != relative:
                (tmp / 'python').symlink_to(relative)
                os.replace(tmp / 'python', link)
            os.replace(updated, config)
        return
    raise ValueError('Unrecognized virtual environment interpreter link')


if __name__ == '__main__':
    import sys
    try:
        relocate(*sys.argv[1:])
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f'Cannot relocate staged Python: {exc}')
