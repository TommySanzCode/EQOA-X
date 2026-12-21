"""Offline snapshot, generated header, and loopback configuration checks."""
import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import prepare
import smoke


class ServerTests(unittest.TestCase):
    def test_smoke_is_loopback_only(self):
        cfg = smoke.config(55555, 55556, "test")
        self.assertEqual(cfg.count('"127.0.0.1"'), 4)
        self.assertNotIn("0.0.0.0", cfg)
        for field in ("auth_port: 0","account_port: 0","worlds_udp_port: 0",
                      "allow_auto_register: false","require_tcp_login: true"):
            self.assertIn(field,cfg)

    def test_bad_db_refused_before_sql(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.db"
            p.write_bytes(b"bad data")
            with self.assertRaisesRegex(ValueError,"pristine"):
                prepare.snapshot(p)

    def test_header_bounds(self):
        for bad in ("\n", "x"*48, "\x00", "non-ASCII \u00e8"):
            with self.assertRaisesRegex(ValueError,"Malformed spawn"):
                prepare.header([(222,333,0,0,0,0,1,bad)])
        for bad in (-5,256):
            with self.assertRaisesRegex(ValueError,"Malformed spawn"):
                prepare.header([(222,333,0,0,0,bad,1,"test")])
        for bad in (float("nan"),float("inf")):
            with self.assertRaisesRegex(ValueError,"Malformed spawn"):
                prepare.header([(222,333,bad,0,0,0,1,"test")])

    def test_database_and_c_export(self):
        counts,rows = prepare.snapshot(prepare.LOCAL/"eqoa.db")
        self.assertEqual(counts, dict(npcs=66497,quests=2503,itempattern=31970,spellpattern=2786,
                                      characters=0,accountinfo=0))
        self.assertEqual(len(rows),534)
        self.assertTrue(any(r[1] > 2**31-1 for r in rows))
        payload = prepare.header(rows)
        self.assertEqual(hashlib.sha256(payload).hexdigest(),
                         "3ca70231fef89303820eb2908529e45685eae2a5a73837566e53d1ab061356aa")
        self.assertEqual(payload,(prepare.LOCAL/"lava_npcs.h").read_bytes())
        self.assertEqual(payload.count(b"    {"),534)
        near = min(rows,key=lambda t:(t[2]-5434)**2+(t[3]-22.6875)**2+(t[4]-5295)**2)
        self.assertEqual(near,(120260,3197270917,5426.95,22.4688,5288.99,134,62,"Solusek runecaster"))

    def test_32bit_c_layout(self):
        clang = os.environ.get("CLANG") or shutil.which("clang") or "C:/msys64/mingw64/bin/clang.exe"
        if not Path(clang).is_file():
            self.skipTest("Clang unavailable")
        test = """
        #include "lava_npcs.h"
        _Static_assert(sizeof(void*)==4, "i686 target");
        _Static_assert(sizeof(EqoaLavaNpc)==76, "spawn ABI");
        _Static_assert(sizeof(eqoa_lava_npcs)==40584, "table size");
        unsigned int sample(unsigned int i) {
            return eqoa_lava_npcs[i % EQOA_LAVA_NPC_COUNT].model;
        }
        """
        subprocess.run([clang,"--target=i686-pc-windows-msvc","-ffreestanding","-std=c11",
                        "-Wall","-Wextra","-Werror","-pedantic","-fsyntax-only",
                        "-I"+str(prepare.LOCAL),"-xc","-"],input=test.encode("ascii"),check=True)

    def test_platform_overlay(self):
        base = prepare.LOCAL/"eqoa-server"
        if not base.exists():
            self.skipTest("No server checkout for this export-only test")
        original = base/"internal/gmweb/wiki_store.go"
        before = original.read_bytes()
        prepare.windows_overlay(base)
        self.assertEqual(before,original.read_bytes())
        adapted = (prepare.LOCAL/"wiki_store_windows.go").read_bytes()
        self.assertIn(b"windows.GetDiskFreeSpaceEx",adapted)
        self.assertNotIn(b"syscall.Statfs",adapted)


if __name__=="__main__":
    unittest.main()
