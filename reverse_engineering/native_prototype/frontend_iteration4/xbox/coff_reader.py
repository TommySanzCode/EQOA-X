from pathlib import Path
import struct,hashlib
def sha(data):return hashlib.sha256(data).hexdigest()
def require(condition,message):
    if not condition:raise ValueError(message)
def coff(path):
    data = Path(path).read_bytes()
    machine, count, _, symbols_at, n, opt, _ = struct.unpack_from('<HHIIIHH', data)
    require(machine == 0x14c and opt == 0 and 0 < count and 20+40*count <= len(data), 'COFF profile')
    strings = symbols_at + 18*n; string_bytes = struct.unpack_from('<I', data, strings)[0]
    require(strings+string_bytes <= len(data), 'COFF string bound')
    symbols = {}; i = 0
    while i < n:
        at = symbols_at+18*i; name = data[at:at+8]
        if name[:4] == bytes(4):
            start = strings+struct.unpack('<I', name[4:])[0]
            require(strings+4 <= start < strings+string_bytes, 'COFF name bound')
            name = data[start:data.index(b'\0', start, strings+string_bytes)]
        else:
            name = name.split(b'\0')[0]
        value, section, typ, storage, aux = struct.unpack_from('<IhHBB', data, at+8)
        symbols[i] = {'name': name.decode('ascii'), 'value': value, 'section': section, 'type': typ}
        i += 1+aux
    sections = {}
    for i in range(1, count+1):
        at = 20+40*(i-1); name = data[at:at+8].split(b'\0')[0].decode('ascii')
        _, _, size, raw, reloc, _, nr, _, flags = struct.unpack_from('<IIIIIIHHI', data, at+8)
        require((not raw or raw+size <= len(data)) and (not nr or reloc+10*nr <= len(data)), 'COFF section bound')
        fixups = []
        for j in range(nr):
            pos, sym, typ = struct.unpack_from('<IIH', data, reloc+10*j)
            require(pos+4 <= size and sym in symbols and typ in (6, 20), 'COFF relocation profile')
            fixups.append({'offset': pos, 'symbol': symbols[sym], 'type': typ,
                           'addend': struct.unpack_from('<I', data, raw+pos)[0]})
        sections[i] = {'name': name, 'size': size, 'raw': raw, 'flags': flags, 'fixups': fixups,
                       'body': data[raw:raw+size] if raw else b''}
    return {'path': str(path), 'sha256': sha(data), 'sections': sections, 'symbols': symbols}

