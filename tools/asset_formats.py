"""Read-only Frontiers ESF/CSF parsing and a mono EE ADPCM fallback model.

These are new Python implementations. See docs/FORMATS.md for binary evidence.
"""
from contextlib import contextmanager
import hashlib
import mmap
from pathlib import Path
import struct
from typing import NamedTuple
import zlib


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def expand_csf(data):
    """Return logical ESF bytes and physical/logical block extents."""
    require(40 <= len(data) <= 4 << 20, "CSF size outside disc profile")
    magic, count, packed, plain, pos = struct.unpack_from("<4sIQQQ", data)
    require(magic == b"CESF" and pos == 40 and 0 < count <= 256, "CSF header")
    require(0 < plain <= 4 << 20 and packed + 8*count + pos == len(data),
            "CSF aggregate lengths")
    out, spans = bytearray(), []
    for _ in range(count):
        require(pos + 8 <= len(data), "short CSF block")
        n, expected = struct.unpack_from("<II", data, pos)
        pos += 8
        require(0 < n <= len(data) - pos and 0 < expected <= plain - len(out),
                "CSF block extent")
        decoder = zlib.decompressobj()
        block = decoder.decompress(data[pos:pos+n], expected + 1)
        require(len(block) == expected and decoder.eof and not decoder.unused_data
                and not decoder.unconsumed_tail, "CSF zlib length or boundary")
        spans.append((pos, n, len(out), expected))
        out.extend(block)
        pos += n
    require(pos == len(data) and len(out) == plain, "CSF trailing or missing bytes")
    return bytes(out), spans


@contextmanager
def open_archive(root: Path, entry: dict):
    source = (root / entry["path"]).resolve()
    require(source.is_relative_to(root.resolve()), "archive outside extraction")
    require(source.stat().st_size == entry["size"] > 0, "changed archive length")
    with source.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as stored:
        require(hashlib.sha256(stored).hexdigest() == entry["sha256"], "archive hash mismatch")
        if source.suffix.upper() == ".CSF":
            yield expand_csf(stored)
        else:
            yield stored, []


class Object(NamedTuple):
    offset: int
    parent: int | None
    kind: int
    version: int
    children: int
    payload: int
    end: int


def objects(buf):
    """Yield child-first records with offsets into the expanded file, never into CSF."""
    require(len(buf) >= 32, "short ESF header")
    magic, roots, tag, _, first = struct.unpack_from("<4sIIIQ", buf)
    require(magic == b"FJBO" and tag == 0xab4f and first == 32, "ESF header")
    require(0 < roots <= (len(buf)-first)//12, "ESF root count")
    visited = 0

    def visit(pos, limit, parent, depth):
        nonlocal visited
        visited += 1
        require(depth <= 64 and visited <= 2_000_000, "ESF tree limit")
        require(pos + 12 <= limit, "object header outside parent")
        kind, version, size, children = struct.unpack_from("<HHII", buf, pos)
        cursor = pos + 12
        end = cursor + size
        require(end <= limit and children <= size//12, f"object outside parent at {pos:#x}")
        for _ in range(children):
            cursor = yield from visit(cursor, end, pos, depth + 1)
        yield Object(pos, parent, kind, version, children, cursor, end)
        return end

    pos = first
    for _ in range(roots):
        pos = yield from visit(pos, len(buf), None, 0)
    require(pos == len(buf), "unaccounted ESF bytes")


def resource_entries(buf, obj):
    require(obj.children == 0 and obj.payload + 4 <= obj.end, "resource table header")
    count, = struct.unpack_from("<I", buf, obj.payload)
    require(obj.payload + 4 + count*16 == obj.end, "resource table size")
    last = -1
    for i in range(count):
        pos, size, key = struct.unpack_from("<QII", buf, obj.payload + 4 + i*16)
        require(last <= key, "resource keys out of order")
        last = key
        require(32 <= pos and 16 <= size <= len(buf)-pos, "invalid resource extent")
        _, _, body, children = struct.unpack_from("<HHII", buf, pos)
        key_pos = pos + (24 if children else 12)
        require(size == body + 12 and key_pos + 4 <= pos + size, "resource size mismatch")
        require(struct.unpack_from("<I", buf, key_pos)[0] == key, "resource key mismatch")
        yield i, key, pos, size


def stream_info(buf, obj):
    require(obj.version == 0 and obj.end - obj.payload >= 38, "stream sprite shape")
    key, *bounds, size = struct.unpack_from("<I6fH", buf, obj.payload)
    pos = obj.payload + 30
    require(size <= 127 and pos + size + 8 == obj.end, "stream sprite path length")
    path = buf[pos:pos+size].decode("ascii")
    loop, priority = struct.unpack_from("<ii", buf, pos+size)
    return key, path, loop, priority, *bounds


def wave_info(buf, obj):
    """Parse the observed mono subset of ParseAdpcmObj, without playing it."""
    require(obj.kind == 0xb000 and obj.version == 0 and obj.children == 2
            and obj.end == obj.payload and obj.end - obj.offset >= 64, "wave shape")
    require(struct.unpack_from("<HHII", buf, obj.offset+12) == (0xb010, 0, 28, 0),
            "wave header child")
    key, channels, blocks, rate, gain, pan, trim = struct.unpack_from(
        "<Iiiiffi", buf, obj.offset+24)
    require(channels == 1 and rate in (11025, 22050) and trim in (0, 1)
            and blocks > 1 + trim, "unsupported wave metadata")
    start = obj.offset + 64
    require(struct.unpack_from("<HHII", buf, start-12) == (0xb020, 0, 16*blocks, 0)
            and start + blocks*16 == obj.end, "ADPCM extent")
    data = buf[start:obj.end]
    require(data[:16] == bytes(16) and max(data[::16]) < 0x50, "ADPCM lead or predictor")
    return key, rate, blocks, trim, gain, pan, start, hashlib.sha256(data).hexdigest()


# Five pairs of little-endian binary64 constants at SUPPORT.REL + 0x1070d8.
PREDICTORS = ((0, 0), (60/64, 0), (115/64, -52/64), (98/64, -55/64), (122/64, -60/64))


def ee_pcm(blocks):
    """Model AdpcmToPcm on already trimmed blocks. This is not an SPU2 mixer."""
    require(len(blocks) > 0 and len(blocks) % 16 == 0, "ADPCM block count")
    previous = older = 0.0
    pcm = bytearray()
    for position in range(0, len(blocks), 16):
        predictor, shift = divmod(blocks[position], 16)
        require(predictor < len(PREDICTORS), "ADPCM predictor")
        a, b = PREDICTORS[predictor]
        for pair in blocks[position+2:position+16]:
            for nibble in (pair & 15, pair >> 4):
                delta = (((nibble ^ 8)-8) << 12) >> shift
                value = (delta + a * previous) + b * older
                older, previous = previous, value
                # dptoli truncates toward zero. The game keeps the low two bytes.
                sample = min(0x7fffffff, max(-0x80000000, int(value + 0.5)))
                pcm.extend(struct.pack("<H", sample & 0xffff))
    return pcm


def spell_events(buf, obj):
    """Three event lists, version 2 only. Preserve all fields in file order."""
    require(obj.kind == 0xc200 and obj.version == 2 and obj.children == 2
            and obj.end == obj.payload and obj.end-obj.offset >= 40, "spell shape")
    require(struct.unpack_from("<HHII", buf, obj.offset+12) == (0xc210, 0, 4, 0),
            "spell key child")
    key, = struct.unpack_from("<I", buf, obj.offset+24)
    pos = obj.offset+40
    require(struct.unpack_from("<HHII", buf, pos-12) == (0xc220, 0, obj.end-pos, 0),
            "spell data child")
    for group in range(3):
        require(pos+4 <= obj.end, "spell event count")
        count, = struct.unpack_from("<I", buf, pos)
        pos += 4
        require(count*44 <= obj.end-pos, "spell events beyond payload")
        for index in range(count):
            yield key, group, index, pos, *struct.unpack_from("<IiIii6f", buf, pos)
            pos += 44
    require(pos == obj.end, "trailing spell data")


def resource_hash(name):
    """VIHashResourceID for the ASCII strings used by these UI tables."""
    h = 0
    for byte in name.encode("ascii"):
        h = (h*131 + byte) & 0xffffffff
    return h


def tracker(buf, obj):
    """Read this disc's custom VIXm pattern cells and sample extents. No playback."""
    require(obj.kind == 0xb030 and obj.version == 0 and obj.children == 2
            and obj.payload == obj.end and obj.end - obj.offset >= 48, "XM shape")
    kind, version, size, children = struct.unpack_from("<HHII", buf, obj.offset+12)
    sequence = obj.offset+36
    bank = sequence + size
    require((kind, version, children) == (0xb040, 1, 0) and size >= 12+0x891c
            and bank <= obj.end and size < 1 << 20, "XM sequence")
    require(struct.unpack_from("<HHII", buf, bank-12) == (0xb060, 0, obj.end-bank, 0),
            "XM bank extent")
    key, gain, pan = struct.unpack_from("<Iff", buf, sequence-12)
    seq = buf[sequence:bank-12]
    ver, length, restart, channels, count, instruments, flags, speed, bpm = struct.unpack_from(
        "<I8H", seq)
    require(ver == 0 and 1 <= channels <= 32 and 1 <= count <= 256
            and 1 <= length <= 256 and 0 < instruments <= (0x7d1c-0xd1c)//224, "XM counts")
    orders = seq[0x1c:0x1c+length]
    require(max(orders) < count, "XM order out of range")
    events, samples = [], []
    pos = 0x891c
    for pattern in range(count):
        rows, n, off = struct.unpack_from("<HHI", seq, 0x11c+pattern*12+4)
        limit = pos+n
        require(0x891c+off == pos and limit <= len(seq) and rows*channels <= n, "XM pattern")
        for row in range(rows):
            for channel in range(channels):
                require(pos < limit, "short XM event")
                first, start = seq[pos], pos
                pos += 1
                if first & 0x80:
                    fields = [0]*5
                    for bit in range(5):
                        if first & (1 << bit):
                            require(pos < limit, "truncated packed XM event")
                            fields[bit] = seq[pos]
                            pos += 1
                else:
                    require(pos+4 <= limit, "truncated XM event")
                    fields = seq[start:pos+4]
                    pos += 4
                events.append((pattern, row, channel, sequence+start, *fields))
        require(pos == limit, "trailing XM pattern bytes")
    require(pos == len(seq), "trailing XM sequence bytes")
    cursor = bank
    for instrument in range(instruments):
        meta = 0xd1c + 224*instrument
        base, = struct.unpack_from("<h", seq, meta+0xda)
        require(0 <= base and base + seq[meta] <= (0x891c-0x7d1c)//24, "XM sample index")
        for sample in range(base, base + seq[meta]):
            params = struct.unpack_from("<4iBBbbI", seq, 0x7d1c + 24*sample)
            size = params[0]*16
            require(cursor == bank+params[-1] and 0 <= size <= obj.end-cursor, "XM sample bounds")
            samples.append((instrument+1, sample, *params[:-1], cursor))
            cursor += size
    require(cursor == obj.end, "unaccounted XM bank bytes")
    header = (key, gain, pan, sequence, bank, orders, restart, channels, count,
              instruments, flags, speed, bpm)
    return header, events, samples


def surface_mips(buf, obj):
    """Locate indexed rows without expanding texels. All offsets are ESF-relative."""
    require(obj.kind == 0x1000 and obj.version == obj.children == 0
            and obj.payload + 24 <= obj.end, "surface shape")
    key, w, h, fmt, levels, colors = struct.unpack_from("<Iiiiii", buf, obj.payload)
    require(0 < w <= 2048 and 0 < h <= 2048 and 0 < levels <= 12, "surface limits")
    require((fmt, colors) in ((0, 16), (1, 256)), "palette format")
    pos = obj.payload + 24 + 4*colors
    for level in range(levels):
        require(pos + 4 <= obj.end, "missing mip stride")
        stride, = struct.unpack_from("<I", buf, pos)
        pos += 4
        require(stride == (w if fmt else (w+1)//2) and pos + stride*h <= obj.end,
                "mip extent")
        yield key, fmt, level, w, h, stride, pos
        pos += stride*h
        w, h = max(1, w//2), max(1, h//2)
    require(pos == obj.end, "trailing surface data")


def surface_png(buf, obj, level):
    """Export logical RGBA bytes without PS2 palette upload or rendering transforms."""
    mips = list(surface_mips(buf, obj))
    require(0 <= level < len(mips), "unavailable mip level")
    _, fmt, _, w, h, stride, pos = mips[level]
    start = obj.payload + 24
    palette = [buf[j:j+4] for j in range(start, start + (1024 if fmt else 64), 4)]
    rows = bytearray()
    for row in range(h):
        data = buf[pos+row*stride:pos+(row+1)*stride]
        if fmt == 0:
            data = [i for b in data for i in (b & 15, b >> 4)][:w]
        rows.append(0)  # PNG filter None
        rows.extend(b"".join(palette[i] for i in data))

    def chunk(tag, data):
        return struct.pack(">I", len(data))+tag+data+struct.pack(">I", zlib.crc32(tag+data))

    header = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
