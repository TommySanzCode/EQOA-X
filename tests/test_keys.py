"""Compare three C11 key handlers with their linked CLIENT instructions."""
import csv
import ctypes as ct
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_systems import EE, OBJ, maps, signed


class KeyMachine(EE):
    """Inject the edit global without mutating the ELF or its in-memory copy."""
    mode = 0

    def read(self, a, n=4):
        if a == 0x522c10 and n == 4:
            return self.mode
        return super().read(a, n)

    def store(self, a, v, n=4):
        if a not in self.allowed or n != 4:
            raise AssertionError(f"unexpected write at {a:#x}")
        super().store(a, v, n)


class Edit(ct.Structure):
    _fields_ = [("stored", ct.c_int32), ("field_30", ct.c_int32)]


class Keys(unittest.TestCase):
    def test_key_up(self):
        cc = os.environ.get("CC") or shutil.which("clang") or shutil.which("cc")
        cc = cc or r"C:\msys64\mingw64\bin\clang.exe"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ("keys.dll" if os.name == "nt" else "keys.so")
            cmd = [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-O2", "-shared"]
            cmd += ["-Wl,--export-all-symbols"] if os.name == "nt" else ["-fPIC"]
            subprocess.run(cmd + ["-Iinclude", "src/eqoa_keys.c", "-o", str(path)],
                           cwd=maps.ROOT, check=True)
            lib = ct.CDLL(str(path))
            try:
                self.compare(lib)
            finally:
                if os.name == "nt":
                    import _ctypes
                    _ctypes.FreeLibrary(lib._handle)

    def compare(self, lib):
        e = maps.Evidence()
        cpu = KeyMachine(e)
        with (maps.GHIDRA / "leaves_asm.tsv").open(encoding="utf8") as f:
            asm = {int(row["address"], 16): int(row["word"], 16)
                   for row in csv.DictReader(f, delimiter="\t")}
        expected = set()
        cases = 0
        for pc, length, table, off, fn in (
                (0x488bd0, 64, 0x531c40, 0x348, lib.eqoa_cs_inbox_key_up),
                (0x4d3cc0, 80, 0x539fa8, 0xb744, lib.eqoa_read_cs_key_up),
                (0x491cc0, 80, 0x532b90, 0x180, lib.eqoa_edit_key_up)):
            self.assertEqual(e.pointer(table + 0x24), pc)
            for site in range(pc, pc+length, 4):
                self.assertEqual(e.read(site), asm[site])
                expected.add(site)
            edit = pc == 0x491cc0
            addr = OBJ + off
            cpu.allowed = {addr, OBJ+0x30} if edit else {addr}
            fn.argtypes = ([ct.POINTER(Edit), ct.c_int32, ct.c_int32] if edit else
                           [ct.c_int32, ct.c_int32])
            fn.restype = None if edit else ct.c_int32
            for released in (-2147483648, -1, *range(257), 2147483647):
                for stored in (released, 0, 0x8a, -1, 0x1234):
                    for mode in ((0, 1, 2, -1) if edit else (0,)):
                        cpu.mode = mode
                        cpu.store(addr, stored)
                        if edit:
                            cpu.store(OBJ+0x30, 0x6789)
                        cpu.run(pc, OBJ, released)
                        if edit:
                            state = Edit(stored, 0x6789)
                            fn(ct.byref(state), released, mode)
                            self.assertEqual(state.field_30, cpu.read(OBJ+0x30))
                            result = state.stored
                        else:
                            result = fn(stored, released)
                        self.assertEqual(result, signed(cpu.read(addr)), (pc, released, stored, mode))
                        cases += 1
        self.assertEqual(cpu.visited, expected)
        print(f"{cases} key-up comparisons, {len(expected)} instruction addresses, {cpu.steps} steps")


if __name__ == "__main__":
    unittest.main()
