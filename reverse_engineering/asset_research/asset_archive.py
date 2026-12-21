"""Bounded ESF trees backed by the inventoried ISO; original files stay read-only."""
from contextlib import contextmanager
from dataclasses import dataclass
import io
import json
from pathlib import Path
import struct
from probe_assets import BoundedReader, decompress_csf, MAX_DEPTH, MAX_NODES


@dataclass
class Node:
    offset: int
    kind: int
    version: int
    end: int
    payload_offset: int
    children: list
    parent: object = None

    @property
    def payload_size(self):
        return self.end - self.payload_offset

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()

    def payload(self, reader, maximum=16 * 1024 * 1024):
        if self.payload_size > maximum:
            raise ValueError('Object payload exceeds decoding cap')
        return reader.read(self.payload_offset, self.payload_size)


def tree(reader):
    magic, count, filetype, reserved, start, tail = struct.unpack('<4sIIIQQ', reader.read(0, 32))
    if magic != b'FJBO' or not 0 < count <= MAX_NODES or not 32 <= start <= reader.size:
        raise ValueError('Invalid ESF header')
    seen = 0

    def read_node(offset, bound, depth):
        nonlocal seen
        seen += 1
        if seen > MAX_NODES or depth > MAX_DEPTH or offset + 12 > bound:
            raise ValueError('Invalid ESF tree extent/depth/count')
        kind, version, length, child_count = struct.unpack('<HHII', reader.read(offset, 12))
        end = offset + 12 + length
        if end > bound or child_count > length // 12:
            raise ValueError('ESF child or body outside parent')
        pos, children = offset + 12, []
        for _ in range(child_count):
            child = read_node(pos, end, depth + 1)
            children.append(child)
            pos = child.end
        node = Node(offset, kind, version, end, pos, children)
        for child in children:
            child.parent = node
        return node

    roots, pos = [], start
    for _ in range(count):
        node = read_node(pos, reader.size, 0)
        roots.append(node)
        pos = node.end
    if pos != reader.size:
        raise ValueError('ESF tree does not reach exact EOF')
    return roots, {'file_type': filetype, 'roots': count, 'objects': seen, 'logical_size': reader.size}


@contextmanager
def open_asset(logical_path, inventory=None):
    inventory = Path(inventory or Path(__file__).resolve().parents[1] / 'iso_inventory.json')
    inv = json.loads(inventory.read_text(encoding='utf-8-sig'))
    entry = next((x for x in inv['entries'] if x['path'] == logical_path and not x['directory']), None)
    if entry is None:
        raise ValueError(f'Asset absent from inventory: {logical_path}')
    source = Path(inv['source'])
    size = source.stat().st_size
    if size != inv['image_size'] or entry['offset'] < 0 or entry['size'] > size - entry['offset']:
        raise ValueError('ISO size/extent changed or invalid')
    with source.open('rb') as stream:
        reader = BoundedReader(stream, entry['offset'], entry['size'])
        metadata = {'iso_path': logical_path, 'iso_byte_offset': entry['offset'],
                    'stored_size': entry['size'], 'inventory_sha256': inv['sha256']}
        if reader.read(0, 4) == b'CESF':
            data, metadata['csf'] = decompress_csf(reader)
            reader = BoundedReader(io.BytesIO(data), 0, len(data))
        roots, metadata['esf'] = tree(reader)
        yield reader, roots, metadata


class Cursor:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def read(self, fmt):
        fmt = '<' + fmt
        size = struct.calcsize(fmt)
        if self.pos + size > len(self.data):
            raise ValueError(f'Truncated object at {self.pos:#x}, need {size} bytes')
        result = struct.unpack_from(fmt, self.data, self.pos)
        self.pos += size
        return result[0] if len(result) == 1 else result

    def bytes(self, count):
        if count < 0 or self.pos + count > len(self.data):
            raise ValueError('Truncated byte payload')
        out = self.data[self.pos:self.pos + count]
        self.pos += count
        return out

    def finish(self):
        if self.pos != len(self.data):
            raise ValueError(f'{len(self.data) - self.pos} unexplained object bytes')
