"""Optional pinned WordNet noun data; no networking, model calls or code loading."""
from functools import lru_cache
import hashlib
import mmap
import os
from pathlib import Path
import re
import stat

# Dataset identity, not a question/answer vocabulary. License is retained in data
# headers and docs/third-party/WordNet-LICENSE.txt.
FILES = {
    'index.noun': ('a490d99d93d017bf4822fe2f0ffa51fd73911ce271dc7535fade21f8814b5a04', 4786655),
    'data.noun': ('489f145e0f68877c0be5bd0eb4117adaaac52f38f6204eb8d85dbe2158b614cc', 15300280),
}
MAX_LINE = 16384


def parse_synset(line):
    fields, gloss = line.decode('ascii').split('|', 1)
    fields = fields.split()
    if fields[2] != 'n':
        raise ValueError('Expected noun synset')
    count = int(fields[3], 16)
    if not 0 < count <= 128:
        raise ValueError('Invalid word count')
    words = tuple(fields[4 + i * 2].lower() for i in range(count))
    pos = 4 + 2 * count
    pointers = int(fields[pos])
    if pointers > 512 or len(fields) != pos + 1 + pointers * 4:
        raise ValueError('Invalid pointer count')
    links = tuple((fields[pos+1+i*4], int(fields[pos+2+i*4]))
                  for i in range(pointers)
                  if fields[pos+3+i*4] == 'n' and fields[pos+4+i*4] == '0000')
    return words, links, gloss.split(';', 1)[0].strip()


@lru_cache(maxsize=8)
def _verified(path, identity, expected):
    # identity includes inode, device, size, mtime and ctime; no cache reuse after
    # an ordinary replacement or edit, including an edit restoring mtime.
    with Path(path).open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest() == expected


class NounLexicon:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.streams = []
        self.maps = []

    def __enter__(self):
        try:
            if any(p.is_symlink() for p in [self.directory, *self.directory.parents]):
                raise ValueError('Symlinked lexical data')
            for name, (digest, size) in FILES.items():
                path = self.directory/name
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_size != size:
                    raise ValueError('Invalid lexical data file')
                identity = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
                if not _verified(str(path), identity, digest):
                    raise ValueError('Lexical data hash mismatch')
                stream = path.open('rb'); self.streams.append(stream)
                opened = os.fstat(stream.fileno())
                if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != identity:
                    raise ValueError('Lexical data changed while opening')
                self.maps.append(mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ))
            self.index, self.data = self.maps
            return self
        except Exception:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *_args):
        for mapping in self.maps: mapping.close()
        for stream in self.streams: stream.close()

    def offsets(self, word):
        if not re.fullmatch('[a-z]{2,40}', word): return ()
        needle = word.encode('ascii')
        low, high = 0, len(self.index)
        while self.index[low:low+1] == b' ':
            low = self.index.find(b'\n', low) + 1
        while low < high:
            mid = (low + high)//2
            start = self.index.rfind(b'\n', low, mid) + 1
            start = max(start, low)
            end = self.index.find(b'\n', start)
            if end < 0 or end-start > MAX_LINE: raise ValueError('Invalid index line')
            fields = self.index[start:end].split()
            if fields[0] < needle: low = end + 1
            elif fields[0] > needle: high = start
            else:
                count = int(fields[2])
                if not 0 < count <= 128: raise ValueError('Invalid sense count')
                return tuple(int(offset) for offset in fields[-count:][:8])
        return ()

    def synset(self, offset):
        if not 0 <= offset < len(self.data): raise ValueError('Invalid offset')
        end = self.data.find(b'\n', offset)
        if end < 0 or end-offset > MAX_LINE: raise ValueError('Invalid data line')
        line = self.data[offset:end]
        if int(line.split(maxsplit=1)[0]) != offset: raise ValueError('Offset mismatch')
        return parse_synset(line)

    def alternatives(self, term):
        """Synonyms plus same-parent terms defined using those synonyms.

        Do not traverse broad ancestors or accept all siblings as synonyms.
        Relationships are candidate relevance evidence, not answer entailment.
        """
        result = {}
        for source in self.offsets(term):
            words, links, _ = self.synset(source)
            for word in words:
                if word != term and re.fullmatch('[a-z]{2,40}', word):
                    result.setdefault(word, {'relation':'synonym', 'source':source, 'target':source})
            parents = [offset for symbol,offset in links if symbol == '@'][:4]
            for parent in parents:
                _, parent_links, _ = self.synset(parent)
                children = [offset for symbol,offset in parent_links if symbol == '~']
                # Broad classes are too ambiguous for this bounded fallback.
                if len(children) > 32: continue
                for target in children:
                    if target == source: continue
                    candidates, _, definition = self.synset(target)
                    definition_words = set(re.findall('[a-z]+',definition.lower()))
                    if not definition_words.intersection(words): continue
                    for word in candidates:
                        if word != term and re.fullmatch('[a-z]{2,40}', word):
                            result.setdefault(word, {'relation':'defined-related-term', 'source':source, 'parent':parent, 'target':target})
        # Prefer refusal to choosing an arbitrary subset of an ambiguous concept.
        return result if len(result) <= 24 else {}


def alternatives(directory, terms):
    try:
        with NounLexicon(directory) as lexicon:
            return {term:lexicon.alternatives(term) for term in terms}
    except (OSError, ValueError, IndexError, UnicodeError):
        return {}  # Missing/corrupt optional data preserves literal behavior.
