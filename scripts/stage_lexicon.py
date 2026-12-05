#!/usr/bin/env python3
"""Stage the approved WordNet archive offline; no download or host installation."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import tarfile

from lexicon import FILES, NounLexicon
from storage import WorkspaceGuard

ARCHIVE_SHA256 = '658b1ba191f5f98c2e9bae3e25c186013158f30ef779f191d2a44e5d25046dc8'
MAX_ARCHIVE_BYTES = 20_000_000


def stage(archive, root, guard=None):
    archive, root = Path(archive), Path(root)
    guard = guard or WorkspaceGuard(root)
    info = archive.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_ARCHIVE_BYTES:
        raise ValueError('Archive must be a bounded ordinary file')
    with archive.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest() != ARCHIVE_SHA256:
            raise ValueError('Archive hash mismatch')
        stream.seek(0)
        data = {}
        with tarfile.open(fileobj=stream,mode='r:gz') as source:
            members=source.getmembers()
            if len(members)>100 or sum(m.size for m in members)>64_000_000:
                raise ValueError('Archive limits exceeded')
            if len({m.name for m in members})!=len(members):
                raise ValueError('Duplicate archive members')
            for name,(digest,size) in FILES.items():
                member=source.getmember('dict/'+name)
                if not member.isfile() or member.size!=size:
                    raise ValueError('Invalid dictionary member')
                with source.extractfile(member) as item:
                    content=item.read(size+1)
                if hashlib.sha256(content).hexdigest()!=digest:
                    raise ValueError('Dictionary member hash mismatch')
                data[name]=content
    guard.check()
    directory=root/'models/lexical/wordnet-3.0'
    if directory.exists() or directory.is_symlink():
        with NounLexicon(directory): pass
        return {'status':'already verified','path':str(directory)}
    # Walk fixed components using directory descriptors, refusing symlinks.
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for component in ('models','lexical'):
            try: os.mkdir(component,dir_fd=fd)
            except FileExistsError: pass
            child=os.open(component,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=child
        guard.check()
        os.mkdir('wordnet-3.0',dir_fd=fd)  # exclusive; never overwrite another copy
        child=os.open('wordnet-3.0',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
        os.close(fd);fd=child
        for name,content in data.items():
            guard.check()
            file_fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644,dir_fd=fd)
            with os.fdopen(file_fd,'wb') as target:
                target.write(content)
                target.flush();os.fsync(target.fileno())
        guard.check()
    finally: os.close(fd)
    # A partial failed stage is never used: both exact hashes are required.
    # Preserve it for inspection rather than deleting a potentially changed path.
    with NounLexicon(directory): pass
    return {'status':'staged and verified','path':str(directory)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--workspace',type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args()
    print(stage(args.archive,args.workspace))


if __name__=='__main__': main()
