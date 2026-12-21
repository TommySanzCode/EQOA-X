"""Compare CLIENT item and stream ownership paths with deterministic guest memory."""
from __future__ import annotations

import ctypes as ct
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_systems import BUFFER, EE, OBJ, STREAM, cs, fixture, maps

MALLOC, FREE = 0x1008d8, 0x1009d0
NEW_ARRAY, ASSERT = 0x515f08, 0x8003c8
SLOT, MODS, QTY = 0x2fc, 0x2dc, 0x2e4
ALLOCATE = ct.CFUNCTYPE(ct.c_uint32, ct.c_void_p, ct.c_uint32)
RELEASE = ct.CFUNCTYPE(None, ct.c_void_p, ct.c_uint32)


class Heap(ct.Structure):
    _fields_ = [("bytes", ct.c_void_p), ("byte_count", ct.c_size_t),
                ("context", ct.c_void_p), ("allocate", ALLOCATE), ("release", RELEASE)]


class GuestHeap:
    """Script addresses for malloc and record free. No PS2 allocator internals."""
    def __init__(self, next_address, fail=0):
        self.next_address = next_address
        self.fail = fail
        self.allocations = 0
        self.events = []

    def allocate(self, _, size):
        self.allocations += 1
        addr = 0
        if self.allocations != self.fail:
            addr = self.next_address
            self.next_address += size
        self.events.append(("alloc", size, addr))
        return addr

    def release(self, _, addr):
        self.events.append(("free", addr))

    def install(self, cpu):
        def allocate(r):
            r[2] = self.allocate(None, r[4])
        # Inject a null at the array wrapper boundary only when requested.
        # Otherwise execute new[]/delete[] all the way to imported malloc/free.
        cpu.hooks[NEW_ARRAY if self.fail else MALLOC] = allocate
        cpu.hooks[FREE] = lambda r: self.release(None, r[4])


class Stopped(Exception):
    """Halt the oracle at an explicitly selected nonreturning path."""


def stop(r):
    raise Stopped(*r[4:7])


class Ownership(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = maps.Evidence()

    def test_compaction(self):
        cc = os.environ.get("CC") or shutil.which("clang") or shutil.which("cc")
        cc = cc or r"C:\msys64\mingw64\bin\clang.exe"
        with tempfile.TemporaryDirectory() as tmp:
            libpath = Path(tmp) / ("ownership.dll" if os.name == "nt" else "ownership.so")
            cmd = [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-O2", "-shared"]
            cmd += ["-Wl,--export-all-symbols"] if os.name == "nt" else ["-fPIC"]
            subprocess.run(cmd + ["-Iinclude", "src/eqoa_inventory.c", "-o", str(libpath)],
                           cwd=maps.ROOT, check=True)
            lib = ct.CDLL(str(libpath))
            try:
                fn = lib.eqoa_subtract_item_owned
                fn.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_size_t, ct.c_int32, ct.c_int32,
                               ct.POINTER(Heap)]
                fn.restype = ct.c_int
                self.compare(fn)
                self.guards(fn)
            finally:
                if os.name == "nt":
                    import _ctypes
                    _ctypes.FreeLibrary(lib._handle)

    def compare(self, subtract):
        rand = random.Random(0x407a38)
        cpu = EE(self.e)
        cases = failures = 0
        # Include one inactive owner and a mixture of empty and nonempty arrays.
        for layout in ([2, 3, 1, 4, 2, 1, 2], [0, 2, 0, 1, 0, 4, 3]):
            for count in range(1, 7):
                data = bytearray(rand.randbytes(8 + SLOT*(count+1)))
                struct.pack_into("<I", data, 0, count)
                for i in range(count+1):
                    addr = (0x4004 + 0x80*i) if layout[i] else 0
                    struct.pack_into("<iIi", data, 8+SLOT*i+MODS, layout[i], addr, 12+i)
                for slot in range(count):
                    num_allocs = sum(n > 0 for n in layout[slot+1:count])
                    for fail in range(num_allocs+1):
                        for amount in ([12+slot] if fail else [0, 5, 12+slot]):
                            cpu.mem[OBJ:OBJ+len(data)] = data
                            cpu.mem[0x4000:BUFFER] = rand.randbytes(BUFFER-0x4000)
                            live = (ct.c_uint8 * len(data)).from_buffer_copy(data)
                            memory = (ct.c_uint8 * BUFFER).from_buffer_copy(cpu.mem)
                            # Exercise 4- and 8-byte aligned unaligned-pair instructions.
                            start = 0x8000 + 4*(cases % 2)
                            oracle, host = GuestHeap(start, fail), GuestHeap(start, fail)
                            heap = Heap(ct.addressof(memory), BUFFER, None,
                                        ALLOCATE(host.allocate), RELEASE(host.release))
                            cpu.hooks.clear()
                            oracle.install(cpu)
                            cpu.run(0x408ab0, OBJ, slot, amount)
                            status = subtract(live, ct.byref(live, 8), count+1, slot, amount, heap)
                            self.assertEqual(status, 3 if fail else 0)
                            self.assertEqual(oracle.events, host.events)
                            self.assertEqual(bytes(live), cpu.mem[OBJ:OBJ+len(data)])
                            self.assertEqual(bytes(memory)[0x4000:], cpu.mem[0x4000:BUFFER])
                            self.assertEqual(cpu.mem[OBJ+8+SLOT*count:OBJ+len(data)],
                                             data[8+SLOT*count:])
                            failures += bool(fail)
                            cases += 1
        self.assertTrue({0x406df8, 0x407aa0, 0x407aac, 0x4079f0, 0x515d84, 0x515ea0}
                        <= cpu.visited)
        print(f"{cases} owned item comparisons ({failures} injected nulls), "
              f"{cpu.steps} steps, {len(cpu.visited)} distinct PCs")

    def guards(self, subtract):
        memory = (ct.c_uint8 * 512)()
        host = GuestHeap(0x120)
        heap = Heap(ct.addressof(memory), 512, None, ALLOCATE(host.allocate), RELEASE(host.release))
        for n, address in [(-1, 128), (0x20000000, 64), (1, 0), (0, 64),
                           (1, 510), (2, 0xfffffffc), (1, 140), (1, 160)]:
            data = bytearray(8 + 3*SLOT)
            struct.pack_into("<I", data, 0, 2)
            for i, descriptor in enumerate(((n, address), (2, 128), (1, 160))):
                struct.pack_into("<iIi", data, 8 + i*SLOT + MODS, *descriptor, 1)
            live = (ct.c_uint8 * len(data)).from_buffer_copy(data)
            self.assertEqual(subtract(live, ct.byref(live, 8), 3, 0, 1, heap), 1)
            self.assertEqual(bytes(live), data)
        self.assertFalse(host.events)

    def test_malloc_behavior(self):
        self.assertEqual(self.e.reloc[0x515d84]["symbol"], "malloc")
        self.assertEqual(self.e.reloc[0x515ea0]["symbol"], "free")
        self.assertEqual(self.e.read(0x523fb0), 0)
        self.assertEqual(self.e.strings[0x53ffe0], "9bad_alloc")
        cpu = EE(self.e)
        heap = GuestHeap(0x2000, fail=1)
        cpu.hooks[MALLOC] = lambda r: r.__setitem__(2, heap.allocate(None, r[4]))
        cpu.hooks[0x5176a0] = stop
        with self.assertRaises(Stopped) as why:
            cpu.run(NEW_ARRAY, 8)
        self.assertEqual(why.exception.args[0], 4)
        self.assertEqual(heap.events, [("alloc", 8, 0)])
        self.assertEqual(cpu.run(NEW_ARRAY, 0), 0x2000)
        self.assertEqual(heap.events[-1], ("alloc", 1, 0x2000))

        class WithHandler(EE):
            def read(self, a, n=4):
                return 0x200000 if a == 0x523fb0 else super().read(a, n)
        cpu = WithHandler(self.e)
        heap = GuestHeap(0x2000, fail=1)
        cpu.hooks[MALLOC] = lambda r: r.__setitem__(2, heap.allocate(None, r[4]))
        cpu.hooks[0x200000] = lambda r: heap.events.append(("handler",))
        self.assertEqual(cpu.run(NEW_ARRAY, 24), 0x2000)
        self.assertEqual(heap.events, [("alloc", 24, 0), ("handler",), ("alloc", 24, 0x2000)])

    def test_stream_owners(self):
        for old, new in ((0, 0), (0, 1), (1, 3), (3, 0), (3, 1)):
            cpu, expected = fixture(self.e, new)
            before = bytes(cpu.mem[OBJ:BUFFER])
            cpu.run(0x4f4558, STREAM, OBJ)
            end = cpu.read(STREAM+12)
            self.assertEqual(cs.decode(bytes(cpu.mem[BUFFER:BUFFER+end])), expected)
            cpu.mem[OBJ:BUFFER] = bytes(BUFFER-OBJ)
            # Seed old descriptors in a second heap. Child arrays must be freed
            # before their container. Model the expected traversal independently.
            events = []
            old_addr, new_addr = 0x8000, 0x800
            for array in cs.ARRAYS:
                if old:
                    parent = old_addr
                    cpu.store(OBJ + array.offset, old)
                    cpu.store(OBJ + array.offset+4, parent)
                    old_addr += old*array.stride
                    if array.extra == "nested":
                        for row in range(old):
                            field = parent + row*array.stride + cs.CHAT_ITEM.offset
                            cpu.store(field, old)
                            cpu.store(field+4, old_addr)
                            events.append(("free", old_addr))
                            old_addr += old*cs.CHAT_ITEM.stride
                    events.append(("free", parent))
                if new:
                    sizes = [new*array.stride]
                    if array.extra == "nested":
                        sizes.extend([new*cs.CHAT_ITEM.stride]*new)
                    for size in sizes:
                        events.append(("alloc", size, new_addr))
                        new_addr += size
            heap = GuestHeap(0x800)
            heap.install(cpu)
            cpu.init.clear()  # execute all 17 real initializers
            self.assertEqual(cpu.run(0x4f4658, STREAM, OBJ), STREAM)
            self.assertEqual(cpu.read(STREAM+16), end)
            self.assertEqual(cpu.read(STREAM+20), 0)
            self.assertEqual(cpu.mem[OBJ:0x8000], before[:0x8000-OBJ])
            self.assertEqual(heap.events, events)
            self.assertLess(old_addr, BUFFER)
            self.assertLess(new_addr, 0x8000)
            print(f"reader {old}->{new} rows, {len(events)} heap calls, "
                  f"{cpu.steps} writer + reader steps")

    def test_reader_allocation_failure(self):
        # Fail every allocation in turn at new[] return, including child arrays.
        cpu, _ = fixture(self.e, 1)
        cpu.run(0x4f4558, STREAM, OBJ)
        for fail in range(1, 18):
            cpu.mem[OBJ:BUFFER] = bytes(BUFFER-OBJ)
            cpu.store(STREAM+16, 0)
            cpu.store(STREAM+20, 0)
            cpu.init.clear()
            heap = GuestHeap(0x800, fail=fail)
            heap.install(cpu)
            cpu.hooks[ASSERT] = stop
            with self.assertRaises(Stopped) as why:
                cpu.run(0x4f4658, STREAM, OBJ)
            self.assertEqual(why.exception.args, (0x53d6d8, 0x53d6e8, 71))
            self.assertEqual(len(heap.events), fail)
            self.assertEqual(heap.events[-1][-1], 0)
            field = list(cpu.arrays)[fail-1]
            self.assertEqual((cpu.read(field), cpu.read(field+4)), (1, 0))

    def test_stream_bounds(self):
        # Observe valid lengths, skip-on-overflow and short reads separately.
        for routine, width, capacity in ((0x503dc0, 1, 24), (0x503e68, 2, 128),
                                         (0x503e68, 2, 32)):
            for length in (capacity-1, capacity, capacity+1):
                payload = bytes([0x61, 0x62])*length
                size = length * width
                for short in (0, 1):
                    cpu = EE(self.e)
                    cpu.store(STREAM+4, BUFFER)
                    cpu.store(STREAM+12, 4+size-short)
                    cpu.store(BUFFER, length)
                    cpu.mem[BUFFER+4:BUFFER+4+size] = payload[:size]
                    initial = bytearray([0x55] * (capacity*width+8))
                    cpu.mem[OBJ:OBJ+len(initial)] = initial
                    cpu.run(routine, STREAM, OBJ, capacity*width)
                    self.assertEqual(cpu.read(STREAM+16), 4 if short else 4+size)
                    self.assertEqual(cpu.read(STREAM+20), short)
                    terminator = size if length < capacity else 0
                    if not short and terminator:
                        initial[:size] = payload[:size]
                    initial[terminator:terminator+width] = bytes(width)
                    self.assertEqual(cpu.mem[OBJ:OBJ+len(initial)], initial)
                    if short:
                        cpu.run(0x503ba0, STREAM, OBJ, 1, 1)
                        self.assertEqual(cpu.read(STREAM+16), 4)
                        self.assertEqual(cpu.read(STREAM+20), 1)
                        self.assertEqual(cpu.mem[OBJ:OBJ+len(initial)], initial)

    def test_evidence(self):
        import json
        from tools import inventory_evidence
        data = inventory_evidence.report(self.e)
        self.assertEqual(len(data["reader_ownership"]), 17)
        self.assertEqual(data, json.loads((maps.OUT / "inventory_ownership.json").read_bytes()))


if __name__ == "__main__":
    unittest.main()
