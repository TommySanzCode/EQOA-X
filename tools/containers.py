"""Unpack Station UI and IOP images, retaining exact bytes, offsets and links."""
import csv
import hashlib
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET
from collections import Counter

from disc import ROOT

DISC = ROOT/'extracted'
ASSETS = ROOT/'assets'
OUT = ROOT/'analysis'


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.resolve().is_relative_to(ASSETS.resolve()):
        raise ValueError(path)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f'Existing file differs: {path}')
    else:
        with path.open('xb') as stream:
            stream.write(data)
    return hashlib.sha256(data).hexdigest()


def unpack_pak(data):
    cursor = 0
    seen = set()
    while cursor < len(data):
        name_size = struct.unpack_from('>I', data, cursor)[0]
        cursor += 4
        name = data[cursor:cursor+name_size].decode('ascii')
        if (not re.fullmatch(r'(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+(?:\.[A-Za-z0-9]+)?', name)
                or name.lower() in seen):
            raise ValueError(f'Bad PAK path {name}')
        seen.add(name.lower())
        cursor += name_size
        size = struct.unpack_from('>I', data, cursor)[0]
        cursor += 4
        if cursor+size > len(data):
            raise ValueError('Short PAK entry')
        yield name, cursor, data[cursor:cursor+size]
        cursor += size


def station():
    files = []
    module = (OUT/'modules/STATION.REL').read_bytes()
    refs = [r for r in json.loads((OUT/'linked.patches.json').read_text('utf8'))
            if r['module'] == 'STATION' and r['type'] in (2,6) and not r['symbol']]
    literals = []
    for m in re.finditer(rb'(?i)/?(?:data/ui/[a-z0-9_.]+\.xml|stationdata/[a-z0-9_./]+|station\.pak)\0', module):
        literals.append(dict(text=m[0][:-1].decode('ascii'), va=f'{0xc00000+m.start():08x}',
                             references=[f"{r['address']:08x}" for r in refs if r['addend']==m.start()]))
    for name, off, raw in unpack_pak((DISC/'STATION.PAK').read_bytes()):
        sha = write(ASSETS/'station'/name,raw)
        item = dict(name=name, offset=off, size=len(raw), sha256=sha,
                    station_literals=[r['va'] for r in literals if r['text'].lstrip('/').lower()==name.lower()])
        if name.lower().endswith('.xml'):
            try:
                tree = ET.fromstring(raw)
                item.update(root=tree.tag, grid=tree.attrib, elements=dict(Counter(n.tag for n in tree.iter())))
            except ET.ParseError as e:
                item['xml_error'] = str(e)
        files.append(item)
    names = {r['name'].lower() for r in files}
    unresolved = [r for r in literals if r['text'].lstrip('/').lower() not in names | {'station.pak'}]
    return dict(files=files, module_literals=literals, unmatched_literals=unresolved)


def romdir(data):
    if not (data.startswith(b'RESET\0') and data[16:23] == b'ROMDIR\0'):
        raise ValueError('No ROMDIR')
    table_size = struct.unpack_from('<I',data,28)[0]
    if table_size < 64 or table_size % 16 or table_size > len(data) or any(data[table_size-16:table_size]):
        raise ValueError('Invalid ROMDIR size or terminator')
    off = info = 0
    seen = set()
    for pos in range(0,table_size-16,16):
        raw, ext, size = struct.unpack_from('<10sHI',data,pos)
        name = raw.split(b'\0')[0].decode('ascii')
        if not re.fullmatch('[A-Z0-9_]+',name) or name in seen or off+size > len(data):
            raise ValueError('Bad ROMDIR member')
        seen.add(name)
        yield name, off, info, ext, data[off:off+size]
        info += ext
        off = (off+size+15) & ~15
    if info != struct.unpack_from('<I',data,44)[0] or off != (len(data)+15) & ~15:
        raise ValueError('ROMDIR extents do not cover image')


def irx(path, data):
    if data[:6] != b'\x7fELF\x01\x01' or struct.unpack_from('<H',data,18)[0] != 8:
        raise ValueError(path)
    entry, phoff = struct.unpack_from('<II',data,24)
    stride, count = struct.unpack_from('<HH',data,42)
    segments = [struct.unpack_from('<8I',data,phoff+i*stride) for i in range(count)]
    metadata, = [s for s in segments if s[0] == 0x70000080]
    load, = [s for s in segments if s[0] == 1]
    if load[1]+load[4] > len(data) or metadata[1]+metadata[4] > len(data):
        raise ValueError('IRX bounds')
    m = data[metadata[1]:metadata[1]+metadata[4]]
    if struct.unpack_from('<I',m,4)[0] != entry:
        raise ValueError(f'Entry mismatch: {path}')
    # An exported function at offset zero still has an R_MIPS_32 record.
    # Only an unrelocated zero ends the pointer table.
    shoff, = struct.unpack_from('<I',data,32)
    shsize,shcount = struct.unpack_from('<HH',data,46)
    relocated = set()
    for index in range(shcount):
        sh = struct.unpack_from('<10I',data,shoff+index*shsize)
        if sh[1] == 9:
            if sh[9] != 8 or sh[4]+sh[5]>len(data):
                raise ValueError('Bad IRX relocation section')
            for dest,info in struct.iter_unpack('<II',data[sh[4]:sh[4]+sh[5]]):
                if info & 255 == 2:
                    relocated.add(dest)
    tables = []
    for match in re.finditer(rb'\x00\x00[\xe0\xc0]\x41\x00{4}',data):
        p = match.start()
        if p%4 or not load[1] <= p < load[1]+load[4]-20:
            continue
        name = data[p+12:p+20].split(b'\0')[0]
        if not re.fullmatch(rb'[!-~]+',name):
            continue
        importing = data[p+2] == 0xe0
        record = dict(library=name.decode(), version_hex=data[p+8:p+10][::-1].hex(),
                      offset=p, kind='import' if importing else 'export', values=[])
        q = p+20
        limit = load[1]+load[4]
        while q+(8 if importing else 4) <= limit:
            a = struct.unpack_from('<I',data,q)[0]
            if a == 0 and (importing or (q-load[1]+load[2]) not in relocated):
                break
            if importing:
                b = struct.unpack_from('<I',data,q+4)[0]
                if a != 0x03e00008 or b>>16 != 0x2400:
                    record['partial'] = True
                    break
                record['values'].append(b & 0xffff)
                q += 8
            else:
                if q-load[1]+load[2] not in relocated:
                    raise ValueError(f'Unrelocated export in {path}')
                record['values'].append(f'{a:08x}')
                q += 4
        if q+4>limit or struct.unpack_from('<I',data,q)[0]:
            raise ValueError(f'Missing library terminator in {path}')
        tables.append(record)
    return dict(path=path, name=m[26:].split(b'\0')[0].decode('ascii'), version_hex=m[24:26][::-1].hex(),
                entry=f'{entry:08x}', file_bytes=len(data), load_bytes=load[4], memory_bytes=load[5],
                sha256=hashlib.sha256(data).hexdigest(), tables=tables)


def iop():
    modules = [irx(f.relative_to(DISC).as_posix(), f.read_bytes()) for f in sorted(DISC.rglob('*.IRX'))]
    images = []
    for src in sorted(DISC.rglob('*.IMG')):
        for name, offset, info, ext, raw in romdir(src.read_bytes()):
            sha = write(ASSETS/'iop'/src.stem/name,raw)
            images.append(dict(image=src.relative_to(DISC).as_posix(), name=name, offset=offset,
                               extinfo_offset=info, extinfo_bytes=ext, size=len(raw), sha256=sha))
            if raw.startswith(b'\x7fELF'):
                modules.append(irx(src.name+'/'+name,raw))
    with (OUT/'iop.tsv').open('w',encoding='utf8',newline='') as fp:
        fields = list(modules[0])[:-1] + ['imports','exports']
        writer = csv.DictWriter(fp,fields,delimiter='\t',extrasaction='ignore')
        writer.writeheader()
        for r in modules:
            libs = {k+'s':','.join(t['library'] for t in r['tables'] if t['kind']==k)
                    for k in ('import','export')}
            writer.writerow(dict(r,**libs))
    return dict(modules=modules, romdir=images)


def main():
    for name, report in [('station',station()),('iop',iop())]:
        (OUT/f'{name}.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
        print(name, {k:len(v) for k,v in report.items()})


if __name__ == '__main__':
    main()
