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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from storage import WorkspaceGuard

_GUARD = None

ROOT=Path(__file__).resolve().parent.parent
CONFIG=ROOT/'config/repositories.json'
NAME_RE=re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$')
GITHUB_RE=re.compile(r'^(?:https://github\.com/|git@github\.com:)[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?$')


def git(*parts, cwd=None):
    if _GUARD is not None:
        _GUARD.check()
    if '-C' in parts:
        _validate_location(Path(parts[parts.index('-C') + 1]))
    if parts and parts[0] == 'clone':
        _validate_location(Path(parts[-1]))
    env=os.environ.copy(); env['GIT_TERMINAL_PROMPT']='0'
    env.setdefault('GIT_SSH_COMMAND','ssh -o BatchMode=yes -o ConnectTimeout=8')
    p=subprocess.run(['git',*(str(p) for p in parts)],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=180)
    if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip()[:500] or f'git failed: {p.returncode}')
    return p.stdout.strip()


def records():
    arr=json.loads(CONFIG.read_text())['repositories']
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


def location(item):
    p=ROOT/('repositories' if item['kind']=='reference' else 'projects')/item['name']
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
    if not (p/'.git').exists(): raise RuntimeError(f'Not cloned: {item["name"]}')
    if not same_origin(git('-C',p,'config','--get','remote.origin.url'),item['url']): raise RuntimeError('Git remote URL mismatch')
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
    git('-C',p,'pull','--ff-only','origin',branch)
    print('UPDATED' if git('-C',p,'rev-parse','HEAD')!=before else 'CURRENT',item['name'])


def status(items):
    for r in items:
        try:
            p=location(r)
            if not p.exists(): print(r['kind'],r['name'],'NOT CLONED'); continue
            checked(r)
            print(r['kind'],r['name'],current(p),'CLEAN' if clean(p) else 'MODIFIED')
        except Exception as ex: print(r['name'], 'ERROR',ex)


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
        git('-C',p,'push','-u','origin',branch)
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
        items=records()
        if args.cmd=='status': status(items)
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