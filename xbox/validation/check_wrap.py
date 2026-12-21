"""Read-only Frontiers material oracle and Xbox surface census.

Run without arguments to check the frozen Build 05. Pass another EQOA/data
directory to inventory an export, and --uv for index-referenced UVs at t=0.
Compares register writes and data, not rasterized PS2 or Xbox pixels.
"""
import argparse
from collections import Counter
import mmap
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.pose_oracle import BASE, PoseEE, Word

BUILD05 = ROOT / 'xbox/dist/playtests/Build-05/EQOA/data'
SET, GET, PASS = 0x818b90, 0x818c70, 0x819238
MATERIAL, RASTER, PACKET = 0x1000, 0x10000, 0x20000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_ee():
    # Include the actual three-instruction Z buffer getter used by the pass.
    # PoseEE's loader checks the linked SUPPORT segment against the known hash.
    m = PoseEE()
    m.words = {p: Word.unpack_from(m.image, p - BASE)[0]
               for a, b in ((SET, 0x818ce0), (PASS, 0x819680), (0x8252f0, 0x8252fc))
               for p in range(a, b, 4)}
    m.store(MATERIAL + 12, 3)
    m.store(RASTER + 0x448c, 1)
    for mode, expected in enumerate((0, 1, 4, 5)):
        for layer in (0, 1):
            start = MATERIAL + 0x90 * layer
            # Start from the opposite wrap state and preserve unrelated flags.
            m.store(start + 0x34, 0x81 | ((3 - mode) << 1))
            m.store(MATERIAL + 0x20, 0)
            require(m.run(SET, MATERIAL, layer, mode) == 0, 'Setter failed')
            require(m.read(start + 0x34) == (0x81 | (mode << 1)) and
                    m.read(MATERIAL + 0x20) == 1, 'Layer flags or dirty bit')
            require(m.run(GET, MATERIAL, layer) == mode, 'Getter disagrees')
            for blend in range(5):
                m.store(start + 0x3c, blend)
                m.store(PACKET + 48, -1, 16)
                m.store(PACKET + 64, -1, 16)
                require(m.run(PASS, MATERIAL, layer, RASTER, PACKET) == 0, 'Pass failed')
                test, test_reg = struct.unpack_from('<QQ', m.mem, PACKET + 32)
                require(test_reg == 0x47 and test == (0x53001 if blend else 0x5080b), 'TEST_1')
                # Capture the complete source, destination, scaling and fixed
                # alpha bits, including passes that only write RGB on failure.
                rgb, alpha_reg = struct.unpack_from('<QQ', m.mem, PACKET + 48)
                alpha = (0x64, 0x48, 0x42, 0x44, 0x89)[blend] | (128 << 32)
                require((rgb, alpha_reg) == (alpha, 0x42), (mode, layer, blend, 'ALPHA_1', hex(rgb)))
                if not blend:
                    require((test & 1, (test >> 1) & 7, (test >> 4) & 255, (test >> 12) & 3)
                            == (1, 5, 128, 0), 'Alpha threshold or fail mode')
                # AD qword 4 contains the GS CLAMP_1 data then register ID.
                value, reg = struct.unpack_from('<QQ', m.mem, PACKET + 64)
                require((value, reg) == (expected, 8), (mode, layer, blend, value, reg))
        axes = ('repeat', 'clamp')
        print(f'EE mode {mode} -> CLAMP_1 {value:#x}, U {axes[value & 3]}, V {axes[value >> 2]}')
    for invalid in (-1, 4):
        old = m.read(MATERIAL + 0x34)
        m.store(MATERIAL + 0x20, 0)
        require(m.run(SET, MATERIAL, 0, invalid) == -1 and
                m.read(MATERIAL + 0x34) == old and m.read(MATERIAL + 0x20) == 0,
                'Invalid mode changed material')


def uv_excess(data, surface, vertices, stride, count, indices):
    """Distance outside [0,1] using the stored six coefficients, before scrolling."""
    first, n = struct.unpack_from('<2I', data, surface)
    a, b, c, d, e, f = struct.unpack_from('<6f', data, surface + 40)
    peak = 0.
    for i in set(struct.unpack_from(f'<{n}H', data, indices + 2 * first)):
        require(i < count, 'Out-of-range vertex')
        s, t = struct.unpack_from('<2f', data, vertices + i * stride + 12)
        u, v = s*a + t*c + e, s*b + t*d + f
        peak = max(peak, -u, u-1, -v, v-1)
    return peak


def geometry(path, inspect_uv):
    counts = Counter()
    meshes = outside = scrolling = 0
    peak = 0.
    worst = None
    with path.open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        at = 0
        while at < len(data):
            nv, ni, passes, skin = struct.unpack_from('<4I', data, at)
            require(nv <= 65535 and ni < 1000000 and passes < 65536 and skin <= 1, (path, at))
            stride = 36 if skin else 28
            surfaces = at + 16 + nv * stride
            indices = surfaces + passes * 72
            end = indices + ((ni * 2 + 3) & ~3)
            require(end <= len(data), (path, at, 'short mesh'))
            for p in range(surfaces, indices, 72):
                mode = data[p + 25]
                require(mode < 4, (path, p, 'wrap', mode))
                counts[mode] += 1
                if inspect_uv and mode == 3:
                    first, n, tex, _, size = struct.unpack_from('<5I', data, p)
                    require(first + n <= ni, (path, p, 'bad index range'))
                    if not size or not n:
                        continue
                    scrolling += int(any(struct.unpack_from('<2f', data, p + 64)))
                    excess = uv_excess(data, p, at + 16, stride, nv, indices)
                    outside += int(excess > .001)
                    if excess > peak:
                        peak, worst = excess, (at, (p - surfaces) // 72, hex(tex))
            at = end
            meshes += 1
    print(path.name, meshes, 'meshes', dict(sorted(counts.items())))
    if inspect_uv and counts[3]:
        print('  mode 3 beyond 0.001:', outside, 'scrolling:', scrolling,
              'peak:', peak, 'worst (mesh offset, pass, texture):', worst)
    return meshes, counts


def synthetic(directory):
    # Synthetic records are a separate convention. In Build 05, 1 was
    # written to request a full clamp, not read from an ESF mesh layer.
    counts = Counter()
    for name, stride, offset in [('actors.pfi', 96, 24), ('bolt.mat', 72, 0)] + [
            (f'w{i}.evt', 256, 128) for i in range(7)]:
        data = (directory / name).read_bytes()
        require(len(data) % stride == 0, (name, 'bad record size'))
        counts.update(data[offset + 25::stride])
    sky = (directory / 'sky.idx').read_bytes()
    require(sky[:4] == b'XS01' and len(sky) >= 44 + 9 * 72, 'Sky layout')
    counts.update(sky[44 + 25:44 + 8 * 72:72])
    counts[sky[-72 + 25]] += 1
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, nargs='?', default=BUILD05)
    parser.add_argument('--uv', action='store_true')
    args = parser.parse_args()
    check_ee()
    meshes, counts = 0, Counter()
    for stem in ['actors', 'sky'] + [f'w{i}' for i in range(7)]:
        n, bins = geometry(args.data / (stem + '.geo'), args.uv)
        meshes += n
        counts.update(bins)
    extra = synthetic(args.data)
    print('Total:', meshes, 'meshes', dict(counts), 'synthetic records', dict(extra))
    if args.data.resolve() == BUILD05.resolve():
        require(meshes == 237420 and counts == {0: 383429, 3: 74601}, 'Build 05 mesh mismatch')
        require(extra == {1: 703}, 'Build 05 synthetic mismatch')
