"""Edit selected Naninovel entries inside one verified UnityFS build."""
import re
import struct
import lz4.block as lz

def rewrite(data, replacements):
    text = data.decode('utf8')
    script = 'naninovel script' in text[:160]
    for key, value in replacements.items():
        if script:
            pattern = r'(?m)(^# ' + re.escape(key) + r'\n(?:;[^\n]*\n)*)([^\n]+(?:\n(?!# |;)[^\n]+)*)'
            text, count = re.subn(pattern, lambda m: m[1]+value, text)
        else:
            text, count = re.subn('(?m)^'+re.escape(key)+':.*$', lambda m:key+': '+value,text)
        if count != 1:
            raise ValueError(key)
    # Keep object offsets unchanged. Only discard non-executable translator notes if needed.
    if len(text.encode()) > len(data):
        text = re.sub(r'(?m)^; (?!Chinese \(S\))[^\n]*\n','',text)
    if len(text.encode()) > len(data):
        raise ValueError('Translation too long')
    return text.encode().ljust(len(data), b'\n')

def compress(data):
    return lz.compress(bytes(data), mode='high_compression', compression=10, store_size=False)

def rebuild(d, edits):
    packed, raw = struct.unpack_from('>II',d,40)
    hdr = bytearray(lz.decompress(d[64:64+packed], raw))
    head = pos = (64+packed+15) & ~15
    offset = 0
    blocks = []
    # Only inflate blocks intersecting the Russian TextAssets.
    for j in range(struct.unpack_from('>I',hdr,16)[0]):
        index = 20 + j*10
        size,z,flag = struct.unpack_from('>IIH',hdr,index)
        if any(loc < offset+size and loc+length > offset for loc,length,_ in edits):
            if flag != 2:
                raise ValueError('Unexpected block type')
            buf = bytearray(lz.decompress(d[pos:pos+z],size))
            blocks.append((offset,pos,z,index,buf))
        pos += z
        offset += size
    for loc,length,changes in edits:
        pieces = [(b,max(0,loc-o),min(len(b),loc+length-o))
                  for o,_,_,_,b in blocks if o < loc+length and o+len(b)>loc]
        data = b''.join(b[i:j] for b,i,j in pieces)
        if len(data)!=length:
            raise ValueError('Unexpected resource size')
        result = rewrite(data, changes)
        for b,i,j in pieces:
            b[i:j],result = result[:j-i],result[j-i:]
    body = bytearray()
    last = head
    for _,pos,z,index,buf in blocks:
        blob = compress(buf)
        struct.pack_into('>I',hdr,index+4,len(blob))
        body.extend(memoryview(d)[last:pos])
        body.extend(blob)
        last = pos+z
    body.extend(memoryview(d)[last:])
    info = compress(hdr)
    header = bytearray(d[:64]+info)
    header += bytes(-len(header)%16)
    struct.pack_into('>QI',header,32,len(body)+len(header),len(info))
    body[:0] = header
    return body
