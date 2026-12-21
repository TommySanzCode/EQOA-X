"""New offline decoder of the full-character stream candidate at CLIENT 004f4658.

This accepts a single unframed record. Numeric offsets refer to reconstructed
in-memory fields. Collection names are inferences from nearby key metadata.
Unknown integers and byte sequences are kept losslessly. See docs/SYSTEMS.md.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
from typing import NamedTuple


class Array(NamedTuple):
    offset: int
    label: str
    stride: int
    # Each integer in this tuple is a byte offset, in stream order.
    signed: tuple[int, ...]
    extra: str = ""


def words(count: int) -> tuple[int, ...]:
    return tuple(range(0, 4 * count, 4))


# The order here is the order of calls in 004f4558 and 004f4658.
ARRAYS = (
    Array(0x98, "CHARACTER_ITEMS", 40, words(8), "word"),
    Array(0xa0, "CHARACTER_ABILITIES", 24, words(6)),
    Array(0xa8, "CHARACTER_ATTRIBUTES", 12, words(3)),
    Array(0xb0, "CHARACTER_INFLUENCES", 36, words(6) + (28, 32)),
    Array(0xb8, "CHARACTER_QUEST_TOKENS", 12, words(3)),
    Array(0xc0, "CHARACTER_QUEST_HISTORY_TOKENS", 12, words(3)),
    Array(0xc8, "CHARACTER_FACTION_RATINGS", 12, words(3)),
    Array(0xd0, "CHARACTER_BANK_ITEMS", 24, words(6)),
    Array(0xd8, "CHAR_CHAT_MENUS", 16, words(2), "nested"),
    Array(0xe0, "CHAR_ABILITY_EFFECTS", 32, words(8)),
    Array(0xe8, "CHAR_IGNORE_ENTRIES", 12, words(3)),
    Array(0xf0, "CHARACTER_AUCTIONS", 40, words(9), "byte"),
    Array(0xf8, "CHARACTER_BIDS", 24, words(5), "byte"),
    Array(0x100, "CHARACTER_SKILLS", 20, words(5)),
    Array(0x108, "CHARACTER_RECIPES", 20, words(3)),
    Array(0x120, "CHARACTER_MASTERIES", 12, words(3)),
)
CHAT_ITEM = Array(8, "CHAR_CHAT_MENU_ITEM", 0x150, words(4), "wide_strings")
HEADER_INTS = tuple(range(0x20, 0x7c, 4)) + (0x110, 0x114, 0x118, 0x11c, 0x7c)

# Reader limits only. No corresponding client maxima have been established.
MAX_BYTES = 16 << 20
MAX_ROWS = 100_000


class Reader:
    def __init__(self, data: bytes):
        if len(data) > MAX_BYTES:
            raise ValueError("input exceeds offline reader budget")
        self.data = data
        self.pos = 0
        self.remaining_rows = MAX_ROWS

    def take(self, size: int) -> bytes:
        if size < 0 or self.pos + size > len(self.data):
            raise ValueError(f"truncated stream at {self.pos:#x}")
        self.pos += size
        return self.data[self.pos - size:self.pos]

    def signed(self) -> int:
        value = 0
        for shift in range(0, 35, 7):
            b = self.take(1)[0]
            if shift == 28 and b > 15:
                raise ValueError("integer exceeds 32 bits")
            value |= (b & 127) << shift
            if b < 128:
                if shift and not b:
                    raise ValueError("nonminimal integer")
                return (value >> 1) ^ -(value & 1)
        raise ValueError("unterminated integer")

    def string_bytes(self, width: int, buffer_size: int) -> str:
        count, = struct.unpack("<I", self.take(4))
        if (count + 1) * width > buffer_size:
            raise ValueError("text exceeds inferred field capacity")
        return self.take(count * width).hex()

    def array(self, layout: Array) -> list[dict]:
        count = self.signed()
        if not 0 <= count <= self.remaining_rows:
            raise ValueError("negative count or offline row budget exceeded")
        self.remaining_rows -= count
        rows = []
        for _ in range(count):
            row = {hex(offset): self.signed() for offset in layout.signed}
            if layout.extra == "word":
                row["0x20"] = self.take(4).hex()
            elif layout.extra == "byte":
                row[hex(layout.signed[-1] + 4)] = self.take(1)[0]
            elif layout.extra == "nested":
                row["0x8"] = self.array(CHAT_ITEM)
            elif layout.extra == "wide_strings":
                row["0x10"] = self.string_bytes(2, 0x100)
                row["0x110"] = self.string_bytes(2, 0x40)
            rows.append(row)
        return rows


def decode(data: bytes) -> dict:
    stream = Reader(data)
    fields = {"0x0": stream.signed(), "0x4": stream.signed(),
              "0x8": stream.string_bytes(1, 24)}
    fields.update((hex(offset), stream.signed()) for offset in HEADER_INTS)
    for offset in (0x80, 0x8c):
        fields[hex(offset)] = stream.take(12).hex()
    arrays = {layout.label: stream.array(layout) for layout in ARRAYS}
    if stream.pos != len(data):
        raise ValueError(f"trailing bytes after record at {stream.pos:#x}")
    return {"header": fields, "arrays_by_inferred_name": arrays}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    with args.file.open("rb") as source:
        print(json.dumps(decode(source.read(MAX_BYTES + 1)), indent=2))
