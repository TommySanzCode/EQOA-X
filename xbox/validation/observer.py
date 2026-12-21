"""Observe the project's published Xbox state and scanout via local xemu QMP."""
import hashlib
import json
from pathlib import Path
import struct
import time

from PIL import Image

_pin = None
_ready = False
SIZE = 640 * 480 * 4


def configure(path):
    global _pin, _ready
    _pin = json.loads(Path(path).read_text(encoding='utf8'))
    _ready = False
    if _pin['schema'] != 1 or len(bytes.fromhex(_pin['guard']['bytes'])) != 32:
        raise ValueError('Invalid observer identity')


def decode(raw):
    if len(raw) != 128:
        raise ValueError('Incomplete observer record')
    words = struct.unpack('<32I', raw)
    if words[:3] != (0x314c5752, 1, 32):
        raise ValueError('Observer not initialized')
    if words[3] & 1:
        raise ValueError('In-progress publication')
    if words[4] not in (1, 2, 3) or words[13:16] != (640, 480, 2560):
        raise ValueError('Unexpected observer layout')
    if words[4] == 2 and not 0x80000000 <= words[12] <= 0x84000000 - SIZE:
        raise ValueError('Invalid 64 MiB framebuffer address')
    coords = struct.unpack_from('<6i', raw, 19*4)
    return dict(available=1, phase=words[4], failures=words[5], frames=words[6],
                mode=words[7], framebuffer=words[12], autopilot=words[17],
                pad_live=words[18], walker=[v/256 for v in coords[:3]],
                camera=[v/256 for v in coords[3:]], drawn=words[25],
                clipped=words[26], dropped=words[27], supported=words[28],
                boundary=words[29], gamepad=words[31], sequence=words[3],
                stopped=int(words[4] == 3))


def read(qmp, addr, length):
    dest = Path(qmp.transcript).parent / 'readback.bin'
    qmp.execute('memsave', dict(val=addr, size=length, filename=str(dest.resolve())))
    raw = dest.read_bytes()
    if len(raw) != length:
        raise ValueError('Incomplete xemu memsave')
    return raw


def state(qmp):
    global _ready
    pending = dict(available=0, phase=0, failures=0, stopped=0)
    guard = _pin['guard']
    try:
        code = read(qmp, guard['address'], 32)
    except Exception as err:
        if not _ready and 'Invalid addr' in str(err):
            return pending
        raise
    if code != bytes.fromhex(guard['bytes']):
        if _ready:
            raise ValueError('Guest code changed')
        return pending
    for _ in range(8):
        # The XBE text is mapped before its writable section during boot.
        try:
            a = read(qmp, _pin['observer'], 128)
            b = read(qmp, _pin['observer'], 128)
        except Exception as err:
            if not _ready and 'Invalid addr' in str(err):
                return pending
            raise
        if a != b:
            continue
        magic, version, count, seq = struct.unpack_from('<4I', a)
        if seq & 1:
            continue
        if not _ready and (magic, version, count) != (0x314c5752, 1, 32):
            return pending
        result = decode(a)
        _ready = True
        return result
    return pending


def capture(qmp, path):
    # Stop the guest only long enough to read a single stable scanout.
    for _ in range(10):
        running = qmp.execute('query-status')['running']
        if running:
            qmp.execute('stop')
        try:
            info = state(qmp)
            if info['available'] and info['phase'] == 2:
                raw = read(qmp, info['framebuffer'], SIZE)
                break
        finally:
            if running:
                qmp.execute('cont')
        time.sleep(.04)
    else:
        raise RuntimeError('No stable frame published')
    image = Image.frombytes('RGB', (640,480), raw, 'raw', 'BGRX')
    image.save(path)
    if max(high-low for low,high in image.getextrema()) < 8:
        raise ValueError('Nearly solid scanout')
    return dict(state=info, path=path.name,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                raw_sha256=hashlib.sha256(raw).hexdigest())
