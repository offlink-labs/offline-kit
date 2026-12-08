"""Assemble a separate development-only Mac app; never install or replace one.

The output directory must be new and outside the source checkout. Swift builds
use isolated caches and a dependency-free package; resources come from an
explicit allowlist and a pinned runtime archive. Signing is local ad-hoc only.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

try:
    from .audit_macos_runtime import parse_load_commands, external_path
except ImportError:
    from audit_macos_runtime import parse_load_commands, external_path


ARCHIVE_SHA256 = '0ded6e7cc43d7f8c3092846c3354180ef3ebf4d48f74f638852b4fd401fb367f'
APP_VERSION = '0.1.5'
ARCHIVE_ROOT = 'python-3.12.16-macos14-arm64'
CONFIG_FILES = (
    'app-metadata.json', 'library-packs.json', 'map-viewer.json',
    'map-regions.json', 'map-source-catalog.json', 'map-source-catalog.schema.json',
    'map-gazetteer.json', 'map-places.json', 'map-package-catalog.json',
)
MACH_MAGICS = {bytes.fromhex(value) for value in (
    'feedface', 'cefaedfe', 'feedfacf', 'cffaedfe',
    'cafebabe', 'bebafeca', 'cafebabf', 'bfbafeca')}
OMIT_DIRECTORIES = {'__pycache__', '.git', '.build', 'node_modules'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def toolchain_rpaths_to_remove(load_commands):
    """Allow removing only SwiftPM's development-toolchain fallback paths."""
    _, dependencies, rpaths = parse_load_commands(load_commands)
    if any(external_path(path) for path in dependencies):
        raise ValueError('Launcher links to a non-system absolute dependency')
    removable = []
    for path in rpaths:
        if not external_path(path):
            continue
        if not re.fullmatch(r'/.*?/Toolchains/[^/]+\.xctoolchain/usr/lib/swift(?:-[0-9.]+)?/macosx', path):
            raise ValueError('Launcher contains an unexpected absolute search path')
        removable.append(path)
    return list(dict.fromkeys(removable))


def validate_tree(source):
    if source.is_symlink() or not source.is_dir():
        raise ValueError('Resource tree must be a real directory')
    for path in source.rglob('*'):
        if path.is_symlink():
            raise ValueError('Resource tree contains a symlink')
        if not path.is_file() and not path.is_dir():
            raise ValueError('Resource tree contains a special file')


def copy_sources(source, destination, suffixes):
    validate_tree(source)
    for path in source.rglob('*'):
        relative = path.relative_to(source)
        if any(part in OMIT_DIRECTORIES or part.startswith('.') for part in relative.parts):
            continue
        if path.is_file() and path.suffix in suffixes:
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def validate_inputs(source, archive, output):
    source = source.resolve(strict=True)
    if archive.is_symlink() or digest(archive) != ARCHIVE_SHA256:
        raise ValueError('Runtime archive checksum mismatch or symlink')
    output = Path(os.path.abspath(output))
    if output.exists() or output.is_symlink():
        raise ValueError('Output must be a new directory; existing data is never replaced')
    for parent in output.parents:
        if parent.is_symlink() and str(parent) not in ('/tmp', '/var'):
            raise ValueError('Output must not traverse symlinks')
    resolved = output.resolve()
    if resolved.is_relative_to(source) or source.is_relative_to(resolved):
        raise ValueError('Build output must be outside the source checkout')
    return source, resolved


def stage_samples(source, resources):
    samples = source / 'resources/sample-library'
    validate_tree(samples)
    if not (samples / 'manifest.json').is_file() or not (samples / 'LICENSE.txt').is_file():
        raise ValueError('Bundled sample manifest and license are required')
    implementation = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(implementation / 'src'), str(implementation)]
    from offline_kit.sample_library import load_bundle
    load_bundle(samples)
    shutil.copytree(samples, resources / 'samples')


def stage_ui(source, resources, ui_dist=None):
    distribution = Path(ui_dist) if ui_dist is not None else source / 'frontend/dist'
    validate_tree(distribution)
    if not (distribution / 'index.html').is_file():
        raise ValueError('Compiled UI index is missing')
    shutil.copytree(distribution, resources / 'ui', ignore=shutil.ignore_patterns('.DS_Store', '._*'))


def stage_resources(source, archive, resources, ui_dist=None):
    backend = resources / 'backend'
    for name in ('src', 'scripts'):
        copy_sources(source / name, backend / name, {'.py', '.js'})
    copy_sources(source / 'schemas', backend / 'schemas', {'.json'})
    copy_sources(source / 'packages/contracts', backend / 'packages/contracts', {'.json'})
    if (source / 'config').is_symlink():
        raise ValueError('Configuration root must not be a symlink')
    (backend / 'config').mkdir(parents=True)
    for name in CONFIG_FILES:
        path = source / 'config' / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing or unsafe required configuration: ' + name)
        shutil.copy2(path, backend / 'config' / name)
    stage_samples(source, resources)
    stage_ui(source, resources, ui_dist)
    subprocess.run(["/usr/bin/make", "-C", str(source), "manual",
                    f"MANUAL_OUTPUT={resources / 'manual'}"], check=True,
                   env={**os.environ, "MANUAL_RELEASE": APP_VERSION})
    with tarfile.open(archive) as package:
        if any(Path(member.name).parts[0] != ARCHIVE_ROOT for member in package.getmembers()):
            raise ValueError('Unexpected runtime archive root')
        package.extractall(resources, filter='data')
    (resources / ARCHIVE_ROOT).rename(resources / 'python')
    notices = resources / 'licenses'
    notices.mkdir()
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        if (source / name).is_symlink():
            raise ValueError('License resource must not be a symlink')
        shutil.copy2(source / name, notices / name)
    (notices / 'DEVELOPMENT-BUILD.txt').write_text(
        'Offline Kit development build\n'
        'Local ad-hoc signing only. Not notarized or approved for public distribution.\n'
        'No system installation, security-policy bypass, or quarantine removal is performed.\n')


def build(source, archive, output, ui_dist=None):
    source, output = validate_inputs(source, archive, output)
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise ValueError('Build requires an Apple Silicon Mac')
    package = source / 'macos/OfflineKitLauncher'
    validate_tree(package / 'Sources')
    native_sources = [package / 'Package.swift', *sorted((package / 'Sources').rglob('*.swift'))]
    native_hashes = {p.relative_to(source).as_posix():digest(p) for p in native_sources}
    output.mkdir(parents=True, exist_ok=False)
    for name in ('home', 'tmp', 'cache', 'logs'):
        (output / name).mkdir()
    env = {'PATH':'/usr/bin:/bin:/usr/sbin:/sbin', 'HOME':str(output / 'home'),
           'TMPDIR':str(output / 'tmp'), 'LANG':'C', 'MACOSX_DEPLOYMENT_TARGET':'14.0',
           'CLANG_MODULE_CACHE_PATH':str(output / 'cache/clang'),
           'SWIFTPM_MODULECACHE_OVERRIDE':str(output / 'cache/swift')}
    scratch = output / 'swift-build'
    steps = []

    def run(name, command, *, announce=True):
        if announce:
            print(name, flush=True)
        result = subprocess.run(command, cwd=output, env=env, capture_output=True, text=True)
        (output / 'logs' / (name + '.log')).write_text(result.stdout + result.stderr)
        steps.append({'step':name, 'exit_code':result.returncode})
        if result.returncode:
            raise RuntimeError(name + ' failed; inspect isolated build log')
        return result.stdout

    common = ['--package-path', str(package), '--scratch-path', str(scratch),
              '--cache-path', str(output / 'cache/swiftpm'),
              '--config-path', str(output / 'cache/config'),
              '--security-path', str(output / 'cache/security')]
    metadata = json.loads(run('swift-package', ['/usr/bin/xcrun', 'swift', 'package', *common, 'dump-package']))
    if metadata.get('dependencies'):
        raise ValueError('Launcher package must not fetch dependencies')
    command = ['/usr/bin/xcrun', 'swift', 'build', *common, '--configuration', 'release',
               '--arch', 'arm64', '--disable-automatic-resolution',
               '-Xswiftc', '-target', '-Xswiftc', 'arm64-apple-macosx14.0',
               '-Xswiftc', '-no-toolchain-stdlib-rpath']
    run('swift-build', command)
    if any(digest(source / name) != value for name, value in native_hashes.items()):
        raise ValueError('Native sources changed during compilation; build a fresh candidate')
    bin_path = Path(run('swift-bin-path', command + ['--show-bin-path']).strip())
    executable = bin_path / 'OfflineKitLauncher'
    if executable.is_symlink() or not executable.is_file():
        raise ValueError('Expected launcher executable is missing')
    app = output / 'Offline Kit.app'
    macos = app / 'Contents/MacOS'
    resources = app / 'Contents/Resources'
    macos.mkdir(parents=True)
    resources.mkdir()
    shutil.copy2(executable, macos / 'Offline Kit')
    # SwiftPM may add this fallback at its own linker layer even when swiftc's
    # -no-toolchain-stdlib-rpath is set. Remove only known toolchain rpaths from
    # the staged executable, before signing; never modify the build input.
    launcher_commands = run('launcher-load-paths', ['/usr/bin/otool', '-l', str(macos / 'Offline Kit')])
    for index, path in enumerate(toolchain_rpaths_to_remove(launcher_commands)):
        run('remove-toolchain-rpath-' + str(index), ['/usr/bin/install_name_tool',
            '-delete_rpath', path, str(macos / 'Offline Kit')])
    stage_resources(source, archive, resources, ui_dist=ui_dist)
    info = {'CFBundleExecutable':'Offline Kit', 'CFBundleName':'Offline Kit',
            'CFBundleDisplayName':'Offline Kit', 'CFBundleIdentifier':'org.offlinekit.launcher',
            'CFBundlePackageType':'APPL', 'CFBundleVersion':APP_VERSION,
            'CFBundleShortVersionString':APP_VERSION, 'LSMinimumSystemVersion':'14.0',
            'NSPrincipalClass':'NSApplication', 'NSHighResolutionCapable':True,
            'LSApplicationCategoryType':'public.app-category.productivity',
            'NSRemovableVolumesUsageDescription':'Choose an SSD to create or open your Offline Kit workspace.'}
    (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(info))
    native_files = []
    print('sign-native-code', flush=True)
    for path in sorted(app.rglob('*')):
        if path.is_file() and not path.is_symlink():
            with path.open('rb') as file:
                native = file.read(4) in MACH_MAGICS
            if native:
                relative = path.relative_to(app).as_posix()
                run('sign-' + str(len(native_files)), ['/usr/bin/codesign', '--force', '--sign', '-',
                                                       '--timestamp=none', str(path)], announce=False)
                native_files.append(relative)
    run('sign-app', ['/usr/bin/codesign', '--force', '--sign', '-', '--timestamp=none', str(app)])
    run('verify-app', ['/usr/bin/codesign', '--verify', '--deep', '--strict', str(app)])
    load_commands = run('launcher-target', ['/usr/bin/otool', '-l', str(macos / 'Offline Kit')])
    if 'minos 14.0' not in load_commands:
        raise ValueError('Launcher deployment target is not macOS 14')
    _, dependencies, rpaths = parse_load_commands(load_commands)
    if any(external_path(path) for path in dependencies + rpaths):
        raise ValueError('Launcher contains a non-system absolute load path')
    report = {'schema_version':1, 'runtime_archive_sha256':ARCHIVE_SHA256,
              'target_macos':'14.0', 'architecture':'arm64', 'signing':'development ad-hoc',
              'notarized':False, 'native_files_signed':native_files, 'steps':steps,
              'application_files_sha256':{p.relative_to(app).as_posix():digest(p)
                                         for p in sorted(app.rglob('*')) if p.is_file() and not p.is_symlink()},
              'ui_distribution_sha256':{p.relative_to(resources / 'ui').as_posix():digest(p)
                                        for p in sorted((resources / 'ui').rglob('*')) if p.is_file()},
              'source_sha256':{**native_hashes, **{
                  'resources/sample-library/' + p.relative_to(resources / 'samples').as_posix():digest(p)
                  for p in sorted((resources / 'samples').rglob('*')) if p.is_file()}, **{
                  p.relative_to(resources / 'backend').as_posix():digest(p)
                  for p in sorted((resources / 'backend').rglob('*')) if p.is_file() and not p.is_symlink()}},
              'limitations':['Not a public release or clean-macOS-14 acceptance result.',
                             'No Gatekeeper policy bypass or quarantine removal performed.']}
    (output / 'build-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(str(app))
    return app


def archive_app(app, output):
    """Preserve signed bytes/modes/links while stripping archive owner metadata."""
    if app.is_symlink() or not app.is_dir():
        raise ValueError('Application must be a real directory')
    app = app.resolve(strict=True)
    output = output.absolute()
    if output.exists() or output.is_symlink() or output.resolve().is_relative_to(app):
        raise ValueError('Archive destination must be new and outside the application')
    if any(parent.is_symlink() and str(parent) not in ('/tmp', '/var') for parent in output.parents):
        raise ValueError('Archive destination must not traverse symlinks')
    output.parent.mkdir(parents=True, exist_ok=True)

    def neutral(member):
        if member.islnk():
            raise ValueError('Hard links are not supported in development archives')
        if member.issym():
            relative = Path(*Path(member.name).parts[1:])
            if Path(member.linkname).is_absolute() or not (app / relative.parent / member.linkname).resolve().is_relative_to(app):
                raise ValueError('Application symlink escapes its bundle')
        member.uid = member.gid = 0
        member.uname = member.gname = ''
        member.mtime = 0
        member.pax_headers = {}
        return member

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=output.name + '.', delete=False) as raw:
            temporary = Path(raw.name)
            with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode='w|', format=tarfile.PAX_FORMAT) as package:
                    package.add(app, arcname=app.name, filter=neutral)
            raw.flush()
            os.fsync(raw.fileno())
        # Check the serialized artifact from a clean location before making it visible.
        checker = Path(__file__).resolve().parents[1] / 'tests/ui/check_packaged_manual.py'
        with tempfile.TemporaryDirectory(dir=output.parent, prefix='.manual-gate-') as staging:
            with tarfile.open(temporary) as package:
                package.extractall(staging, filter='data')
            manual = Path(staging) / app.name / 'Contents/Resources/manual'
            subprocess.run([sys.executable, '-E', str(checker), str(manual)], check=True)
        # Exclusive publication: a simultaneous producer cannot be overwritten.
        os.link(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {'sha256':digest(output), 'bytes':output.stat().st_size,
            'format':'tar.gz', 'owner_metadata':'neutral', 'development_only':True,
            'extracted_manual_offline_check':'passed'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--runtime-archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ui-dist', type=Path, help='Isolated compiled UI directory; never writes to the live UI')
    parser.add_argument('--archive', type=Path, help='Optional new neutral-owner development archive')
    args = parser.parse_args()
    app = build(args.source, args.runtime_archive, args.output, ui_dist=args.ui_dist)
    if args.archive is not None:
        report = archive_app(app, args.archive)
        (args.output / 'archive-report.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report))


if __name__ == '__main__':
    main()
