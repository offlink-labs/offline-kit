"""Build a separate arm64/macOS 14 CPython candidate from pinned local sources.

No downloads, Homebrew, host installation, or live workspace writes. Output must
be a new directory. Build logs remain there for diagnosis. Requires Apple build
tools on the developer Mac, not on the eventual user's machine.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile


SOURCES = {
    'python': ('Python-3.12.16', 'b5796915dc45ff745cfb4e990a7e7c93d6f546328a102ce31448d69ebc37575c'),
    'openssl': ('openssl-3.5.9', '603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a'),
}


def verified_source(path, kind):
    expected = SOURCES[kind][1]
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f'{kind} source checksum mismatch')


def build(python_source, openssl_source, output, jobs):
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise ValueError('build requires an Apple Silicon Mac')
    for kind, source in [('python', python_source), ('openssl', openssl_source)]:
        verified_source(source, kind)
    # Never clean/reuse caller-owned storage or replace an installed interpreter.
    output.mkdir(parents=True, exist_ok=False)
    output = output.resolve()
    sources = output / 'sources'
    sources.mkdir()
    for path in (python_source, openssl_source):
        with tarfile.open(path) as archive:
            archive.extractall(sources, filter='data')
    for directory in ('home', 'tmp', 'logs'):
        (output / directory).mkdir()
    sdk = subprocess.check_output(['/usr/bin/xcrun', '--show-sdk-path'], text=True).strip()
    clang = subprocess.check_output(['/usr/bin/xcrun', '--find', 'clang'], text=True).strip()
    env = {'PATH':'/usr/bin:/bin:/usr/sbin:/sbin', 'HOME':str(output / 'home'),
           'TMPDIR':str(output / 'tmp'), 'LANG':'C', 'SDKROOT':sdk,
           'MACOSX_DEPLOYMENT_TARGET':'14.0', 'CC':clang,
           'CFLAGS':'-O2 -arch arm64 -mmacosx-version-min=14.0',
           'LDFLAGS':'-arch arm64 -mmacosx-version-min=14.0',
           'PKG_CONFIG':'/usr/bin/false', 'PYTHONDONTWRITEBYTECODE':'1',
           'ac_cv_header_libintl_h':'no', 'ac_cv_lib_intl_textdomain':'no'}
    steps = []

    def run(name, command, cwd):
        print(name, flush=True)
        with (output / 'logs' / (name + '.log')).open('w') as log:
            result = subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)
        steps.append({'step':name, 'exit_code':result.returncode})
        if result.returncode:
            raise RuntimeError(f'{name} failed; inspect isolated build log')

    openssl = sources / SOURCES['openssl'][0]
    crypto_prefix = output / 'openssl-static'
    run('openssl-configure', ['/usr/bin/perl', 'Configure', 'darwin64-arm64-cc',
        'no-shared', 'no-module', 'no-legacy', f'--prefix={crypto_prefix}',
        '--openssldir=/etc/ssl', '-mmacosx-version-min=14.0'], openssl)
    run('openssl-build', ['/usr/bin/make', f'-j{jobs}'], openssl)
    run('openssl-test', ['/usr/bin/make', 'test', f'HARNESS_JOBS={jobs}'], openssl)
    run('openssl-stage', ['/usr/bin/make', 'install_sw'], openssl)
    python = sources / SOURCES['python'][0]
    prefix = output / 'runtime'
    # Disable optional desktop/compression extensions unavailable in the SDK;
    # avoid accidentally discovering libraries from a developer workstation.
    (python / 'Modules/Setup.local').write_text('*disabled*\n_tkinter\nreadline\n_lzma\n')
    run('python-configure', ['/bin/sh', 'configure', f'--prefix={prefix}',
        f'--with-openssl={crypto_prefix}', '--with-openssl-rpath=no',
        '--without-ensurepip', '--without-static-libpython', '--disable-test-modules'], python)
    run('python-build', ['/usr/bin/make', f'-j{jobs}'], python)
    run('python-stage', ['/usr/bin/make', 'install'], python)
    notices = prefix / 'share/offline-kit-licenses'
    notices.mkdir(parents=True)
    shutil.copy2(python / 'LICENSE', notices / 'PYTHON-LICENSE.txt')
    shutil.copy2(openssl / 'LICENSE.txt', notices / 'OPENSSL-LICENSE.txt')
    report = {'schema_version':1, 'target_macos':'14.0', 'architecture':'arm64',
              'sources':{k:{'name':v[0], 'sha256':v[1]} for k,v in SOURCES.items()},
              'openssl_linkage':'static; no dynamic providers', 'openssl_default_directory':'/etc/ssl',
              'disabled_optional_extensions':['_tkinter','readline','_lzma'],
              'steps':steps, 'host_macos':platform.mac_ver()[0],
              'compiler':subprocess.check_output([clang, '--version'], text=True).splitlines()[0],
              'sdk_version':subprocess.check_output(['/usr/bin/xcrun','--show-sdk-version'],text=True).strip(),
              'limitations':['Build target is not minimum-OS hardware acceptance.',
                             'Release signing and notarization not performed.']}
    (output / 'build-report.json').write_text(json.dumps(report, indent=2) + '\n')
    return prefix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python-source', type=Path, required=True)
    parser.add_argument('--openssl-source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 8:
        parser.error('--jobs must be between 1 and 8')
    print(build(args.python_source.resolve(strict=True), args.openssl_source.resolve(strict=True),
                args.output, args.jobs))


if __name__ == '__main__':
    main()
