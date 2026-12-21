"""Compare reconstructed collision data to checked guest memory and dispatch calls."""
import json
from hashlib import sha256
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.collision_geometry import LAVA, ROOM_COLLISION, ZONE_TRANSLATIONS, parse, room206
from tools.collision_geometry_audit import OUT, extract, export_obj, room_faces
from tools.collision_geometry_ee import verify
from tools.pose_oracle import PoseEE


class CollisionGeometry(unittest.TestCase):
    def test_room_handles_arrays_and_faces(self):
        report = json.loads((OUT/'collision_geometry.json').read_bytes())
        expected = next(r for r in report['linked_cases'] if r['room_load'])
        cpu = verify()
        self.assertEqual(len(cpu.faces), 1096)
        self.assertEqual(cpu.steps, expected['steps'])
        self.assertEqual(len(cpu.culls), 257)
        self.assertTrue({0x8506d8, 0x8aa490, 0x8a5038, 0x8a5948, 0x8a6588} <= cpu.visited)
        g = room206()
        self.assertEqual(g.counts, (10, 246, 1588))
        self.assertEqual(sha256(g.arrays).hexdigest(), expected['array_sha256'])
        self.assertEqual(room_faces(), (OUT/'collision_geometry_206.tsv').read_bytes())
        self.assertEqual(sha256((OUT/'collision_geometry.tsv').read_bytes()).hexdigest(),
                         report['inventory_sha256'])
        self.assertEqual(g, extract('DATA2/LAVASTM.ESF', ROOM_COLLISION))
        cpu.check_translations(LAVA.read_bytes(), ZONE_TRANSLATIONS, g.translations)
        self.assertTrue({0x854df8,0x83aac8,0x83aa38} <= cpu.visited)

    def test_empty_and_malformed(self):
        d = LAVA.read_bytes()
        self.assertEqual(parse(d, 4946935).triangles, ())
        with self.assertRaisesRegex(ValueError, 'translation'):
            parse(d, ROOM_COLLISION)
        data = bytearray(d[ROOM_COLLISION:2087827])
        for offset, value, message in [(32, 2, 'strip'), (20, 100, 'length'), (16, 11, 'groups')]:
            bad = data.copy()
            struct.pack_into('<i', bad, offset, value)
            with self.assertRaisesRegex(ValueError, message):
                parse(bad, 0, room206().translations)

    def test_strip_export(self):
        g = room206()
        with TemporaryDirectory() as root:
            dest = Path(root)/'mesh.obj'
            export_obj(g, dest)
            text = dest.read_text()
            self.assertEqual(text.count('\nf '), 1096)
            self.assertEqual(text.count('\ng '), 246)
            with self.assertRaises(FileExistsError):
                export_obj(g, dest)

    def test_supplied_group_changes_and_type_narrowing(self):
        shifts = ((100.,-20.,4.),(-80.,10.,8.))
        vertices = b''.join(struct.pack('<3hbB',x*5-1,x-7,x+3,x%2,x) for x in range(4))
        payload = struct.pack('<5i',3,2,3,12,5)+b''.join(
            struct.pack('<3i',4,g,k)+vertices for g,k in ((8,1),(8,65535),(3,0x10002)))
        source = struct.pack('<HHII',0x4200,2,len(payload),0)+payload
        g = parse(source,0,shifts)
        cpu = verify(sample=(g,source))
        self.assertEqual([face[-1] for face in cpu.faces],[1,1,-1,-1,2,2])
        self.assertEqual(len(cpu.culls),6)

    def test_accumulator_and_nor(self):
        cpu = PoseEE()
        # MTLO a0, MADD v0,a1,a2, JR ra, NOP
        cpu.words = {4: 0x00800013, 8: 0x70a61000, 12: 0x03e00008, 16: 0}
        self.assertEqual(cpu.run(4, 0x7fffffff, 2, 12), -2147483625)
        self.assertEqual(cpu.run(4, 500, -7, 12), 416)
        cpu.words[8] = 0x00a61027
        self.assertEqual(cpu.run(4, 0, 0x21, 4), -38)


if __name__ == '__main__':
    unittest.main()
