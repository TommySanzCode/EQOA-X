"""Check EE texture-level commands for the disc's material inputs.

Uses the linked SUPPORT instructions for the setter, the hardware cache
description, the sampler registers and the final pass. Does not emulate
VRAM residency, texture rasterization, or floating point exceptions.
"""
import argparse
from collections import Counter
import json
import mmap
import struct
from pathlib import Path

from check_wrap import require, MATERIAL, PACKET, RASTER, PASS, BUILD05
from lod_probe import LAB, STEMS
from material_lod import emit_counts, mesh_rows
from verify_release import digest
from tools.pose_oracle import BASE, Word, PoseEE, real

SETTER, INFO, BIND = 0x818dc8, 0x82af80, 0x82b280
CACHE, SURFACE, DESCRIPTOR = 0x30000, 0x40000, 0x50000


def mip_count(w, h, n):
    return min(n, max(0, min(w, h).bit_length() - 4))


def times_sixteen(bias):
    scaled = struct.unpack('<f', struct.pack('<f', bias * -127.))[0]
    return (int(scaled) + 128) % 256 - 128


def ee_cases(shapes, biases):
    m = PoseEE()
    m.words = {pc:Word.unpack_from(m.image, pc - BASE)[0] for start, end in
               [(SETTER, 0x818de8), (PASS, 0x819680), (0x8252f0, 0x8252fc), (INFO, 0x82b5d4)]
               for pc in range(start, end, 4)}
    m.store(MATERIAL + 8, 2)
    m.store(MATERIAL + 12, 3)
    m.store(RASTER + 0x448c, 1)
    total = 0
    for fmt in (0, 1):
        m.store(SURFACE+0x10, fmt)
        m.store(SURFACE+0x28, 16 if fmt == 0 else 256)
        m.store(SURFACE+0x34, 2)
        for w, h, n in sorted(shapes):
            m.store(SURFACE + 8, w)
            m.store(SURFACE + 12, h)
            m.store(SURFACE + 0x40, n)
            m.mem[DESCRIPTOR:DESCRIPTOR+128] = bytes(128)
            require(m.run(INFO, CACHE, SURFACE, DESCRIPTOR) == 0, 'CalcCacheInfo failed')
            require(m.read(DESCRIPTOR + 0x14) == 20 - fmt, 'Surface format')
            levels = mip_count(w, h, n)
            require(m.read(DESCRIPTOR + 0x1c) == levels, (w,h,n, 'cache levels'))
            if not levels:
                continue
            for value in sorted(biases):
                for i in (0, 1):
                    # At 0x81fff0 the material's first pass begins at +0x30.
                    # Passes are 0x90 bytes apart. The output DMA packet is
                    # a different buffer copied at 0x819404..0x819450.
                    slot = MATERIAL + 0x30 + 0x90*i
                    m.store(slot+4, 1 | 8*i)
                    m.store(MATERIAL+0x20, 0)
                    require(m.run(SETTER, MATERIAL, i, f12=value) == 0 and
                            real(m.read(slot + 0x34)) == value and m.read(MATERIAL+0x20)==1,
                            'SetLayerTextureLODBias')
                    m.store(slot + 0x60, -1, 16)
                    m.store(PACKET + 0x60, -1, 16)
                    require(m.run(BIND, CACHE, SURFACE, DESCRIPTOR, slot) == 0, 'Set')
                    require(m.run(PASS, MATERIAL, i, RASTER, PACKET) == 0, 'ConstructTextPass')
                    at = PACKET + 0x60
                    expected = ((times_sixteen(value) & 0xffffffff) << 32) | ((levels-1) << 2)
                    expected |= 0x140 if i else 0x160
                    require(m.read(at, 8) == expected and m.read(at+8,8) == 0x14 and
                            m.read(at, 16) == m.read(slot+0x60, 16), (w,h,n,value,i,'TEX1_1'))
                    total += 1
    return total


def layers(stem, export, receipt, directory=BUILD05):
    name = stem + '.geo'
    geo = directory / name
    lod = export / (stem + '.lod')
    require(receipt['checked'][name] == digest(geo) and receipt['checked'][lod.name] == digest(lod),
            'Expected verified geometry and layer values')
    with geo.open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as a:
        prev, prev_at = None, None
        for row, (value,) in zip(mesh_rows(a), struct.iter_unpack('<f', lod.read_bytes()), strict=True):
            at, j, p, key, count, off, size, depth = row
            w,h = struct.unpack_from('<HH', a, p+20)
            tex, wrap, blend, layer, flags, raw = key
            require(not flags, 'Flag byte in use')
            if count and size:
                require(depth and mip_count(w,h,depth)==depth,(name,at,j,w,h,depth))
                yield (at, j, p, (w,h,depth), value, wrap, blend, layer, tex,
                       prev if at == prev_at else None)
            prev, prev_at = wrap, at


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path, nargs='?', default=LAB/'lod107')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    receipt = json.loads((args.export/'receipt.json').read_text())
    shapes, biases = Counter(), Counter()
    rules = Counter()
    for name in STEMS:
        for at, j, p, shape, bias, wrap, blend, layer, tex, prev in layers(name,args.export,receipt):
            shapes[shape] += 1
            biases[bias] += 1
            if shape[2] > 1:
                rules[wrap, blend, prev if layer else None, times_sixteen(bias)] += 1
    require(emit_counts(biases)==receipt['counts'],'Different material histogram')
    cases = ee_cases(set(shapes)|{(128,128,8), (128,16,4), (8,64,4), (32,64,7)}, set(biases))
    control = {str(round(bias, 5)): dict(signed=times_sixteen(bias), layers=n,
               base_limit=round(2**(-times_sixteen(bias)/16), 5)) for bias,n in sorted(biases.items())}
    results = dict(shapes=len(shapes), passes=sum(biases.values()), biases=control, cases=cases,
                   rules=[[w,b,p,k,n] for (w,b,p,k),n in rules.most_common()])
    print(len(shapes), 'shapes,', len(biases),'values,', cases,'TEX1 packet checks')
    print('Most common wrap, blend, previous wrap, signed K, count', results['rules'][:10])
    if args.out:
        with args.out.open('x') as f:
            json.dump(results, f, indent=2)
            f.write('\n')


if __name__ == '__main__':
    main()
