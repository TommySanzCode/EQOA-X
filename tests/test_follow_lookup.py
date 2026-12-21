"""Controlled changes in the actor pool between two actual CLIENT lookups."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.frame_ee import FrameEE
from tools.map_systems import Evidence


class FollowLookup(unittest.TestCase):
    def test_changed_actor_pool(self):
        evidence = Evidence()
        client, local, target, replacement = 0x10000, 0xb0000, 0xb0100, 0xb0200
        slot = client + 0x7500 + 23*4
        for change in ('stable', 'removed', 'replaced', 'different_id', 'lost_handle'):
            with self.subTest(change=change):
                m = FrameEE(evidence)
                for address, value in (
                    (client+0x78, 1), (client+0x7c, 46), (client+0x71f8, 45),
                    (client+0x2bd74, 1), (client+0x2bd7c, 46), (client+0x2be4c, 1),
                    (client+0x7500, local), (local+12, 45), (local+0x24, 0xc0000),
                    (slot, target), (target+12, 46), (target+0x24, 0xc0100),
                    (replacement+12, 46), (replacement+0x24, 0xc0200)):
                    m.store(address, value)
                lookups = []
                m.watch[0x40f8c0] = lambda r: lookups.append(r[2])
                m.watch[0x40f938] = lambda r: lookups.append(r[2])

                def interpose(r):
                    self.assertEqual(m.read(client+0x78), 1)
                    if change == 'removed':
                        m.store(slot, 0)
                    elif change == 'replaced':
                        m.store(slot, replacement)
                    elif change == 'different_id':
                        m.store(target+12, 47)
                    elif change == 'lost_handle':
                        m.store(target+0x24, -1)

                m.watch[0x40f930] = interpose
                found = change in ('stable', 'replaced')
                m.run(0x40f880, registers={17:client, 20:local},
                      stop=0x40f950 if found else 0x40fcc0)
                missing = change in ('removed', 'different_id')
                second = 0 if missing else replacement if change == 'replaced' else target
                self.assertEqual(lookups, [target, second])
                self.assertEqual(m.read(client+0x78), int(found))
                self.assertEqual(0x40f940 in m.visited, missing)
                self.assertEqual(0x40fcb8 in m.visited, change == 'lost_handle')
                self.assertNotIn(0x40f89c, m.visited)


if __name__ == '__main__':
    unittest.main()
