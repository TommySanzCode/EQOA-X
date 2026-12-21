"""Inferred ESF 4200 records and reconstructed VICollBuffer guest memory."""
from dataclasses import dataclass
from functools import lru_cache
import struct
from typing import NamedTuple

from .room_trace import LAVA, check, object_at, resources

ROOM_COLLISION = 2072139
ZONE_TRANSLATIONS = 8330632
VERTICES = tuple(map(struct.Struct, ('<3f', '<3h', '<3hh', '<3hbB')))
Vec = tuple[float, float, float]


class Triangle(NamedTuple):
    a: Vec
    b: Vec
    c: Vec
    kind: int
    group: int
    strip: int
    index: int


def bounds(points):
    axes = tuple(zip(*points))
    return tuple(fn(axis) for fn in (min, max) for axis in axes)


@dataclass(frozen=True)
class Geometry:
    translations: tuple
    triangles: tuple
    fmt: int
    packing: int
    counts: tuple
    box: tuple
    arrays: bytes

    def header(self, storage):
        ng, ns, nv = self.counts
        strips = storage + 32*ng
        vertices = strips + 28*ns
        state = int.from_bytes(self.arrays[-2:], 'little') if self.fmt == 3 and nv else 0xff00
        if not nv:
            storage = strips = vertices = 0
        return struct.pack('<4If6f12I', 0, 0, self.fmt, 0, 2.0**-self.packing,
                           *self.box, ng, ng, ns, ns, nv, nv, storage, strips, vertices,
                           state, len(self.arrays), storage)

    def install(self, cpu, buffer, storage, collide):
        check(len(self.translations) <= 32, "translation table overlaps pool")
        for dest, raw in ((buffer, self.header(storage)), (storage, self.arrays),
                          (collide+0x90, b''.join(struct.pack('<3f', *v) for v in self.translations))):
            check(0 <= dest <= len(cpu.mem)-len(raw), "guest memory overflow")
            cpu.mem[dest:dest+len(raw)] = raw


def translations_at(data, pos):
    check(0 <= pos <= len(data)-16, "translation offset")
    kind, version, children, end = object_at(data, pos)
    count, = struct.unpack_from('<I', data, pos+12)
    check((kind, version, children) == (0x3250, 0, 0) and end == pos+16+12*count,
          "unexpected translation table")
    return tuple(struct.iter_unpack('<3f', data[pos+16:end]))


def read_header(data, pos):
    check(0 <= pos <= len(data)-12, "collision offset")
    tag, version, children, end = object_at(data, pos)
    check(tag == 0x4200 and version <= 2 and children == 0, "unexpected collision header")
    pos += 12
    check(end-pos >= (20 if version == 2 else 12), "short collision header")
    if version == 2:
        fmt, ng, ns, nv, packing = struct.unpack_from('<5i', data, pos)
        pos += 20
    else:
        ng, ns, nv = struct.unpack_from('<3i', data, pos)
        fmt = packing = 0
        pos += 12
    check(0 <= fmt < 4 and (ng == ns == nv == 0 or 0 < ng <= ns and 3*ns <= nv)
          and 0 <= packing <= 31,
          "unsupported collision parameters")
    vertex = VERTICES[fmt]
    check(pos + ns*12 + nv*vertex.size == end, "mismatched collision length")
    return pos, end, fmt, ng, ns, nv, packing


def iter_strips(data, header):
    pos, end, fmt, ng, ns, nv, packing = header
    previous, runs, count_vertices = None, 0, 0
    for i in range(ns):
        check(pos + 12 <= end, "truncated strip")
        count, group, kind = struct.unpack_from('<3i', data, pos)
        check(group != -1, "reserved group sentinel")
        pos += 12
        stop = pos + count*VERTICES[fmt].size
        check(3 <= count <= 32767 and stop <= end, "bad strip length")
        runs += previous != group
        previous = group
        count_vertices += count
        yield count, group, kind, data[pos:stop]
        pos = stop
    check((pos, runs, count_vertices) == (end, ng, nv), "mismatched groups or vertices")


def parse(data, pos, translations=()):
    header = read_header(data, pos)
    _, _, fmt, ng, ns, nv, packing = header
    vertex = VERTICES[fmt]
    triangles, groups, points = [], [], []
    strips, vertices = bytearray(), bytearray()
    scale = 2.0**-packing
    for strip, (count, group, kind, raw) in enumerate(iter_strips(data, header)):
        kind = (kind + 32768) % 65536 - 32768
        if not groups or groups[-1][0] != group:
            groups.append([group, 0, len(points)])
        groups[-1][1] += 1
        if fmt != 2:
            vertices.extend(raw)
        for v in vertex.iter_unpack(raw):
            xyz = tuple(value*scale for value in v[:3])
            if fmt >= 2:
                index = v[3]
                if fmt == 2:
                    index = (index + 128) % 256 - 128
                    vertices.extend(VERTICES[3].pack(*v[:3], index, 255))
                check(0 <= index < len(translations), "bad vertex translation index")
                xyz = VERTICES[0].unpack(VERTICES[0].pack(*(
                    x + offset for x, offset in zip(xyz, translations[index]))))
            points.append(xyz)
        seq = points[-count:]
        strips.extend(struct.pack('<hh6f', kind, count, *bounds(seq)))
        for i in range(count-2):
            a, b, c = seq[i:i+3]
            if i & 1:
                a, b = b, a
            triangles.append(Triangle(a, b, c, kind, group, strip, i))
    arrays = bytearray()
    for g, (_, count, start) in enumerate(groups):
        stop = groups[g+1][2] if g+1 < ng else nv
        arrays.extend(struct.pack('<II6f', count, stop-start, *bounds(points[start:stop])))
    return Geometry(tuple(translations), tuple(triangles), 3 if fmt == 2 else fmt,
                    packing, (ng, ns, nv), bounds(points) if nv else (0.,)*6,
                    bytes(arrays+strips+vertices))


@lru_cache(maxsize=1)
def room206():
    data = LAVA.read_bytes()
    sprite, _, _, wanted = resources(data)
    start, size = wanted[sprite]
    check(object_at(data, object_at(data, start+12)[3])[3] == ROOM_COLLISION and
          object_at(data, ROOM_COLLISION)[3] == start+size, "room 206 collision source")
    return parse(data, ROOM_COLLISION, translations_at(data, ZONE_TRANSLATIONS))
