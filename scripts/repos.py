#!/usr/bin/env python3
"""Safe Git registry: clean fast-forward pulls, explicit personal changes."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import stat

if __name__ == "__main__":
    sys.dont_write_bytecode = True

sys.path.insert(0, str(Path(__file__).resolve().parent))
from storage import WorkspaceGuard
from path_bootstrap import read_paths

_GUARD = None

ROOT=Path(__file__).resolve().parent.parent
CONFIG = _DEFAULT_CONFIG = ROOT / 'config/repositories.json'
NAME_RE=re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$')
GITHUB_RE=re.compile(r'^(?:https://github\.com/|git@github\.com:)[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?$')

_SAFE_LOCAL_KEYS = {
    'core.autocrlf', 'core.bare', 'core.eol', 'core.filemode', 'core.fsmonitor',
    'core.ignorecase', 'core.logallrefupdates', 'core.precomposeunicode',
    'core.repositoryformatversion', 'core.safecrlf', 'core.sparsecheckout',
    'core.sparsecheckoutcone', 'core.symlinks', 'extensions.objectformat',
    'extensions.refstorage', 'user.name', 'user.email',
}
_SAFE_SECTION_KEYS = re.compile(
    r'(?:branch\..+\.(?:remote|merge|rebase|vscode-merge-base)'
    r'|remote\..+\.(?:url|pushurl|fetch|tagopt))'
)
_INERT_SETTINGS = (
    'core.fsmonitor=false', 'core.hooksPath=/dev/null', 'core.attributesFile=/dev/null',
    'fetch.recurseSubmodules=false', 'submodule.recurse=false',
    'gc.auto=0', 'maintenance.auto=false', 'http.followRedirects=false',
)


def _host_env():
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    root = ROOT.resolve()
    paths = (Path(part) for part in env.get('PATH', os.defpath).split(os.pathsep))
    env['PATH'] = os.pathsep.join(
        str(path) for path in paths if path.is_absolute() and not path.resolve().is_relative_to(root)
    ) or os.defpath
    return env


def _git_env():
    env = _host_env()
    env.update({
        'GIT_ASKPASS': '/usr/bin/false', 'GIT_ATTR_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
        'GIT_CONFIG_NOSYSTEM': '1', 'GIT_LFS_SKIP_SMUDGE': '1', 'GIT_OPTIONAL_LOCKS': '0',
        'GIT_ALLOW_PROTOCOL': 'https:ssh', 'GIT_TERMINAL_PROMPT': '0',
        'GIT_SSH_COMMAND': '/usr/bin/ssh -o BatchMode=yes -o ConnectTimeout=8',
    })
    return env


def _checkout_config(path, env):
    # Parse a bounded snapshot outside the checkout. Git must not follow config
    # includes or discover a repository until this checkout has passed review.
    _validate_location(path)
    try:
        metadata = os.open(path / '.git', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            if os.fstat(metadata).st_dev != ROOT.lstat().st_dev:
                raise RuntimeError('Git metadata is outside the workspace volume')
            try:
                os.stat('commondir', dir_fd=metadata, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise RuntimeError('Linked Git metadata is unsupported; use a standalone checkout')
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open('config', flags, dir_fd=metadata), 'rb') as config:
                info = os.fstat(config.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise RuntimeError('Unsafe checkout Git configuration file')
                data = config.read(256 * 1024 + 1)
        finally:
            os.close(metadata)
    except OSError as exc:
        raise RuntimeError('Checkout requires standalone, local Git metadata') from exc
    if len(data) > 256 * 1024:
        raise RuntimeError('Checkout Git configuration exceeds the size limit')
    result = subprocess.run(
        ['git', 'config', '--file', '-', '--no-includes', '--null', '--list'],
        cwd='/', env=env, input=data, capture_output=True, timeout=15,
    )
    if result.returncode:
        raise RuntimeError('Invalid checkout Git configuration')
    settings = {}
    for entry in result.stdout.split(b'\0')[:-1]:
        key, _, value = entry.decode('utf-8', errors='surrogateescape').partition('\n')
        if key not in _SAFE_LOCAL_KEYS and not _SAFE_SECTION_KEYS.fullmatch(key):
            raise RuntimeError('Unsupported checkout Git configuration; review it before using Git directly')
        if key == 'core.fsmonitor' and value.lower() not in {'', 'true', 'false'}:
            raise RuntimeError('Executable Git filesystem monitors are unsupported')
        settings.setdefault(key, []).append(value)
    return settings


def _check_origin(settings, expected_url):
    fetch_urls = settings.get('remote.origin.url', [])
    push_urls = settings.get('remote.origin.pushurl', [])
    if (len(fetch_urls) != 1 or len(push_urls) > 1
            or any(not GITHUB_RE.fullmatch(url) or not same_origin(url, expected_url)
                   for url in fetch_urls + push_urls)):
        raise RuntimeError('Git remote URL mismatch')


def _commit_identity(env, settings):
    for key in ('name', 'email'):
        config_key = f'user.{key}'
        variables = [f'GIT_{role}_{key.upper()}' for role in ('AUTHOR', 'COMMITTER')]
        for variable in variables:
            if variable in os.environ:
                env[variable] = os.environ[variable]
        if config_key not in settings and any(variable not in env for variable in variables):
            result = subprocess.run(
                ['git', 'config', '--global', '--includes', '--get', config_key],
                cwd='/', env=_host_env(), capture_output=True, text=True, timeout=15,
            )
            if result.returncode == 0:
                for variable in variables:
                    env.setdefault(variable, result.stdout.rstrip('\n'))


def git(*parts, expected_url=None):
    if _GUARD is not None:
        _GUARD.check()
    env = _git_env()
    command = ['git', '--no-pager']
    for setting in _INERT_SETTINGS:
        command.extend(('-c', setting))
    cwd = '/'
    if parts[0] == '-C':
        path = Path(parts[1])
        settings = _checkout_config(path, env)
        if expected_url is not None:
            _check_origin(settings, expected_url)
        parts = parts[2:]
        command.extend((f'--git-dir={path / ".git"}', f'--work-tree={path}'))
        cwd = path
        if parts[0] == 'commit':
            _commit_identity(env, settings)
        if parts[0] == 'status':
            parts = ('status', '--ignore-submodules=dirty', *parts[1:])
    if parts and parts[0] == 'clone':
        _validate_location(Path(parts[-1]))
        parts = ('clone', '--template=', '--no-recurse-submodules', *parts[1:])
    p=subprocess.run([*command, *(str(p) for p in parts)],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=180)
    if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip()[:500] or f'git failed: {p.returncode}')
    return p.stdout.strip()


def records(paths=None):
    config = CONFIG if paths is None or CONFIG != _DEFAULT_CONFIG else paths.resolve('repository_registry')
    arr=json.loads(config.read_text())['repositories']
    seen=set()
    for item in arr:
        name=item['name']; url=item['url']; branch=item.get('branch','auto')
        if not NAME_RE.fullmatch(name) or name in ('.','..') or name in seen: raise ValueError('Invalid or duplicate name: '+name)
        seen.add(name)
        if item['kind'] not in ('reference','personal') or not GITHUB_RE.fullmatch(url): raise ValueError('Invalid record: '+name)
        if branch != 'auto': git('check-ref-format','--branch',branch)
    return arr


def _validate_location(path):
    root = ROOT.absolute()
    path = path.absolute()
    try:
        relative = path.relative_to(root)
    except ValueError as exc:
        raise RuntimeError('Repository path escapes workspace') from exc
    if '..' in relative.parts or not relative.parts or relative.parts[0] not in {'projects', 'repositories'}:
        raise RuntimeError('Unsafe repository location')
    root_stat = root.lstat()
    if not stat.S_ISDIR(root_stat.st_mode):
        raise RuntimeError('Refusing symlink or invalid workspace')
    current = root
    for part in relative.parts:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode):
            raise RuntimeError(f'Refusing symlink at {current}')
        if not stat.S_ISDIR(info.st_mode) or info.st_dev != root_stat.st_dev:
            raise RuntimeError('Repository path is not a workspace directory')
    if not path.resolve().is_relative_to(root.resolve()):
        raise RuntimeError('Repository path escapes workspace')


def location(item, paths=None):
    role = 'repositories' if item['kind']=='reference' else 'projects'
    if paths is None:
        p = ROOT / role / item['name']
    else:
        # Keep the caller's /tmp or /var spelling for Git's independent checks.
        selected = paths.resolve(role, item['name'])
        p = ROOT / selected.relative_to(paths.resolve('workspace'))
    _validate_location(p)
    return p


def find(items,name,kind=None):
    rs=[r for r in items if r['name']==name]
    if not rs: raise ValueError(f'Not registered: {name}')
    r=rs[0]
    if kind and r['kind']!=kind: raise ValueError('Only personal repositories support this operation')
    return r


def same_origin(a,b):
    return a.removesuffix('.git').replace('git@github.com:','https://github.com/').lower()==b.removesuffix('.git').replace('git@github.com:','https://github.com/').lower()


def checked(item):
    p=location(item)
    _check_origin(_checkout_config(p, _git_env()), item['url'])
    return p


def current(p): return git('-C',p,'symbolic-ref','--quiet','--short','HEAD')
def clean(p): return git('-C',p,'status','--porcelain')==''


def update(item):
    p=location(item)
    if not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        branch=item.get('branch','auto')
        if branch=='auto': git('clone','--',item['url'],p)
        elif item['kind']=='reference': git('clone','--single-branch','--branch',branch,'--',item['url'],p)
        else: git('clone','--branch',branch,'--',item['url'],p)
        print('CLONED',item['name']); return
    p=checked(item)
    branch=current(p)
    expected=item.get('branch','auto')
    if expected!='auto' and branch!=expected:
        print('SKIPPED',item['name'],'on branch',branch,'(expected',expected+')'); return
    if not clean(p):
        print('SKIPPED',item['name'],'working tree has changes'); return
    before=git('-C',p,'rev-parse','HEAD')
    git('-C',p,'pull','--ff-only','--no-rebase','--','origin',branch,expected_url=item['url'])
    print('UPDATED' if git('-C',p,'rev-parse','HEAD')!=before else 'CURRENT',item['name'])


def status(items, paths=None):
    paths = paths or read_paths(ROOT)
    for r in items:
        try:
            p = location(r, paths)
            if p.exists():
                _check_origin(_checkout_config(p, _git_env()), r['url'])
                row = (r['kind'], r['name'], current(p), 'CLEAN' if clean(p) else 'MODIFIED')
            else:
                row = (r['kind'], r['name'], 'NOT CLONED')
        except Exception as ex:
            row = (r['name'], 'ERROR', ex)
        paths.check()
        print(*row)
    paths.check()


def write(item, args):
    p=checked(item)
    if args.cmd=='stage':
        if not args.file or args.file.startswith('-'): raise ValueError('Specify FILE=relative/path')
        git('-C',p,'add','--',args.file)
        print('Staged',args.file)
    elif args.cmd=='commit':
        staged=git('-C',p,'diff','--cached','--name-only','-z').split('\0')
        risky=[f for f in staged if f and (Path(f).name.lower().startswith('.env') or Path(f).suffix.lower() in ('.pem','.key','.p12','.pfx'))]
        if risky: raise ValueError(f'Possible secrets staged: {risky}')
        if not [x for x in staged if x]: raise ValueError('No staged files')
        if not args.message.strip(): raise ValueError('MSG is required')
        print(git('-C',p,'commit','-m',args.message))
    elif args.cmd=='push':
        branch=current(p)
        git('-C',p,'push','-u','--','origin',branch,expected_url=item['url'])
        print('Pushed',branch)
    elif args.cmd=='merge':
        target=args.into or item.get('branch','main')
        if target=='auto' or current(p)!=target or not clean(p): raise ValueError('Switch to a clean target branch before merging; specify INTO if needed')
        source=args.from_branch
        if not source or source==target: raise ValueError('Provide a different FROM branch')
        git('check-ref-format','--branch',source)
        git('-C',p,'show-ref','--verify',f'refs/heads/{source}')
        # Conflicts may leave a merge in progress; resolve manually or git merge --abort.
        print(git('-C',p,'merge','--no-ff','--no-edit',source))


def main():
    global _GUARD
    ap=argparse.ArgumentParser()
    sub=ap.add_subparsers(dest='cmd',required=True)
    sub.add_parser('status')
    u=sub.add_parser('update'); u.add_argument('--kind',choices=['reference','personal'])
    a=sub.add_parser('add'); a.add_argument('--name',required=True); a.add_argument('--url',required=True); a.add_argument('--kind',choices=['reference','personal'],required=True); a.add_argument('--branch',default='auto')
    for cmd in ('stage','commit','push','merge'):
        q=sub.add_parser(cmd); q.add_argument('--name',required=True)
        if cmd=='stage': q.add_argument('--file',required=True)
        if cmd=='commit': q.add_argument('--message',required=True)
        if cmd=='merge': q.add_argument('--from-branch',required=True); q.add_argument('--into')
    args=ap.parse_args()
    try:
        _GUARD = WorkspaceGuard(ROOT) if args.cmd != 'status' else None
        paths = read_paths(ROOT) if args.cmd == 'status' else None
        items=records(paths)
        if args.cmd=='status': status(items, paths)
        elif args.cmd=='update':
            failed=0
            for item in items:
                if args.kind and item['kind']!=args.kind: continue
                try: update(item)
                except Exception as ex: print('FAILED',item['name'],ex,file=sys.stderr); failed=1
            return failed
        elif args.cmd=='add':
            if not NAME_RE.fullmatch(args.name) or args.name in ('.','..') or any(x['name']==args.name for x in items): raise ValueError('Invalid/duplicate name')
            item={'name':args.name,'url':args.url,'kind':args.kind,'branch':args.branch}
            if not GITHUB_RE.fullmatch(item['url']): raise ValueError('Expected GitHub HTTPS or SSH repository URL')
            if args.branch!='auto': git('check-ref-format','--branch',args.branch)
            items.append(item)
            temp=CONFIG.with_suffix('.json.tmp'); temp.write_text(json.dumps({'schema_version':1,'repositories':items},indent=2)+'\n'); os.replace(temp,CONFIG)
            print('Registered',args.name)
        else: write(find(items,args.name,'personal'),args)
        return 0
    except Exception as ex:
        print('ERROR:',ex,file=sys.stderr); return 1

if __name__=='__main__':sys.exit(main())
