"""Check the packaged Halas particle sources without rendering or changing a save."""
import math
import struct
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'dist/playtests/Build-05/EQOA/data'
ORIGIN = (13059.0, 4290.0)
RADIUS = 150.0  # XZ survey around the spawn, independent of the 100-unit eye test
ZONE = struct.Struct('<6f6I')
PLACE = struct.Struct('<3Ii5f4B6f2I')
SURFACE = struct.Struct('<5I2H16B8f')
SPECIAL_SIZE = 256
EMITTER = 0xC100

# Zone 13 placement -> slot, event index and XYZ from the baseline w0.idx.
EXPECTED = {
    1625: (86, 11, (13195.644, 67.389, 4269.043)),
    1804: (175, 11, (13113.029, 78.378, 4327.649)),
    1805: (176, 28, (13088.025, 54.325, 4294.831)),
    1807: (178, 11, (13047.676, 78.503, 4289.902)),
}


def nearby(index):
    # region.cpp places the Place array at the end of each zone block.
    magic, world, count, tree_size = struct.unpack_from('<4s3I', index)
    assert magic == b'XW04' and world == 0 and 0 < count <= 256
    for zone in range(count):
        info = ZONE.unpack_from(index, 32 + tree_size + zone * ZONE.size)
        offset, size, _, _, _, n = info[6:]
        assert size >= n * PLACE.size and offset + size <= len(index)
        for i in range(n):
            p = PLACE.unpack_from(index, offset + size - (n - i) * PLACE.size)
            if (p[-1] == EMITTER or p[2] == 0xC77998A2) and math.dist((p[4], p[6]), ORIGIN) <= RADIUS:
                yield zone, i, p


def check_definition(event, events, particles, textures):
    # effects_emit passes params[3] as ztest and params[2] as zwrite.
    off = event * SPECIAL_SIZE
    ident, kind = struct.unpack_from('<2I', events, off)
    texture, blend, write, test = struct.unpack_from('<4I', events, off + 32)
    source, length = struct.unpack_from('<2I', events, off + 208)
    s = SURFACE.unpack_from(events, off + 128)
    assert (kind, test, write, length) == (EMITTER, 1, 0, 660)
    assert (s[2], s[9], s[5], s[6], s[7]) == (texture, blend, 64, 64, 1)
    assert s[15:19] == (255, 255, 255, 255)
    assert struct.unpack_from('<4I', particles, source) == (ident, 0, 1, 0)
    _, birth, _, life, life_var, _, _, begin, begin_var, end, end_var = struct.unpack_from(
        '<11f', particles, source + 16)
    assert not (life_var or begin_var or end_var)
    gradients = [struct.unpack_from('<4f', particles, source + 148 + 16 * j) for j in range(32)]
    # P8 palette and swizzled index data. Channel spread needs no unswizzle.
    textures.seek(s[3])
    tex = textures.read(s[4])
    assert len(tex) == s[4] == 1024 + 64 * 64
    colors = [struct.unpack_from('<4B', tex, i * 4) for i in set(tex[1024:])]
    spread = max(max(c[:3]) - min(c[:3]) for c in colors)
    if event == 28:
        assert (ident, texture, blend, source, s[10]) == (0x873C0C77, 846319189, 1, 3300, 0)
        assert all(r == 1 and b == 0 and abs(g - (1 - i / 31)) < .001 and g == a
                   for i, (r, g, b, a) in enumerate(gradients))
        assert all(c[3] == 255 for c in colors)
        assert math.dist((life, begin, end), (2.246, .390, 1.283)) < .001
        label = 'fire, additive'
    else:
        assert (event, ident, texture, blend, source, s[10]) == (11, 0xEA22D890, 1640089331, 3, 660, 1)
        assert spread <= 3 and min(c[3] for c in colors) == 0
        assert all(max(g[:3]) - min(g[:3]) < .005 and abs(g[3] - (1 - i / 31)) < .001
                   for i, g in enumerate(gradients))
        assert math.dist((life, begin, end), (3.011, .604, 1.301)) < .001
        label = 'near-gray smoke, alpha blend'
    print(f'event {event} {label}, Z test {test} write {write}, {birth:.3f}/s, '
          f'life {life:.3f}s, square side {begin:.3f} to {end:.3f}, max texture RGB spread {spread}/255')
    return ident


def main():
    events = (DATA / 'w0.evt').read_bytes()
    particles = (DATA / 'w0.pfx').read_bytes()
    found = {}
    lodge = None
    with (DATA / 'w0.tex').open('rb') as textures:
        ids = {e: check_definition(e, events, particles, textures) for e in (11, 28)}
    for zone, i, p in nearby((DATA / 'w0.idx').read_bytes()):
        if p[-1] != EMITTER:
            assert (zone, i, p[-1], p[2]) == (13, 1642, 1, 0xC77998A2)
            lodge = p[4:7]
            continue
        slot, event, xyz = EXPECTED[i]
        assert (zone, p[-2], p[0], p[1], p[2]) == (13, slot, event, 0, ids[event])
        assert i not in found and math.dist(p[4:7], xyz) < .001
        found[i] = event
        print(f'zone {zone} placement {i} slot {slot} event {event} XYZ {xyz}')
    assert found.keys() == EXPECTED.keys()
    assert lodge and math.dist(lodge, EXPECTED[1805][2]) < .21
    print(f'zone 13 lodge 1642 origin {tuple(round(a, 3) for a in lodge)} within .21 of fire')
    print('PASS Halas placed emitters within 150 XZ units of spawn. No runtime visibility inferred.')


if __name__ == '__main__':
    main()
