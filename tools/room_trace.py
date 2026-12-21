"""Drive the linked room parser and draw routines on LAVASTM zone 0, room 206."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.map_systems import Evidence, ROOT, OUT, check, hx
from tools.raster_oracle import RasterEE
from tools.pose_oracle import bits, real

LAVA = ROOT/"extracted/DATA2/LAVASTM.ESF"
DIGEST = "be46b38ad51fdd33170c1975ba5505c5c83fa27c73e58c4e99f51ce8172b8561"
ROOM_INDEX, ROOM_FILE, DIRECTORY = 206, 8342268, 8388860
PARSER, FILE, ZONE, STREAM, VIEW, CAMERA = 0x2a00, 0x1100, 0x1200, 0x1600, 0x1700, 0x1800
DICT, NODES, SCENE, RASTER, ROOMS, DIR = 0x2000, 0x2200, 0x3000, 0x9000, 0x10000, 0x18000
ROOM = ROOMS + 0x78*ROOM_INDEX
SPRITES, PALS, PRIMS, CACHE_NODES, DMA = 0x20000, 0x21000, 0x22000, 0x23000, 0x26000
SURFACE_TABLE, LRU, PACKETS = 0x24000, 0x25000, 0x28000
CACHE = 0x90f598
READ = {0x8077e8: 1, 0x807850: 1, 0x8078b8: 2, 0x8079e8: 4, 0x807a80: 4, 0x807c48: 4}

ENTRIES = (
    0x828758, 0x854ff8, 0x8b5b50, 0x8b6020, 0x8b6050,
    0x8b2258, 0x8b2d58, 0x8b2dd0, 0x8547c8, 0x859880,
    0x8005d8, 0x800618, 0x8006a8, 0x800810, 0x8011b0, 0x800ee0,
    0x800c78, 0x800d68, 0x801128, 0x800d70, 0x800e28, 0x87f998, 0x88e060, 0x899430,
    0x88abf0, 0x87fbd8, 0x87fbf0, 0x851598, 0x820400, 0x820670,
    0x820688, 0x8206b0, 0x820880, 0x827658, 0x827740, 0x827668, 0x8276c8,
    0x827790, 0x81fc58, 0x827418, 0x818470, 0x81fe70, 0x851810,
    0x80cb10, 0x80ccc0, 0x80cc60, 0x80cc88, 0x80cc00, 0x818560,
    0x818990, 0x8189c0, 0x8189e0, 0x818e40, 0x818a38, 0x818b90,
    0x818ce0, 0x818ae0, 0x818d18, 0x818dc8, 0x818d60,
    0x84e3b8, 0x81f520, 0x819af0, 0x819c40, 0x826bb0, 0x81f5a0, 0x81f5b8,
    0x819bb8, 0x81b1f8, 0x81b460, 0x819eb0, 0x819ed0, 0x819f90,
    0x81a040, 0x81a0a0, 0x81a0d8, 0x81a9a8, 0x81aa30, 0x81aa58, 0x81ab08,
    0x81a468, 0x81ab18, 0x81ada0, 0x8b10d0, 0x87fd28, 0x88e0d8, 0x880490,
    0x81f698, 0x822bf0, 0x820280, 0x8221f0, 0x81ffa0, 0x825378, 0x825f10,
    0x827578, 0x8190b8, 0x824b00, 0x821bb8, 0x818f70, 0x819238, 0x8252f0,
    0x851008, 0x851118, 0x851178, 0x81fac0, 0x81fb48, 0x81fb60, 0x82a150,
    0x8271b0, 0x826558, 0x82a210, 0x82a4e8, 0x82a558, 0x82a4a0, 0x82a798,
    0x82a3b0, 0x82a458, 0x82a948, 0x82a330, 0x82a390, 0x82a8d8, 0x859d90, 0x85a228,
    0x82abb8, 0x82af80, 0x82bf90, 0x82b280, 0x82b5a8,
)


def object_at(data, pos):
    kind, version, size, children = struct.unpack_from("<HHII", data, pos)
    end = pos+12+size
    check(end <= len(data), "ESF object bounds")
    return kind, version, children, end


def resources(data):
    check(hashlib.sha256(data).hexdigest() == DIGEST, "LAVASTM revision")
    check(object_at(data, ROOM_FILE) == (0x3240, 2, 0, ROOM_FILE+56), "room layout")
    sprite, palette = struct.unpack_from("<2I", data, ROOM_FILE+12)
    rows = struct.unpack_from("<I", data, DIRECTORY+12)[0]
    check(object_at(data, DIRECTORY) == (0x9000, 0, 0, DIRECTORY+16+16*rows), "directory")
    wanted = {}
    for i in range(rows):
        offset, size, key = struct.unpack_from("<QII", data, DIRECTORY+16+16*i)
        if key in (sprite, palette):
            check(key not in wanted and object_at(data, offset)[3] == offset+size, "resource extent")
            wanted[key] = (offset, size)
    check(len(wanted) == 2, "room keys")
    return sprite, palette, rows, wanted


def iter_strips(data=None):
    """Yield (material, global strip number, VIF bytes through MSCAL) for room 206."""
    if data is None:
        data = LAVA.read_bytes()
    sprite, _, _, wanted = resources(data)
    start = wanted[sprite][0]
    pos = object_at(data, start+12)[3]
    kind, version, children, end = object_at(data, pos)
    check((kind, version, children) == (0x1200, 2, 0), "primitive layout")
    pos += 12
    _, fmt, runs, strips, count, xyz_bits, uv_bits, normal_bits = struct.unpack_from("<8I", data, pos)
    check((fmt, xyz_bits, uv_bits, normal_bits) == (4, 5, 10, 7), "packing")
    pos += 32
    vertices = groups = 0
    previous = None
    for strip in range(strips):
        n, material = struct.unpack_from("<2I", data, pos)
        pos += 8
        check(pos+n*19 <= end, "strip extent")
        packet = bytearray(struct.pack("<8I", 0, 0, 0, 0x6c018000, n, 0, 0, 0))
        for i in range(n):
            x, y, z, u, v, nx, ny, nz, r, g, b, a, group = struct.unpack_from("<5h3b4Bh", data, pos)
            pos += 19
            packet.extend(struct.pack("<I8hI4b4B", 0x6d028001 | (i<<2), x, y, z, group,
                                      u, v, 1<<uv_bits, 0, 0x6e028003 | (i<<2),
                                      nx, ny, nz, 0, r>>1, g>>1, b>>1, a>>1))
        packet.extend(struct.pack("<4I", 0, 0, 0, 0x14000225))
        vertices += n
        groups += material != previous
        previous = material
        yield material, strip, bytes(packet)
    check((vertices, groups, pos) == (count, runs, end), "primitive extent")


class RoomEE(RasterEE):
    """Reuse the checked SUPPORT image with isolated parser temporary globals."""
    def __init__(self, e, data, slots=(0, 0, 0)):
        super().__init__()
        self.e, self.data = e, data
        # Two VU labels inside the linked VIMap range split those EE functions
        # in the catalogue. Include their fall-through words and the End epilogue.
        self.words = {a: e.read(a) for f in ENTRIES
                      for a in range(f, e.starts[bisect_right(e.starts, f)], 4)}
        self.temp = {}
        self.heap = 0x30000
        self.requests, self.released, self.material_calls = [], [], []
        self.services = Counter()
        self.file_stack = []
        self.pos = 0
        sprite, palette, rows, self.wanted = resources(data)
        self.sprite, self.palette = sprite, palette
        self.mem[DIR:DIR+16*rows] = data[DIRECTORY+16:DIRECTORY+16+16*rows]
        for a, value in ((ZONE+0x60, ROOMS), (ZONE+0x64, rows), (ZONE+0x68, DIR),
                         (ROOM+0x2c, -1), (ROOM+0x34, -1), (ROOM+0x68, -1),
                         (PARSER+0xc, RASTER), (PARSER+0x18, SCENE), (PARSER+0x20, DICT),
                         (PARSER+0x24, FILE), (SCENE+0x4ba0, RASTER), (SCENE+0x544, 1),
                         (SCENE+0x444, -1), (STREAM+4, SCENE), (STREAM+8, DICT),
                         (STREAM+12, RASTER), (STREAM+0x18, 0x1900), (STREAM+0x1c, 5),
                         (VIEW+4, SCENE), (VIEW+0xc, CAMERA), (VIEW+0x10, RASTER),
                         (VIEW+0x14, 0x1a00), (RASTER+0x4c4c, 1), (RASTER+0x4598, 1),
                         (RASTER+0x4bbc, SURFACE_TABLE), (RASTER+0x4c2c, 1),
                         (RASTER+0x4c24, DMA), (RASTER+0x4c28, DMA)):
            self.store(a, value)
        for pool, entries, first in zip((SCENE+0x3e4, RASTER+0x4be4, RASTER+0x4b78),
                                       (SPRITES, PALS, PRIMS), slots, strict=True):
            check(0 <= first < 64, "pool head")
            struct.pack_into("<6i", self.mem, pool, 0, 64, entries, first, -1, -1)
            self.store(entries+12*first+4, -1)
        struct.pack_into("<6i", self.mem, RASTER+0x4bfc, 8, 8, LRU, -1, 0, 7)
        for i in range(8):
            struct.pack_into("<6i", self.mem, LRU+24*i, PACKETS+1024*i, 0, -1, 0,
                             i+1 if i < 7 else -1, i-1)
        struct.pack_into("<6i", self.mem, RASTER+0x4bb4, 0, 64, SURFACE_TABLE, 0, -1, -1)
        for i in range(64):
            self.store(SURFACE_TABLE+12*i+4, i+1 if i < 63 else -1)
        struct.pack_into("<5i", self.mem, DICT, 0, 64, NODES, 0, 1)
        for i in range(1, 64):
            self.store(NODES+28*i+4, i+1 if i < 63 else -1)
        self.run(0x828758, 1, 0xffff)
        check(self.read(0x8fca08) == 0x225, "RStrip3Offset")

    def read(self, addr, n=4):
        if addr in self.temp:
            return sum(self.temp[addr+i] << (8*i) for i in range(n))
        return super().read(addr, n)

    def store(self, addr, value, n=4):
        if addr == RASTER+0x45a0:
            self.material_calls.append(value)
        if any(lo <= addr and addr+n <= hi for lo, hi in (
                (0x8fc960, 0x8fc9f0), (0x90ef34, 0x90ef3a), (0x8fc9f0, 0x8fca2c),
                (CACHE, CACHE+0x50))):
            for i in range(n):
                self.temp[addr+i] = value >> (8*i) & 255
        else:
            super().store(addr, value, n)

    def parse(self, entry, start, *args):
        check(not self.file_stack, "unclosed object")
        self.pos = start
        result = self.run(entry, PARSER, *args, step_limit=2500000)
        check(result >= 0 and not self.file_stack and self.pos == object_at(self.data, start)[3],
              f"parse failed {entry:x} at {self.pos}, status {result}, nesting {self.file_stack}")
        return result

    def service(self, pc, r, f):
        self.services[pc] += 1
        a, b, c, d = r[4:8]
        r[2] = 0
        if pc in READ or pc in (0x8073a8, 0x8076c8, 0x806650, 0x806630):
            check(a == FILE, "unexpected stream")
            if pc == 0x8073a8:
                obj = object_at(self.data, self.pos)
                if self.file_stack:
                    check(obj[3] <= self.file_stack[-1][3], "child overrun")
                self.file_stack.append(obj)
                self.pos += 12
                self.store(b, obj[0], 2)
                self.store(c, obj[1], 2)
            elif pc == 0x8076c8:
                kind, _, _, end = self.file_stack.pop()
                if kind == 0x1000:
                    # Init retains levels through 16x16. ReadEnd skips smaller mips.
                    for n in (8, 4, 2, 1):
                        check(struct.unpack_from("<I", self.data, self.pos)[0] == n, "tail mip")
                        self.pos += 4+n*n
                check(self.pos == end, "object not exhausted")
            elif pc in READ:
                n = READ[pc]
                check(self.pos+n <= self.file_stack[-1][3], "payload overrun")
                self.store(b, int.from_bytes(self.data[self.pos:self.pos+n], "little"), n)
                self.pos += n
            else:
                r[2] = self.file_stack[-1][1 if pc == 0x806650 else 2]
        elif pc in (0x8e0938, 0x8e0ad8):
            check(0 < a <= 0x100000 and self.heap+a <= 0x1f0000, "heap request")
            r[2] = self.heap
            self.heap += (a+15) & ~15
        elif pc == 0x86c520:
            check((a, b, r[9]) == (0x1900, 5, 0), "loader arguments")
            check((d, r[8]) == self.wanted[c], "directory result")
            self.requests.append(c)
            r[2] = 40+len(self.requests)
        elif pc == 0x86c6d8:
            self.released.append(b)
        elif pc == 0x807d78:
            check(a == FILE and 0 < c <= 1024 and self.pos+c <= self.file_stack[-1][3],
                  "surface read")
            self.store(b, int.from_bytes(self.data[self.pos:self.pos+c], "little"), c)
            self.pos += c
        elif pc == 0x1309bc:
            check(0 < c <= 1024, "surface copy")
            self.store(a, self.read(b, c), c)
            r[2] = a
        elif pc == 0x8506d8:
            kind, _, _, end = object_at(self.data, self.pos)
            check(kind == 0x4200, "collision object")
            self.pos, r[2] = end, 77
        elif pc == 0x127328:
            f[0] = bits(real(f[12]) ** real(f[13]))
        elif pc == 0x80b950:
            f[0] = bits(0.0)
        elif pc in (0x8281f8, 0x828368, 0x828560, 0x8166b0, 0x8a5868, 0x81adb0,
                    0x83c060, 0x8b12c0, 0x119a70, 0x81c828, 0x822028,
                    0x8240f8, 0x824740, 0x824a68, 0x822e10):
            pass
        else:
            raise AssertionError(f"unsupported service {pc:08x} from {r[31]-8:08x}")

    def seed_residency(self, pal):
        """Assume parsed surfaces have already been uploaded to disjoint VRAM areas."""
        self.surfaces = {}
        pos = pal+12
        pos = object_at(self.data, pos)[3]
        _, _, count, end = object_at(self.data, pos)
        self.store(CACHE+0x40, CACHE_NODES)
        self.store(CACHE+8, 0)
        self.store(CACHE+12, count-1)
        pos += 12
        for j in range(count):
            kind, _, _, next_pos = object_at(self.data, pos)
            check(kind == 0x1000, "surface kind")
            key, width, height, fmt, levels, colors = struct.unpack_from("<6I", self.data, pos+12)
            surface = self.read(SURFACE_TABLE+12*j)
            check([self.read(surface+i) for i in (0,8,12,16,20,40,64)] ==
                  [key,width,height,fmt,j,colors,levels-4], "surface fields")
            info = CACHE_NODES+0x68*j+0x14
            check(self.run(0x82af80, CACHE, surface, info) == 0, "cache info")
            mips = self.read(info+0x1c)
            block = 0x200000+j*0x20000
            check(self.read(info+0x18) < 0x20000, "fixture VRAM overlap")
            self.store(info+12, block+0x1fc00)
            for k in range(mips):
                self.store(info+32+4*k, self.read(info+32+4*k)+block)
            self.store(info+0x48, j+1 if j+1 < count else -1)
            self.store(info+0x4c, j-1)
            self.store(info+0x50, j+1)
            self.store(surface+0x18, j)
            self.store(surface+0x20, 0)
            self.surfaces[key] = dict(slot=j, offset=pos, width=width, height=height,
                                      file_levels=levels, cached_levels=mips)
            pos = next_pos
        check(pos == end, "surface extents")
        self.material_array = end

    def load(self):
        check(self.parse(0x854ff8, ROOM_FILE, ROOM) == 0, "zone room parse")
        self.initial_flags = self.read(ROOM)
        check(self.read(ROOM+0x28) == self.sprite and self.read(ROOM+0x30) == self.palette,
              "room keys")
        check(self.run(0x8b2258, ZONE, ROOM_INDEX, STREAM) == 0, "issue tickets")
        self.tickets = [self.read(ROOM+0x34), self.read(ROOM+0x2c)]
        check(self.requests == [self.palette, self.sprite], "loader order")
        pal = self.wanted[self.palette][0]
        self.pal_handle = self.parse(0x8547c8, pal, ZONE)
        self.seed_residency(pal)
        check(self.run(0x8b2258, ZONE, ROOM_INDEX, STREAM) == 0, "palette pending")
        self.held_flags = self.read(ROOM)
        self.sprite_handle = self.parse(0x8547c8, self.wanted[self.sprite][0], ZONE)
        check(self.run(0x8b2258, ZONE, ROOM_INDEX, STREAM) == 0, "finish room")
        check(self.released == [41, 42] and self.read(ROOM+0x1c) == self.sprite_handle,
              "sprite handle")
        self.sprite_ptr = self.read(SPRITES+12*self.sprite_handle)
        self.prim_handle = self.read(self.sprite_ptr+0x40)
        self.prim_ptr = self.read(PRIMS+12*self.prim_handle)
        self.pal_ptr = self.read(PALS+12*self.pal_handle)
        check(self.read(self.sprite_ptr+0x48) == self.pal_handle, "sprite palette")
        check(self.run(0x8b10d0, ZONE, ROOM_INDEX, VIEW) == 0, "render room")
        return self

    def packets(self):
        result = {}
        for i in range(self.read(self.pal_ptr+8)):
            material = self.read(self.read(self.pal_ptr+12)+4*i)
            index = self.read(material+0x24)
            if index != 0xffffffff:
                check(index < 8, "LRU index")
                addr, size, owner = struct.unpack_from("<3I", self.mem, LRU+24*index)
                check(owner == material and 0 < size <= 64, "LRU packet")
                result[i] = bytes(self.mem[addr:addr+16*size])
        return result


def material_packets():
    """EE-generated material VIF bytes by local palette index, simulated residency."""
    return RoomEE(Evidence(), LAVA.read_bytes(), (17, 6, 11)).load().packets()


def verify_textures(cpu):
    """Compare linked CLUT reorder and retained mip bytes to the original array."""
    result = {}
    for key, meta in cpu.surfaces.items():
        surface = cpu.read(SURFACE_TABLE+12*meta["slot"])
        data = cpu.read(surface+0x138)
        start = meta["offset"]+36
        expected = bytearray(cpu.data[start:start+1024])
        for j in range(0, 1024, 128):
            expected[j+32:j+96] = expected[j+64:j+96]+expected[j+32:j+64]
        clut = data+cpu.read(surface+0x2c)
        check(expected == cpu.mem[clut:clut+1024], "palette reorder")
        pos, total = start+1024, 0
        for k in range(meta["cached_levels"]):
            width, height, off, stride = struct.unpack_from("<4I", cpu.mem, surface+0x44+24*k)
            check((width, height) == (meta["width"] >> k, meta["height"] >> k), "mip size")
            check(stride == width == struct.unpack_from("<I", cpu.data, pos)[0], "mip stride")
            n = stride*height
            check(cpu.data[pos+4:pos+4+n] == cpu.mem[data+off:data+off+n], "mip payload")
            pos += n+4
            total += n
        result[hx(key)] = {**meta, "matched_index_bytes": total}
    return result


def verify_layers(cpu, packets):
    """Link the eight source materials and ten surface references to concrete slots."""
    pos = cpu.material_array
    kind, _, count, end = object_at(cpu.data, pos)
    check(kind == 0x1101 and count == cpu.read(cpu.pal_ptr+8), "materials")
    pos += 12
    materials = []
    for index in range(count):
        kind, version, _, stop = object_at(cpu.data, pos)
        ptr = cpu.read(cpu.read(cpu.pal_ptr+12)+4*index)
        n, flags, color = struct.unpack_from("<3I", cpu.data, pos+12)
        check((kind, version) == (0x1100, 3) and n == cpu.read(ptr+8), "layer count")
        check(cpu.read(ptr+16) == color, "material emissive")
        runtime = 0x13 | ((flags & 1)<<5)
        layers = []
        for j in range(n):
            _, key, wrap, blend = struct.unpack_from("<4I", cpu.data, pos+24+68*j)
            handle = cpu.surfaces[key]["slot"]
            check(handle == cpu.read(ptr+0x30+0x90*j), "texture binding")
            check(blend == cpu.read(ptr+0x3c+0x90*j), "blend")
            rate = struct.unpack_from("<2f", cpu.data, pos+84+68*j)
            if any(rate):
                runtime |= 4
            layer = dict(key=hx(key), slot=handle, wrap=wrap, blend=blend, rate=list(rate))
            if index in packets:
                packet = packets[index]
                check(len(packet) == 16*(2+17*n), "packet size")
                check(struct.unpack_from("<2I", packet, 12) ==
                      (0x6c0001b3 | (17*n+1)<<16, n), "material upload")
                base = 32+272*j
                regs = [struct.unpack_from("<QQ", packet, base+32+16*k) for k in range(8)]
                check([reg for _, reg in regs] == [0x47,0x42,8,6,0x14,0x34,0x36,0x4e],
                      "textured pass GS targets")
                check(regs[0][0] == (0x53001 if blend else 0x5080b), "TEST")
                check(regs[3][0] & 0x3fff == 0x2000+0x200*handle, "fixture TEX0 base")
                layer["gs_fixture"] = {hex(reg): hex(value) for value, reg in regs}
            layers.append(layer)
        check(pos+24+68*n == stop, "material extent")
        check(cpu.read(ptr+12) == runtime, "material flags")
        materials.append(dict(index=index, offset=pos, layers=layers, file_flags=flags,
                              runtime_flags=runtime, emissive=hx(color)))
        pos = stop
    check(pos == end, "material array extent")
    return materials


def report(cpu):
    """Check geometry independently from source bytes and follow all DMA references."""
    packets = cpu.packets()
    materials = verify_layers(cpu, packets)
    textures = verify_textures(cpu)
    prim = cpu.prim_ptr
    base, table = cpu.read(prim+0x60), cpu.read(prim+0x58)
    qwords = cpu.read(prim+0x50)
    compiled = cpu.mem[base:base+16*qwords]
    pos = vertices = strips = 0
    # Initial DIRECT dither packet occupies the tag and three inline qwords.
    check(cpu.read(DMA) == 0x10000003 and cpu.read(DMA+28) == 0x50000002, "dither")
    cursor = DMA+64
    runs = []
    for i, (index, group) in enumerate(itertools.groupby(iter_strips(cpu.data), lambda t:t[0])):
        strips_in_run = 0
        start = pos
        for _, number, raw in group:
            check(strips == number and compiled[pos:pos+len(raw)] == raw, "strip packet")
            vertices += struct.unpack_from("<I", raw, 16)[0]
            strips += 1
            strips_in_run += 1
            pos += len(raw)
        size = (pos-start)//16
        check(struct.unpack_from("<4I", cpu.mem, table+16*i) ==
              (index, strips_in_run, start//16, size), "run table")
        ptr = cpu.read(cpu.read(cpu.pal_ptr+12)+4*index)
        check(cpu.material_calls[i] == ptr, "selected material")
        mat_addr = cpu.read(LRU+24*cpu.read(ptr+0x24))
        mat_size = len(packets[index])//16
        check(struct.unpack_from("<8I", cpu.mem, cursor) ==
              (0x30000000 | mat_size, mat_addr, 0, 0, 0x30000000 | size, base+start, 0, 0),
              "material and geometry REF")
        runs.append(dict(material=index, strips=strips_in_run, offset_qw=start//16,
                         geometry_qw=size, material_qw=mat_size,
                         material_sha256=hashlib.sha256(packets[index]).hexdigest()))
        cursor += 32
    check(pos == len(compiled) and len(runs) == cpu.read(prim+0x40), "primitive totals")
    check(cursor == cpu.read(RASTER+0x4c24), "DMA cursor")
    check(cpu.read(cpu.read(cpu.sprite_ptr+0x3c)+0x1c) == 0x88e0d8, "virtual slot")
    check(cpu.read(ROOM+0x24) == cpu.read(SCENE+0x544), "frame stamp")
    check((cpu.initial_flags, cpu.held_flags, cpu.read(ROOM)) == (3,7,1), "proxy flags")
    check(cpu.tickets == cpu.released and cpu.read(ROOM+0x34) == cpu.read(ROOM+0x2c)
          == 0xffffffff, "ticket lifecycle")
    return dict(scope="Room 206, linked EE instructions with fixture pools, VRAM and services",
                archive_sha256=DIGEST, linked_sha256=cpu.e.hashes["linked.elf"],
                room_offset=ROOM_FILE, directory_offset=DIRECTORY,
                requests=[dict(key=hx(k), offset=cpu.wanted[k][0], size=cpu.wanted[k][1])
                          for k in cpu.requests], released=cpu.released,
                room_flags=[cpu.initial_flags, cpu.held_flags, cpu.read(ROOM)],
                fixture_handles=dict(sprite=cpu.sprite_handle, palette=cpu.pal_handle,
                                     primitive=cpu.prim_handle),
                sprite_vtable=hx(cpu.read(cpu.sprite_ptr+0x3c)),
                scales=list(struct.unpack_from("<4f", cpu.scratch, 0x210)),
                matched_geometry_bytes=pos, strips=strips, vertices=vertices, runs=runs,
                geometry_sha256=hashlib.sha256(compiled).hexdigest(),
                materials=materials, surfaces=textures,
                linked_steps=cpu.steps, linked_unique_pcs=len(cpu.visited),
                entry_points={hx(pc):cpu.e.name(pc) for pc in sorted(ENTRIES)
                              if pc in cpu.visited and pc not in (0x800d68,0x801128)},
                service_calls={hx(pc):[cpu.e.name(pc), n] for pc,n in sorted(cpu.services.items())})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="create the report if absent")
    args = cli.parse_args()
    result = report(RoomEE(Evidence(), LAVA.read_bytes(), (17, 6, 11)).load())
    path = OUT/"room_trace.json"
    encoded = (json.dumps(result, indent=2)+"\n").encode()
    if args.write and not path.exists():
        path.write_bytes(encoded)
    check(path.read_bytes() == encoded, "room trace changed")
    print(result["linked_steps"], "EE instructions,", result["matched_geometry_bytes"],
          "geometry bytes,", len(result["runs"]), "material and geometry REF pairs")
