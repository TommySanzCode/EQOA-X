"""Join PS2 ESF materials to existing Xbox surfaces, with explicit ambiguity counts.

Read only. Geometry stays byte-identical. The key is the subset of the original
layer stored by the Xbox exporter. Count an unambiguous value only when every
matching source layer agrees, even across archives. Record the original float
separately for layers with and without multiple levels.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
import math
import mmap
from pathlib import Path
import sqlite3
import struct

from check_wrap import ROOT, BUILD05, require
from tools.asset_formats import open_archive

DEF_BIAS = struct.unpack('<f', struct.pack('<f', 0.8))[0]


def sources():
    result = defaultdict(set)
    counts, flags = Counter(), Counter()
    addr = (ROOT / 'assets/frontiers.sqlite').as_uri() + '?mode=ro'
    with closing(sqlite3.connect(addr, uri=True)) as db:
        archives = db.execute('select id,path,stored_size,stored_sha256,logical_sha256 '
                              'from archive where id in (select distinct id from object where kind=4352)')
        for aid, path, size, sha, logical in archives:
            meta = dict(path=path, size=size, sha256=sha)
            with open_archive(ROOT / 'extracted', meta) as (data, _):
                require(hashlib.sha256(data).hexdigest() == logical, 'Unexpected expanded data')
                rows = db.execute('select version,payload,end_pos from object where id=? and kind=4352',
                                  (aid,))
                for version, pos, end in rows:
                    require(0 <= version <= 3, 'Unsupported material version')
                    count, = struct.unpack_from('<I', data, pos)
                    tint = data[pos+8:pos+12] if version > 2 else bytes(4)
                    p = pos + 4 + 4 * (version > 1) + 4 * (version > 2)
                    require(p + count * 68 == end and 1 <= count <= 64, 'Layer range')
                    for layer in range(count):
                        flags_raw, tex, wrap, blend = struct.unpack_from('<4I', data, p)
                        uv = struct.unpack_from('<9f', data, p+20)
                        a, b, c, d, x, y = (uv[k] for k in (0, 1, 3, 4, 6, 7))
                        if a == d == 0:
                            a = d = 1.
                        rate = data[p+60:p+68]
                        value = struct.unpack_from('<f', data, p+56)[0] if version else DEF_BIAS
                        require(math.isfinite(value), 'Infinite or NaN layer bias')
                        # worlds.rs Pack::mesh writes these exact integer fields and floats.
                        key = (tex, wrap & 255, blend & 255, layer, flags_raw & 255,
                               data[p+16:p+20] + tint + struct.pack('<6f', a, b, c, d, x, y) + rate)
                        result[key].add(value)
                        counts[value] += 1
                        flags[flags_raw] += 1
                        p += 68
    return result, counts, flags


def mesh_rows(data):
    at = 0
    while at < len(data):
        nv, ni, passes, skin = struct.unpack_from('<4I', data, at)
        start = at + 16 + nv * (36 if skin else 28)
        index = start + 72 * passes
        end = index + ((2 * ni + 3) & ~3)
        require(nv <= 65535 and skin <= 1 and end <= len(data), 'Bad mesh')
        for p in range(start, index, 72):
            first, count, tex, off, size = struct.unpack_from('<5I', data, p)
            require(first + count <= ni, 'Bad triangle range')
            key = (tex, data[p+25], data[p+26], data[p+28], data[p+31], data[p+32:p+72])
            yield at, (p - start) // 72, p, key, count, off, size, data[p+24]
        at = end

def emit_counts(counts):
    return {format(x, '.7g') if isinstance(x, float) else str(x): n
            for x, n in sorted(counts.items())}


def scan(directory):
    source, original, flags = sources()
    totals, used, mipped, levels, patterns, base_keys = (Counter() for _ in range(6))
    rows, witnesses = {}, []
    variants = defaultdict(set)
    for stem in ['actors', 'sky'] + ['w'+str(i) for i in range(7)]:
        counts = Counter()
        with (directory / (stem + '.geo')).open('rb') as geo, \
                mmap.mmap(geo.fileno(), 0, access=mmap.ACCESS_READ) as data:
            for at, layer, p, key, count, off, size, depth in mesh_rows(data):
                vals = source.get(key, set())
                tex = key[0]
                counts['total'] += 1
                if not size or not count:
                    counts['empty'] += 1
                    continue
                levels[depth] += 1
                if len(vals) != 1:
                    counts['ambiguous' if vals else 'unmatched'] += 1
                    if len(witnesses) < 5:
                        witnesses.append([stem, at, layer, hex(tex), sorted(vals)])
                    continue
                value, = vals
                used[value] += 1
                counts['matched'] += 1
                if depth > 1:
                    mipped[value] += 1
                    counts['mip'] += 1
                    if value != DEF_BIAS:
                        counts['nondefault_mip'] += 1
                    patterns[(value, key[1], key[2])] += 1
                    variants[tex].add(value)
                    base_keys[tex] += 1
        rows[stem] = dict(counts)
        totals.update(counts)
    return dict(original=emit_counts(original), flags=emit_counts(flags), source_layers=sum(original.values()),
                keys=len(source), varying_keys=sum(len(v)>1 for v in source.values()), sets=rows,
                totals=dict(totals), matched=emit_counts(used), mip=emit_counts(mipped),
                levels=emit_counts(levels), examples=witnesses, mip_textures=len(variants),
                mixed_mip_textures=sum(len(v)>1 for v in variants.values()),
                mixed_mip_layers=sum(base_keys[k] for k, v in variants.items() if len(v)>1),
                common=[[round(v,6),w,b,n] for (v,w,b),n in patterns.most_common(24)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, nargs='?', default=BUILD05)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = scan(args.data)
    if args.data.resolve() == BUILD05.resolve():
        require(result['totals']['total'] == 458030 and result['source_layers'] == 41459, 'Wrong inputs')
    for name in ('totals', 'matched', 'mip', 'levels', 'mixed_mip_layers', 'examples'):
        print(name, result[name])
    if args.out:
        with args.out.open('x') as f:
            json.dump(result, f, indent=2)
            f.write('\n')
