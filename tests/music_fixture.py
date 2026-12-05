"""Original generated PCM tones; no third-party recordings or dependencies."""
import io
from contextlib import closing
import math
import struct
import wave


def tone(seconds=12):
    data = io.BytesIO()
    with wave.open(data, 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b''.join(struct.pack('<h', int(2000 * math.sin(2 * math.pi * 220 * n / 8000)))
                                  for n in range(seconds * 8000)))
    return data.getvalue()


def populate(root):
    from scripts.index import db_connect
    (root / 'index').mkdir(parents=True, exist_ok=True)
    (root / 'knowledge/music/Field Notes').mkdir(parents=True, exist_ok=True)
    (root / 'knowledge/music/Field Notes/Morning Light.wav').write_bytes(tone())
    with closing(db_connect(root)) as con, con:
        con.execute("INSERT INTO files(path,name,size,modified_ns,kind) VALUES('knowledge/guide.txt','guide.txt',12,1,'knowledge')")
    (root / 'knowledge/guide.txt').write_text('Local guide.')
