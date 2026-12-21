"""Independent UDF bridge check for the supplied image. Read-only, one partition."""
import binascii
import json
import struct
from disc import ISO, ROOT, BLOCK


def require(condition, description):
    if not condition:
        raise ValueError(description)


def tag(data, expected, location):
    kind, version, check, _, _, crc, size, pos = struct.unpack_from('<HHBBHHHI', data)
    require((kind, version, pos) == (expected, 2, location), (kind, expected, pos, location))
    require((sum(data[:16])-check) % 256 == check, f'tag checksum {location}')
    require(16+size <= len(data) and binascii.crc_hqx(data[16:16+size], 0) == crc,
            f'descriptor CRC {location}')


def number(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def analyze(f, iso):
    def sector(lba):
        require(0 <= lba < iso['sectors'], f'bad LBA {lba}')
        f.seek(lba*BLOCK)
        return f.read(BLOCK)

    require([sector(i)[1:6] for i in (18,19,20)] == [b'BEA01',b'NSR02',b'TEA01'], 'VRS')
    anchor = sector(256)
    tag(anchor, 2, 256)
    backup = sector(iso['sectors']-1)
    tag(backup, 2, iso['sectors']-1)
    require(anchor[16:32] == backup[16:32], 'anchor mismatch')
    start = number(anchor, 20)
    pd, ld = sector(start+2), sector(start+3)
    tag(pd, 5, start+2)
    tag(ld, 6, start+3)
    partition = number(pd,188)
    require(number(ld,212) == BLOCK and ld[217:236] == b'*OSTA UDF Compliant', 'logical volume')
    require(ld[240:242] == b'\x02\x01' and number(ld,268) == 1, 'UDF 1.02, single map')
    fsd_pos = number(ld,252)
    fsd = sector(partition+fsd_pos)
    tag(fsd, 256, fsd_pos)
    files, folders = {}, {}
    visited = set()

    def walk(icb, path):
        require(icb not in visited, f'duplicate ICB {icb}')
        visited.add(icb)
        fe = sector(partition+icb)
        tag(fe, 261, icb)
        size = struct.unpack_from('<Q',fe,56)[0]
        require(fe[34] & 7 == 0 and number(fe,172) == 8, 'expected a single short allocation')
        n, extent = struct.unpack_from('<II',fe,176+number(fe,168))
        require(n == size and path not in files and path not in folders, f'bad file extent {path}')
        if fe[27] == 5:
            files[path] = dict(sector=partition+extent, size=size, icb=icb)
            return
        require(fe[27] == 4 and n <= BLOCK, 'expected a small directory')
        folders[path] = icb
        data = sector(partition+extent)[:n]
        p = 0
        while p < n:
            rec = data[p:]
            tag(rec, 257, extent)
            length = rec[19]
            begin = 38+int.from_bytes(rec[36:38], 'little')
            p += (begin+length+3) & ~3
            if rec[18] & 8:
                continue
            require(not rec[18] & 4 and rec[begin] in (8,16), 'unexpected FID encoding')
            name = rec[begin+1:begin+length].decode('utf-16-be' if rec[begin] == 16 else 'latin1')
            walk(number(rec,24), f'{path}/{name}' if path else name)
        require(p == n, 'directory consumption')

    walk(number(fsd,404), '')
    expected = {r['path']:(r['sector'],r['size']) for r in iso['files']}
    actual = {k.upper():(r['sector'],r['size']) for k,r in files.items()}
    require(len(actual)==len(files) and actual==expected, 'UDF and ISO files differ')
    require({p.upper() for p in folders if p} == {d['path'] for d in iso['directories']}, 'directories')
    gaps = []
    last = None
    for lba, size in sorted(actual.values()):
        if last is not None and lba != last:
            require(lba > last, 'overlapping extents')
            f.seek(last*BLOCK)
            left = (lba-last)*BLOCK
            while left:
                count = min(4<<20, left)
                require(f.read(count) == bytes(count), 'nonzero inter-file gap')
                left -= count
            gaps.append(dict(first=last, blocks=lba-last, all_zero=True))
        last = lba+(size+BLOCK-1)//BLOCK
    return dict(format='ISO 9660 / UDF 1.02', partition=partition, iso_sha256=iso['sha256'],
                file_count=len(files), directory_count_including_root=len(folders),
                same_case=sum(k in expected for k in files), same_size_and_lba=len(files),
                inter_file_gaps=gaps, directories=folders, files=files)


if __name__ == '__main__':
    with ISO.open('rb') as src:
        report = analyze(src, json.loads((ROOT/'analysis/disc.json').read_text('utf8')))
    (ROOT/'analysis/udf.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print({k:v for k,v in report.items() if k not in ('directories','files')})
