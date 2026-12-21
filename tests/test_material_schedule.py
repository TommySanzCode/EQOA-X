"""Linked UI dispatch controls. Each suite run uses a fresh in-memory SETUP image."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.material_schedule import OUT, encode, report


class MaterialScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = report()

    def test_report(self):
        self.assertEqual((OUT/'material_schedule.json').read_bytes(),encode(self.data))

    def test_backgrounds(self):
        self.assertEqual([(b['name'],b['key'],b['pos']) for b in self.data['backgrounds']],
                         [('splash00.tga','0xb42188d3',1876225),
                          ('splash10.tga','0xafa5d446',2139433)])
        for b in self.data['backgrounds']:
            self.assertEqual([b[k] for k in ['archive','width','height','format']],
                             ['DATA2/SETUP.CSF',512,512,1])

    def test_initial_sequence(self):
        frame = self.data['initial']
        self.assertEqual(self.data['initial_count'],20)
        self.assertEqual(frame['status'],[0]*4)
        self.assertEqual(frame['panel'],[320,246,470,196])
        self.assertEqual(frame['order'],['begin',43,44,'panel',41,'end'])
        self.assertEqual([(d['handle'],d['blend'],d['xy']) for d in frame['draws']],
                         [(43,0,[0,0]),(44,0,[320,0]),(41,3,[105,161])])

    def test_status_matrix(self):
        self.assertEqual(len(self.data['updates']),40)
        for p,hi,secondary,last,flag,height,icon,strings in self.data['updates']:
            with self.subTest(status=(p,hi,secondary,last)):
                show = (p==0 and hi==0) or (p in (2,3,4) and secondary!=3)
                self.assertEqual(bool(icon),show)
                self.assertEqual(1813 in strings,show)
                self.assertEqual(flag,int(p in (6,7)))
                self.assertEqual(height,196 if show else (116 if flag else 100))
                if p in (2,3,4) and secondary==3:
                    self.assertEqual(strings,[803,749])

    def test_wrong_type_and_visibility(self):
        self.assertEqual(self.data['wrong_type_order'],['begin',43,44,'panel','end'])
        self.assertEqual(self.data['hidden_draws'],[])

    def test_literal_scan(self):
        scan = self.data['literal_scan']
        self.assertEqual(scan['segments'],7)
        self.assertEqual([t['sites'] for t in scan['targets'].values()],[25,2,210,27,106])
        self.assertFalse(any(t['candidates'] for t in scan['targets'].values()))


if __name__=='__main__':
    unittest.main()
