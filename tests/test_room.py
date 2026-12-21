"""Independent byte checks and state perturbations for linked room 206."""
from pathlib import Path
import json
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.pose_oracle import PoseEE
from tools.room_reference import candidates, KNOWN_XEMU
from tools.room_trace import (
    CAMERA, LAVA, OUT, RASTER, ROOM, ROOM_INDEX, SCENE, VIEW, ZONE,
    Evidence, RoomEE, iter_strips, report, resources
)


class RoomTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = Evidence()
        cls.data = LAVA.read_bytes()
        cls.cpu = RoomEE(cls.evidence, cls.data, (17, 6, 11)).load()
        cls.result = report(cls.cpu)

    def test_handles_and_reference_pairs(self):
        r = self.result
        self.assertEqual(r, json.loads((OUT/"room_trace.json").read_bytes()))
        self.assertEqual(r["fixture_handles"], dict(sprite=17, palette=6, primitive=11))
        self.assertEqual(r["room_flags"], [3, 7, 1])
        self.assertEqual(r["released"], [41, 42])
        self.assertEqual(r["linked_unique_pcs"], 5337)
        self.assertEqual([item["key"] for item in r["requests"]], ["0x0ab25ba3", "0x1d958679"])
        self.assertEqual([(m["material"], m["strips"], m["geometry_qw"], m["material_qw"])
                          for m in r["runs"]],
                         [(1,22,262,19), (2,75,1049,19), (3,6,138,19), (4,28,324,19), (5,156,2428,36)])
        self.assertEqual((r["strips"], r["vertices"], r["matched_geometry_bytes"]),
                         (287, 1670, 67216))
        self.assertEqual(r["geometry_sha256"],
                         "fccafc97576521f14aef9c5e175454043a8bcab81fc47471b5e799977aa3b6fd")
        self.assertTrue(all(pc in self.cpu.visited for pc in
                            (0x854ff8,0x8b2258,0x851178,0x859880,0x84e3b8,0x81a468,
                             0x88e0d8,0x822bf0,0x81ffa0,0x82abb8,0x82b280,0x819238)))

    def test_palette_and_second_pass(self):
        r = self.result
        self.assertEqual(len(r["surfaces"]), 9)
        self.assertEqual(sum(s["matched_index_bytes"] for s in r["surfaces"].values()), 310528)
        self.assertEqual(sum(s["cached_levels"] for s in r["surfaces"].values()), 37)
        self.assertEqual([m["runtime_flags"] for m in r["materials"]], [19]*6+[23,51])
        self.assertEqual([[(l["slot"], l["blend"]) for l in m["layers"]] for m in r["materials"]],
                         [[(0,0)],[(1,0)],[(2,0)],[(3,0)],[(4,0)],[(5,0),(6,4)],[(7,0)],[(8,0),(6,4)]])
        p = self.cpu.packets()[5]
        self.assertEqual(struct.unpack_from("<I", p, 12)[0], 0x6c2301b3)
        for i, (test, alpha, opacity) in enumerate(((0x5080b,0x64,128), (0x53001,0x89,64))):
            q = 32+272*i
            self.assertEqual(struct.unpack_from("<Q", p, q+32)[0], test)
            self.assertEqual(struct.unpack_from("<Q", p, q+48)[0], 0x8000000000 | alpha)
            self.assertEqual(struct.unpack_from("<f", p, q+220)[0], opacity)

    def test_different_slots_reuse_and_blend_change(self):
        c = RoomEE(self.evidence, self.data, (0, 23, 3)).load()
        r = report(c)
        self.assertEqual(r["fixture_handles"], dict(sprite=0, palette=23, primitive=3))
        self.assertEqual(r["runs"], self.result["runs"])
        self.assertEqual(c.read(ROOM+0x1c), 0)
        self.assertEqual(c.run(0x8b10d0, ZONE, ROOM_INDEX, VIEW), 0)
        self.assertEqual(len(c.material_calls), 5)
        c.store(SCENE+0x544, 2)
        self.assertEqual(c.run(0x8b10d0, ZONE, ROOM_INDEX, VIEW), 0)
        self.assertEqual(c.material_calls[5:], c.material_calls[:5])
        self.assertEqual(c.read(RASTER+0x4c18), 5)  # no new LRU allocations
        second = c.material_calls[1]
        c.store(second+0x3c, 1)
        c.store(second+0x20, 1)
        c.material_calls.clear()
        self.assertEqual(c.run(0x87fd28, SCENE, CAMERA, c.sprite_handle, 1), 1)
        self.assertEqual(c.material_calls, [ptr for ptr in self.cpu.material_calls if ptr != second])
        self.assertEqual(c.run(0x87fd28, SCENE, CAMERA, c.sprite_handle, 2), 1)
        self.assertEqual(c.material_calls[-1], second)
        self.assertEqual(struct.unpack_from("<Q", c.packets()[2], 64)[0], 0x53001)

    def test_inputs_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "revision"):
            resources(self.data[:128])
        with self.assertRaisesRegex(ValueError, "pool head"):
            RoomEE(self.evidence, self.data, (64, 6, 11))
        first = next(iter_strips(self.data))[2]
        self.assertEqual((len(first), first[-4:]), (240, b"\x25\x02\x00\x14"))


class RoomOpcodes(unittest.TestCase):
    def test_word_merge_in_both_directions(self):
        vm = PoseEE()
        for shift in range(4):
            with self.subTest(alignment=shift):
                vm.mem[0x400:0x408] = bytes.fromhex("ffeeddbbccaa9988")
                vm.mem[0x500:0x508] = b"."*8
                vm.words = {0x100:0x88820003, 0x104:0x98820000,  # LWL, LWR
                            0x108:0xa8a20003, 0x10c:0xb8a20000,  # SWL, SWR
                            0x110:0x03e00008, 0x114:0}
                v = vm.run(0x100, 0x400+shift, 0x500+shift)
                raw = vm.mem[0x400+shift:0x404+shift]
                self.assertEqual(v, int.from_bytes(raw, "little", signed=True))
                self.assertEqual(vm.mem[0x500:0x508], b"."*shift+raw+b"."*(4-shift))

    def test_shift_mask_and_budget(self):
        vm = PoseEE()
        vm.words = {0x100:0x00041042, 0x104:0x00451024,  # SRL 1, AND
                    0x108:0x03e00008, 0x10c:0}
        self.assertEqual(vm.run(0x100, -1, 0xfff00000), 0x7ff00000)
        vm.words = {0x100:0x000417f8, 0x104:0x0002107b,  # DSLL 31, DSRA 1
                    0x108:0x03e00008, 0x10c:0}
        self.assertEqual(vm.run(0x100, -3), -3 << 30)
        with self.assertRaisesRegex(AssertionError, "budget"):
            vm.run(0x100, -3, step_limit=1)


class ReferenceScope(unittest.TestCase):
    def test_names_only_and_skip(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("SAMPLE.P2S", "sample.GS.ZST", ".git/private.pcapng",
                         "retail.PCAPNG", KNOWN_XEMU, "PCSX2SaveStateImporter.java"):
                path = root/name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.touch()
            with patch.object(Path, "open", side_effect=AssertionError("unexpected content read")):
                counts, errors = candidates(root)
            self.assertEqual(errors, 0)
            self.assertEqual(counts, {".p2s":1, ".gs.zst":1, ".pcapng":1,
                                      "xemu_prototype":1, "pcsx2_name":1, "retail_name":1})


if __name__ == "__main__":
    unittest.main()
