"""Recovered client state changes, on valid local fixtures only.

This module does not implement a service or parse network packets.
All addresses are synthetic CLIENT/SUPPORT addresses. See docs/WORLD.md.
"""
from dataclasses import dataclass, field
import struct
from typing import Mapping

from .character_stream import Reader, MAX_ROWS

def signed(value, bits=32):
    sign = 1 << (bits-1)
    return ((value & (2*sign-1)) ^ sign) - sign


class QuestLog:
    """Projected eight-row wide-text display. Preserve raw 16-bit units."""

    def __init__(self):
        self.count = 0
        self.storage = bytearray(8 * 256)

    def _copy(self, index, data):
        # VIString::strcpy16 00809470 with a 0x100-byte capacity. Trailing
        # bytes beyond the terminator are kept, including after compaction.
        if len(data) % 2:
            raise ValueError("expected whole 16-bit units")
        end = min(len(data), 254)
        for pos in range(0, end, 2):
            if not any(data[pos:pos+2]):
                end = pos
                break
        start = 256 * index
        self.storage[start:start+end+2] = data[:end] + b"\0\0"

    def append(self, raw):
        """004271b0. Ignore additions when eight rows are present."""
        if self.count < 8:
            self._copy(self.count, raw)
            self.count += 1

    def read(self, index):
        """0041a640. Return the units before the terminator or None."""
        if not 0 <= index < self.count:
            return None
        start = index * 256
        end = next(i for i in range(start, start+256, 2) if not any(self.storage[i:i+2]))
        return bytes(self.storage[start:end])

    def remove(self, index):
        """00427218 for an existing row. Reject invalid indices on the host."""
        if not 0 <= index < self.count:
            raise IndexError(index)
        for dest in range(index, self.count-1):
            self._copy(dest, self.read(dest+1))
        self.count -= 1


@dataclass(frozen=True)
class Actor:
    identity: int  # entity +0c
    handle: int    # entity +24


def lookup(slots, identity):
    """00414ef0 examines all 24 entries. The last matching ID wins."""
    if len(slots) != 24:
        raise ValueError("expected 24 actor slots")
    result = None
    for actor in slots:
        if actor is not None and actor.identity == identity:
            result = actor
    return result


@dataclass(frozen=True)
class Playback:
    resource: int
    duration: int
    source: int
    target: int
    others: tuple[int, ...]  # auxiliary handles including -1 sentinel


@dataclass
class EffectWindow:
    local_identity: int
    start: int
    end: int
    now: int = 0  # client +7568, passed separately from the window fields

    def resolve(self, slots, source, target, others, duration, name_id,
                resources: Mapping[tuple[int, int], int]):
        """0041edb8 up to the VISpellEffectSystem::Play call.

        Duration is the signed word supplied by the CLIENT caller. Local
        timing changes precede the checks for both handles and a resource.
        """
        a = None if source == -1 else lookup(slots, source)
        b = None if target == -1 else lookup(slots, target)
        extra = tuple(actor.handle for key in others if (actor := lookup(slots, key)))
        if len(extra) > 7:
            raise ValueError("fixture exceeds modeled auxiliary list")
        if source == self.local_identity:
            self.start = self.now
            self.end = max(self.end, signed(self.now + duration, 64))
        if a is None or b is None or -1 in (a.handle, b.handle):
            return None
        resource = resources.get((name_id, 0x15))
        if resource is None:
            return None
        return Playback(resource, duration & 0xffffffff, a.handle, b.handle, extra + (-1,))


def mastery_percent(current, delta):
    """00483778. Return the new UI value and the VIUI sound selection."""
    updated = signed(current + delta)
    if 0 <= updated <= 100:
        return updated, 11
    return (0 if updated < 0 else 100), 9


def mastery_notice(previous, received):
    """00442a68. Localized notification selection for normal point totals."""
    if received <= previous:
        return None
    return 0x65c if received-previous == 1 else 0x65b


class Fields(Reader):
    """Reuse the bounded integer reader, without assuming a character schema."""

    def i32(self):
        return int.from_bytes(self.take(4), 'little', signed=True)

    def byte(self):
        return self.take(1)[0]

    def count(self, compressed=False):
        value = self.signed() if compressed else self.i32()
        if value > MAX_ROWS:
            raise ValueError("offline row budget exceeded")
        if compressed and value < 0:
            raise ValueError("negative nested array length")
        return max(value, 0)

    def wide(self, capacity):
        length = int.from_bytes(self.take(4), 'little')
        data = self.take(2*length)
        return data if 2*(length+1) <= capacity else b""

    def prefix(self):
        return {0: self.signed(), 4: self.byte(), 5: self.byte(),
                8: self.signed(), 12: self.signed(), 16: self.byte()}

    def summary(self):
        """00443720, payload of the 0xa0-byte linked-list node."""
        return {**self.prefix(), 0x14: self.signed(), 0x18: self.wide(0x80)}

    def detail(self):
        """00443870. Preserve numeric offsets until labels are established."""
        row = self.prefix()
        row[0x11] = self.byte()
        for offset in range(0x14, 0x38, 4):
            row[offset] = self.signed()
        row[0x38] = self.wide(0x80)
        row[0xb8] = self.signed()
        row[0xbc] = self.wide(0x80)
        row[0x13c] = self.wide(0x200)
        row[0x33c] = [(self.byte(), self.signed()) for _ in range(self.count(True))]
        row[0x344] = [(self.wide(0x80), self.byte()) for _ in range(self.count(True))]
        row[0x34c] = [self.wide(0x80) for _ in range(self.count(True))]
        return row


@dataclass
class Mastery:
    """004428c0 on complete local records, successful collection allocation."""
    words: dict[int, int] = field(default_factory=dict)
    rows: list[dict] = field(default_factory=list)
    detail: dict | None = None

    def _set(self, key, offset, value):
        for row in self.rows:
            if row[8] == key:
                row[offset] = value & 255
                break

    def apply(self, record, accepted=True):
        """Return consumed bytes and external effects. accepted represents
        the result of the 004805c8 callback in branch 9."""
        r = Fields(record)
        kind, out, w = r.byte(), [], self.words
        if kind in (1, 2, 5, 6, 8, 9):
            w[0x41c] = r.i32()
        if kind == 1:
            w[8] = r.i32()
        elif kind == 3:
            previous = w.get(12, 0)
            w[12], w[16] = r.i32(), r.i32()
            if notice := mastery_notice(previous, w[12]):
                out.append(("notice", notice))
        elif kind == 4:
            w[20] = r.i32()
        elif kind in (5, 6):
            key = r.i32()
            if kind == 5:
                w[12], w[16] = r.i32(), r.i32()
            w[0xa8] = r.i32()
            for start, stop in ((0x34, 0xa8), (0x18, 0x34)):
                for offset in range(start, stop, 4):
                    w[offset] = r.signed()
            for _ in range(r.count()):
                self._set(r.i32(), 5, r.i32())
            self._set(key, 4, int(kind == 5))
            out.append(("value", w[0xa8]))
        elif kind == 7:
            self._set(r.i32(), 5, r.i32())
        elif kind == 8:
            self.rows = [r.summary() for _ in range(r.count())]
        elif kind == 9:
            self.detail = r.detail()
            out.append(("detail",))
            if not accepted:
                self.detail = None
        if kind in (1, 2, 5, 6, 8, 9):
            w[0x418] = 0
        return r.pos, out


@dataclass(frozen=True)
class CreatureUpdate:
    """0050e430. Projected input to 0050d9c0 in a stable active scene."""
    position: tuple
    angles: tuple
    scale: float
    vectors: tuple
    flags_248: int
    flags_25a: int
    flags_254: int
    field_255: int
    consumed: int

    def visibility(self, actor_flags):
        return (actor_flags & ~1) | int(bool(self.flags_25a & 0x200))

    @classmethod
    def read(cls, data):
        r = Fields(data)
        # 005100f8 sign-extends the first byte before combining all three.
        pos = tuple(int.from_bytes(r.take(3), 'big', signed=True)/128 for _ in range(3))
        step = struct.unpack('<f', bytes.fromhex('db0fc93c'))[0]
        angles = tuple(signed(r.byte(), 8)*step for _ in range(2)) + (0.,)
        r.take(19)  # scene byte, qword, two flags, two sprite keys
        scale, = struct.unpack('<f', r.take(4))
        vectors = []
        for length, factor in ((3, 21), (2, 8), (3, 63), (2, 32)):
            v = [signed(value, 8)*factor/128 for value in r.take(length)]
            vectors.extend(v + [0]*(3-length))
        r.take(8)
        flags_254 = r.byte()
        r.take(4)
        flags_248 = r.i32()
        r.take(24 + 20 + 4 + 1 + 24 + 1)
        field_255 = r.byte()
        r.take(4)
        flags_25a = int.from_bytes(r.take(2), 'little')
        r.take(4 + 6 + 4)
        return cls(pos, angles, scale, tuple(vectors), flags_248, flags_25a, flags_254, field_255, r.pos)
