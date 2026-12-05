"""Offline metadata fallbacks. All reads use the already-pinned audio descriptor."""
import os
from pathlib import Path
import struct
import time
from xml.etree import ElementTree

ART_LIMIT = 2 * 1024**2
TAG_LIMIT = 128 * 1024


def apple_audio(fd, bounded_output):
    afinfo = '/usr/bin/afinfo'
    if not Path(afinfo).is_file():
        return {}, {}
    xml = bounded_output([afinfo, '-x', '-i', '/dev/fd/'+str(fd)], fd, TAG_LIMIT, 5)
    if not xml or b'<!DOCTYPE' in xml:
        return {}, {}
    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        return {}, {}
    track = root.find('.//{*}tracks/{*}track')
    if track is None:
        return {}, {}
    names = {'track number':'track', 'disc number':'disc', 'album artist':'album_artist'}
    tags = {}
    for tag in track.findall('./{*}info_dict/{*}entry'):
        key = tag.get('key','').casefold()
        tags[names.get(key,key)] = (tag.text or '')[:512]
    codec = track.findtext('{*}format_type', '').strip()
    codec = {'.mp3':'mp3','aach':'aac','aacp':'aac','aacl':'aac','aace':'aac'}.get(codec, codec)
    return {'codec_type':'audio','codec_name':codec,'duration':track.findtext('{*}duration')}, tags


def read_mp4_boxes(fd, start, end):
    """Yield box type and payload boundaries; never expand a box into memory."""
    for _ in range(8192):
        if start == end:
            return
        header = os.pread(fd, min(16, end-start), start)
        if len(header) < 8:
            raise ValueError('Incomplete MP4 box')
        size, name = struct.unpack('>I4s', header[:8])
        hlen = 8
        if size == 1:
            if len(header) < 16:
                raise ValueError('Incomplete MP4 length')
            size = int.from_bytes(header[8:16], 'big')
            hlen = 16
        if size == 0:
            size = end-start
        if not hlen <= size <= end-start:
            raise ValueError('Invalid MP4 box length')
        yield name, start+hlen, start+size
        start += size
    raise ValueError('Too many MP4 boxes')


def mp4_metadata(fd, size):
    tags, cover = {}, None
    names = {b'aART':'album_artist', b'trkn':'track', b'disk':'disc', b'covr':'artwork'}
    loops = 0
    # iTunes-style metadata lives in moov/udta/meta/ilst or moov/meta/ilst.
    pending = [(0,size,'root')]
    while pending:
        start, end, parent = pending.pop()
        for kind, body, stop in read_mp4_boxes(fd,start,end):
            loops += 1
            if loops > 8192:
                return tags, cover
            if parent=='root' and kind==b'moov':
                pending.append((body,stop,'movie'))
            elif parent=='movie' and kind==b'udta':
                pending.append((body,stop,'user'))
            elif parent in {'user','movie'} and kind==b'meta' and stop-body >= 4:
                pending.append((body+4,stop,'meta'))
            elif parent=='meta' and kind==b'ilst':
                pending.append((body,stop,'list'))
            elif parent=='list' and kind in names:
                pending.append((body,stop,names[kind]))
            elif kind==b'data' and parent in names.values() and stop-body>=8:
                count = stop-body-8
                if parent=='artwork' and 0<count<=ART_LIMIT:
                    cover = os.pread(fd,count,body+8)
                elif 0<count<=4096 and parent!='artwork':
                    data = os.pread(fd,count,body+8)
                    if parent=='album_artist':
                        tags[parent] = data.decode('utf-8','replace').strip('\0')
                    elif len(data)>=4:
                        tags[parent] = str(int.from_bytes(data[2:4],'big'))
    return tags, cover


def synchsafe(data):
    if len(data)!=4 or any(x>127 for x in data):
        raise ValueError('Invalid ID3 length')
    return (data[0]<<21) | (data[1]<<14) | (data[2]<<7) | data[3]


def id3_metadata(fd, size):
    tags, cover = {}, None
    header = os.pread(fd,10,0)
    if len(header)<10 or header[:3]!=b'ID3' or header[3] not in (3,4) or header[5]!=0:
        return tags, cover
    end = min(size,10+synchsafe(header[6:]))
    offset = 10
    names = {b'TPE2':'album_artist',b'TPOS':'disc',b'TRCK':'track'}
    for _ in range(2048):
        if offset+10>end:
            break
        frame = os.pread(fd,10,offset)
        if len(frame)!=10 or not frame[0]:
            break
        length = synchsafe(frame[4:8]) if header[3]==4 else int.from_bytes(frame[4:8],'big')
        offset += 10
        if length<=0 or length>end-offset:
            break
        if not frame[9] and frame[:4] in names and length<=4096:
            value = os.pread(fd,length,offset)
            encodings = ('latin1','utf-16','utf-16-be','utf-8')
            if value and value[0]<4:
                tags[names[frame[:4]]] = value[1:].decode(encodings[value[0]],'replace').strip('\0')
        if frame[:4]==b'APIC' and not frame[9] and length<=ART_LIMIT+2048:
            value = os.pread(fd,length,offset)
            mime_end = value.find(b'\0',1,128)
            if mime_end>0 and len(value)>mime_end+2 and value[mime_end+1] in (0,3):
                desc = mime_end+2
                unit = 2 if value[0] in (1,2) else 1
                for at in range(desc,min(desc+2048,len(value)-unit+1),unit):
                    if value[at:at+unit] == b'\0'*unit:
                        cover = value[at+unit:]
                        break
        offset += length
    return tags, cover


def vorbis_comments(data):
    def length(at):
        if at+4>len(data):
            raise ValueError('Incomplete Vorbis comment')
        return int.from_bytes(data[at:at+4],'little')
    tags = {}
    pos = 4+length(0)
    count = length(pos)
    pos += 4
    for _ in range(min(count,2048)):
        n = length(pos)
        pos += 4
        if pos+n>len(data):
            raise ValueError('Invalid Vorbis comment')
        if n<=4096:
            key, _, value = data[pos:pos+n].decode('utf-8','replace').partition('=')
            key = {'albumartist':'album_artist','tracknumber':'track','discnumber':'disc'}.get(key.casefold(),key.casefold())
            if key in {'title','album','artist','album_artist','track','disc'}:
                tags[key] = tags[key]+';'+value if key=='artist' and key in tags else value
        pos += n
    return tags


def flac_metadata(fd, size):
    tags, art = {}, None
    if os.pread(fd,4,0)!=b'fLaC':
        return tags, art
    offset = 4
    for _ in range(1024):
        header = os.pread(fd,4,offset)
        if len(header)!=4:
            break
        kind,n = header[0]&127,int.from_bytes(header[1:],'big')
        offset += 4
        if n>size-offset:
            break
        if kind==4 and n<=TAG_LIMIT:
            tags.update(vorbis_comments(os.pread(fd,n,offset)))
        if kind==6 and 32<=n<=ART_LIMIT+2048:
            data=os.pread(fd,n,offset)
            picture_type,mime_len=struct.unpack_from('>II',data)
            desc_pos=8+mime_len
            if picture_type in (0,3) and desc_pos+4<=len(data):
                dims=desc_pos+4+int.from_bytes(data[desc_pos:desc_pos+4],'big')
                if dims+20<=len(data):
                    length=int.from_bytes(data[dims+16:dims+20],'big')
                    if length==len(data)-dims-20 and length<=ART_LIMIT:
                        art=data[dims+20:]
        if header[0]&128:
            break
        offset+=n
    return tags,art


def adts_stream(fd, size):
    rates = (96000,88200,64000,48000,44100,32000,24000,22050,16000,12000,11025,8000,7350)
    duration, frames = 0.0, 0
    deadline=time.monotonic()+5
    with os.fdopen(os.dup(fd),'rb') as stream:
        stream.seek(0)
        header=stream.read(10)
        if header[:3]==b'ID3':
            stream.seek(10+synchsafe(header[6:10]))
        else:
            stream.seek(0)
        while stream.tell()<size:
            if frames%1024==0 and time.monotonic()>deadline:
                return {}
            head=stream.read(7)
            if len(head)!=7 or head[0]!=255 or head[1]&0xf6!=0xf0:
                return {}
            index=(head[2]>>2)&15
            length=((head[3]&3)<<11)|(head[4]<<3)|(head[5]>>5)
            if index>=len(rates) or length<7 or stream.tell()+length-7>size:
                return {}
            duration+=1024*(1+(head[6]&3))/rates[index]
            frames+=1
            stream.seek(length-7,1)
    return {'codec_type':'audio','codec_name':'aac','duration':duration} if frames else {}


def ogg_stream(fd, size):
    # Read bounded identification/comment packets; seek over subsequent audio.
    codec, rate, preskip, tags = '', 0, 0, {}
    serial, last, seq = None, None, 0
    packet = bytearray()
    packet_no = 0
    deadline=time.monotonic()+5
    with os.fdopen(os.dup(fd),'rb') as stream:
        stream.seek(0)
        while stream.tell()<size:
            if seq%64==0 and time.monotonic()>deadline:
                return {},{}
            page=stream.read(27)
            if len(page)!=27 or page[:5]!=b'OggS\0':
                return {},{}
            flags=page[5]
            granule, stream_id, page_seq=struct.unpack_from('<QII',page,6)
            if serial is None:
                if not flags&2:
                    return {},{}
                serial=stream_id
            if stream_id!=serial or page_seq!=seq:
                return {},{}
            seq+=1
            lace=stream.read(page[26])
            if len(lace)!=page[26] or stream.tell()+sum(lace)>size:
                return {},{}
            if packet_no>=2:
                stream.seek(sum(lace),1)
            else:
                data=stream.read(sum(lace))
                pos=0
                for n in lace:
                    packet+=data[pos:pos+n]
                    pos+=n
                    if len(packet)>TAG_LIMIT:
                        return {},{}
                    if n==255:
                        continue
                    if packet_no==0:
                        if packet.startswith(b'OpusHead') and len(packet)>=19:
                            codec,rate,preskip='opus',48000,int.from_bytes(packet[10:12],'little')
                        elif packet.startswith(b'\x01vorbis') and len(packet)>=30:
                            codec,rate='vorbis',int.from_bytes(packet[12:16],'little')
                        else:
                            return {},{}
                    elif packet.startswith(b'OpusTags') or packet.startswith(b'\x03vorbis'):
                        tags=vorbis_comments(packet[8:] if codec=='opus' else packet[7:])
                    packet.clear()
                    packet_no+=1
                    if packet_no==2:
                        break
            if flags&4:
                last=granule
    if not rate or last is None or last >= 2**63 or last<=preskip:
        return {},{}
    return {'codec_type':'audio','codec_name':codec,'duration':(last-preskip)/rate},tags


def read(fd, suffix, size, bounded_output):
    """Return a probe-compatible stream, tags and optional local cover bytes."""
    audio,tags = ({},{})
    cover=None
    try:
        if suffix=='.aac':
            audio=adts_stream(fd,size)
        elif suffix in {'.ogg','.opus'}:
            audio,tags=ogg_stream(fd,size)
        else:
            audio,tags=apple_audio(fd,bounded_output)
        extra={}
        if suffix=='.mp3':
            extra,cover=id3_metadata(fd,size)
        elif suffix=='.m4a':
            extra,cover=mp4_metadata(fd,size)
        elif suffix=='.flac':
            extra,cover=flac_metadata(fd,size)
        tags.update(extra)
    except (OSError,ValueError,struct.error):
        pass
    return {'streams':[audio] if audio else [],'format':{'tags':tags}},cover
