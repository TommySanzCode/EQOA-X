"""Check an isolated PACKED PATH1 sequence without rewriting either input."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.gif_path import decode
from tools.vu_draw import QW, gif_extent

SAMPLES = ROOT / 'analysis/render'
BASELINE = ROOT / 'tests/render_baseline.json'


def png_scanlines(data):
    """Hash filter bytes and decompressed scanlines independently of the zlib version."""
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('PNG signature')
    i, payload = 8, bytearray()
    while i < len(data):
        size, kind = struct.unpack_from('>I4s', data, i)
        if kind == b'IDAT':
            payload.extend(data[i+8:i+8+size])
        i += size + 12
    return zlib.decompress(payload)


def verify_baseline():
    record = json.loads(BASELINE.read_bytes())
    for name, expected in record['sha256'].items():
        data = (SAMPLES / name).read_bytes()
        if name.endswith('.png'):
            data = png_scanlines(data)
        digest = sha256(data).hexdigest()
        if digest != expected:
            raise ValueError(f'{name} expected {expected}, observed {digest}')
    return len(record['sha256'])


def location(tag, qword):
    if not qword:
        return 'GIFtag'
    nreg = tag[1] >> 28 or 16
    element, r = divmod(qword - 1, nreg)
    reg = ((tag[2] | (tag[3] << 32)) >> (4*r)) & 15
    label = {1:'RGBAQ', 2:'ST', 4:'XYZF2', 14:'A+D'}.get(reg, hex(reg))
    return f'{label}[{element}]'


def compare(expected, observed):
    """Stop before interpreting an unmatched tag. Offsets are zero-based."""
    cursor = packets = 0
    while cursor < len(expected):
        if len(expected)-cursor < 16:
            raise ValueError('short reference tag')
        tag = QW.unpack_from(expected, cursor)
        size = 16 * gif_extent(tag)
        reference = expected[cursor:cursor+size]
        decode(reference)
        sample = observed[cursor:cursor+size]
        if reference != sample:
            i = next((j for j,(a,b) in enumerate(zip(reference,sample)) if a != b), len(sample))
            start = i & ~3
            return dict(match=False, packet=packets, offset=cursor+i, qword=i//16,
                        field=location(tag, i//16), lane=(i//4)%4,
                        expected_le=reference[start:start+4].hex(),
                        observed_le=sample[start:start+4].hex())
        cursor += size
        packets += 1
    if cursor != len(observed):
        return dict(match=False, packet=packets, offset=cursor, trailing_bytes=len(observed)-cursor)
    return dict(match=True, packets=packets, bytes=cursor, sha256=sha256(expected).hexdigest())


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('streams', nargs='*', type=Path, metavar='FILE')
    args = parser.parse_args()
    if not args.streams:
        print(verify_baseline(), 'local rendering regression hashes verified')
        return 0
    if len(args.streams) != 2:
        parser.error('provide a reference and observed file, or no arguments for baseline checks')
    result = compare(*(path.read_bytes() for path in args.streams))
    print(json.dumps(result, indent=2))
    return int(not result['match'])


if __name__ == '__main__':
    sys.exit(main())
