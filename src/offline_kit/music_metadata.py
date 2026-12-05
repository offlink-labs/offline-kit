"""Bounded local audio metadata probing and cover validation on pinned descriptors."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import selectors
import shutil
import struct
import subprocess
import time
import unicodedata
import wave

from . import music_native


# Restrict the demuxer and protocols before passing a user-selected local file.
FORMATS = {
    '.wav': ('wav', 'audio/wav', {'pcm_u8', 'pcm_s16le', 'pcm_s24le', 'pcm_s32le'}),
    '.mp3': ('mp3', 'audio/mpeg', {'mp3'}),
    '.m4a': ('mov', 'audio/mp4', {'aac'}),
    '.aac': ('aac', 'audio/aac', {'aac'}),
    '.flac': ('flac', 'audio/flac', {'flac'}),
    '.ogg': ('ogg', 'audio/ogg', {'vorbis', 'opus'}),
    '.opus': ('ogg', 'audio/ogg', {'opus'}),
    '.aiff': ('aiff', 'audio/aiff', set()),
}
ART_LIMIT = 2 * 1024 * 1024
COVERS = ('cover.jpg', 'cover.jpeg', 'cover.png', 'folder.jpg', 'folder.jpeg', 'folder.png')
PROBE_REVISION = 4


def local_tool(name):
    tool = shutil.which(name)
    if tool:
        return tool
    # GUI launchers commonly omit the default Homebrew bin directory.
    for prefix in ('/opt/homebrew/bin', '/usr/local/bin'):
        candidate = Path(prefix) / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def name_id(*parts):
    key = [unicodedata.normalize('NFC', part).casefold() for part in parts]
    return hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()[:24]


def bounded_output(command, fd, limit, timeout):
    """Neither slow parsers nor excessive tag/art output can block or fill memory."""
    os.lseek(fd, 0, os.SEEK_SET)
    deadline = time.monotonic() + timeout
    try:
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, pass_fds=(fd,)) as child:
            try:
                result = bytearray()
                with selectors.DefaultSelector() as events:
                    events.register(child.stdout, selectors.EVENT_READ)
                    while len(result) <= limit:
                        left = deadline - time.monotonic()
                        if left <= 0 or not events.select(left):
                            return None
                        block = os.read(child.stdout.fileno(), min(65536, limit + 1 - len(result)))
                        if not block:
                            return bytes(result) if child.wait(timeout=left) == 0 else None
                        result.extend(block)
            finally:
                if child.poll() is None:
                    child.kill()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None


def cover_type(data):
    """Allow only bounded JPEG/PNG images with reasonable decoded dimensions."""
    if not data or len(data) > ART_LIMIT:
        return None
    if data.startswith(b'\x89PNG\r\n\x1a\n') and len(data) >= 45 and data[8:16] == b'\0\0\0\rIHDR' and data[-8:-4] == b'IEND':
        width, height = struct.unpack('>II', data[16:24])
        mime = 'image/png'
    elif data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9'):
        at = 2
        while at + 9 <= len(data) and data[at] == 0xff:
            at += 1
            while at < len(data) and data[at] == 0xff:
                at += 1
            if at + 8 > len(data):
                return None
            marker = data[at]
            length = int.from_bytes(data[at + 1:at + 3], 'big')
            if length < 2 or at + length + 1 > len(data) or marker == 0xda:
                return None
            if marker in {0xc0, 0xc1, 0xc2} and length >= 8:
                height, width = struct.unpack('>HH', data[at + 4:at + 8])
                break
            at += length + 1
        else:
            return None
        mime = 'image/jpeg'
    else:
        return None
    return mime if 0 < width <= 4096 and 0 < height <= 4096 and width * height <= 12_000_000 else None


def text_tag(tags, name):
    return str(tags.get(name) or '').strip()[:512]


def number_tag(value):
    match = re.match(r'^\s*(\d{1,4})(?:/\d+)?\s*$', value)
    return int(match[1]) if match and int(match[1]) else None


def protected_mp4(fd, file_size):
    """Inspect sample-entry box types without loading movie metadata or media data."""
    pending = [(0, file_size, 0)]
    containers = (b'moov', b'trak', b'mdia', b'minf', b'stbl', b'stsd')
    visited = 0
    try:
        while pending:
            offset, end, depth = pending.pop()
            for kind, body, stop in music_native.read_mp4_boxes(fd, offset, end):
                visited += 1
                if visited > 8192:
                    return True
                if depth == len(containers):
                    if kind in {b'enca', b'encv', b'drms', b'drmi'}:
                        return True
                elif kind == containers[depth]:
                    body += 8 if kind == b'stsd' else 0
                    if body > stop:
                        return True
                    pending.append((body, stop, depth + 1))
    except ValueError:
        return True
    return False


def inspect_audio(fd, relative, info, probe, extractor):
    path = Path(relative)
    demux, mime, allowed = FORMATS[path.suffix.lower()]
    common = ['-v', 'error', '-max_alloc', '33554432', '-protocol_whitelist', 'file',
              '-probesize', '4194304', '-analyzeduration', '3000000', '-f', demux]
    source = '/dev/fd/' + str(fd)
    doc = {}
    if probe:
        fields = ('stream=index,codec_type,codec_name,codec_tag_string,width,height,duration:'
                  'stream_disposition=attached_pic:format=duration:'
                  'format_tags=title,artist,artists,album,album_artist,track,disc:'
                  'stream_tags=title,artist,artists,album,album_artist,track,disc')
        raw = bounded_output([probe, *common, '-show_entries', fields, '-of', 'json', source],
                             fd, 128 * 1024, 5)
        if raw:
            try:
                doc = json.loads(raw)
            except (ValueError, UnicodeError):
                pass
    native_art = None
    if not doc:
        doc, native_art = music_native.read(fd, path.suffix.lower(), info.st_size, bounded_output)
    streams = doc.get('streams', [])
    audio = next((s for s in streams if s.get('codec_type') == 'audio'), {})
    codec = audio.get('codec_name', '')
    playable = codec in allowed and audio.get('codec_tag_string') != 'enca'
    if playable and demux == 'mov':
        playable = not protected_mp4(fd, info.st_size)
    try:
        seconds = float(doc.get('format', {}).get('duration') or audio.get('duration'))
        duration = round(seconds * 1000) if math.isfinite(seconds) and 0 < seconds < 86400 * 365 else None
    except (ValueError, TypeError):
        duration = None
    if demux == 'wav':
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            with os.fdopen(os.dup(fd), 'rb') as source_file, wave.open(source_file, 'rb') as wav:
                width = wav.getsampwidth()
                size = wav.getnframes() * wav.getnchannels() * width
                playable = (wav.getcomptype() == 'NONE' and wav.getnchannels() in {1, 2}
                            and width in {1, 2, 3, 4} and wav.getframerate() > 0
                            and 0 < size <= info.st_size - source_file.tell())
                if playable:
                    duration = round(1000 * wav.getnframes() / wav.getframerate())
                    codec = ('pcm_u8', 'pcm_s16le', 'pcm_s24le', 'pcm_s32le')[width - 1]
        except (EOFError, wave.Error):
            playable = False
    tags = {key.casefold(): value for owner in (audio, doc.get('format', {}))
            for key, value in owner.get('tags', {}).items()}
    artist = text_tag(tags, 'artists') or text_tag(tags, 'artist')
    artists = list(dict.fromkeys(x.strip() for x in re.split(r'[;\x00]', artist) if x.strip()))[:32] or ['Unknown Artist']
    album_artist = text_tag(tags, 'album_artist') or artists[0]
    folder = path.parent
    # Disc subdirectories under one release share an album when explicitly tagged.
    tagged_album = text_tag(tags, 'album')
    album_folder = folder.parent if tagged_album and re.fullmatch(r'(?:disc|disk|cd)[\s._-]*\d+', folder.name, re.I) else folder
    album = tagged_album or (folder.name if folder.as_posix() != 'knowledge/music' else 'Unknown Album')
    reason = '' if playable else 'The audio is corrupt, protected, or uses a codec unsupported by this player.'
    art = native_art
    for stream in streams:
        if (stream.get('disposition', {}).get('attached_pic') and stream.get('codec_name') in {'mjpeg','png'}
                and 0 < stream.get('width', 0) <= 4096 and 0 < stream.get('height', 0) <= 4096):
            if extractor:
                art = bounded_output([extractor, *common, '-i', source, '-map', f"0:{int(stream['index'])}",
                                      '-c', 'copy', '-frames:v', '1', '-f', 'image2pipe', 'pipe:1'],
                                     fd, ART_LIMIT, 5)
            break
    record = dict(title=text_tag(tags, 'title') or path.stem, artist='; '.join(artists),
                  artists=json.dumps(artists, ensure_ascii=False), album=album, album_artist=album_artist,
                  album_id=name_id(album_folder.as_posix(), album, album_artist), disc_number=number_tag(text_tag(tags, 'disc')),
                  track_number=number_tag(text_tag(tags, 'track')), codec=codec, duration_ms=duration,
                  mime=mime, playable=int(playable), reason=reason, probe_revision=PROBE_REVISION)
    return record, art
