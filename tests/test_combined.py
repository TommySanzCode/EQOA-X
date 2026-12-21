"""Joint loader, placement, collision and ownership regression tests."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.combined_audit import audit
from tools.map_systems import OUT


class CombinedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit()
        cls.rows = {q['tick']:q for q in cls.report['ticks']}
        cls.frames = {q['tick']:q for q in cls.report['frames']}

    def test_regenerate_linked_report(self):
        self.assertEqual((OUT/'combined.json').read_bytes(),
                         (json.dumps(self.report,indent=2)+'\n').encode())
        self.assertEqual(self.report['counts'],dict(lists=55,solid=555,flags=180,substeps=45))

    def test_room_boundaries_and_replacements(self):
        rows = self.rows
        self.assertEqual(rows[5]['rooms']['204'],dict(slot=4,flags=1))
        self.assertEqual(rows[5]['proxies'],14)
        self.assertEqual(rows[10]['rooms']['206']['flags'],0x19)
        self.assertEqual(rows[12]['rooms']['206']['flags'],0x39)
        self.assertEqual([rows[i]['events']['update'] for i in (12,22,33)],[14,10,14])
        self.assertEqual([rows[i]['links'] for i in (12,22,23,33,34)],[33,53,22,53,33])
        self.assertEqual(rows[22]['order']['204'][0],'206/13')
        self.assertIn('204/1',rows[22]['order']['206'])
        self.assertEqual([rows[i]['events']['destroy'] for i in (23,34)],[14,10])
        self.assertEqual(rows[26]['rooms']['206']['slot'],27)

    def test_shared_sources_survive_release(self):
        opens = [k for t in self.rows.values() for k in t['opens']]
        for key,slot,refs in [('1cca51ee',5,[6,10,4,10,6]),('b3989c3d',26,[1,2,1,2,1])]:
            self.assertEqual(opens.count(key),1)
            values = [self.rows[i]['sources'][key] for i in (12,22,23,33,34)]
            self.assertEqual(values,[dict(slot=slot,refs=n) for n in refs])
        self.assertEqual(opens.count('1d958679'),2)
        self.assertEqual(self.report['teardown'],[[3,3],[2,2],[1,1],[0,0]])

    def test_filtered_casts(self):
        self.assertEqual([[q[mode]['winner'] for mode in ('plain','exclude','floor')]
                         for q in self.report['controls']],
                         [['runner','206/1','206/1'],['runner','miss','miss'],['206/1']*3])

    def test_lod_particle_and_nearby_winner(self):
        self.assertEqual(sum(len(g['casts']) for g in self.report['grids']),384)
        hits = {q['site']:q['winner'] for q in self.report['grids'][4]['casts'] if q['radius']}
        self.assertEqual(self.report['sites']['204/0']['tag'],'2a00')
        self.assertEqual(hits['204/0'],'204/0')
        self.assertEqual(self.report['sites']['204/3']['tag'],'c100')
        self.assertEqual(hits['204/3'],'204/2')

    def test_previous_fraction_is_strict(self):
        count = 0
        for f in self.frames.values():
            solids = f['solids']
            for i,q in enumerate(solids):
                if q['limit']==1:
                    continue
                count += 1
                previous = solids[i-1]
                self.assertEqual(q['pc'],'008a2df0')
                self.assertEqual(q['limit'],previous['hit'][0])
                for field in ('start','end','radius'):
                    self.assertEqual(q[field],previous[field])
                self.assertIsNone(q['hit'])
        self.assertEqual(count,17)
        self.assertEqual(self.frames[12]['solids'][6]['winner'],'lead')

    def test_support_and_landing(self):
        self.assertEqual([self.frames[i]['flags'] for i in (12,22,23,24,31,34)],
                         [3,3,2,0,0x403,0x403])
        self.assertEqual([(t,f['landing']) for t,f in self.frames.items() if f['landing']],
                         [(31,16)])
        self.assertEqual(self.rows[31]['proxies'],14)
        self.assertEqual(self.frames[31]['position'][1],22.688499450683594)
        self.assertTrue(any(q['winner']=='ground' for q in self.frames[31]['solids']))


if __name__=='__main__':
    unittest.main()
