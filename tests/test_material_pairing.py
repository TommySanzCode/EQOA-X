"""Offline format-0 name, table and dispatch evidence."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.material_pairing import BlitTrace, DICT, OUT, UI, report


class MaterialPairing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trace = BlitTrace()

    def setUp(self):
        t = self.trace
        t.draws.clear()
        t.names.clear()
        t.dictionary()

    def test_report(self):
        data = report()
        self.assertEqual((json.dumps(data,indent=2)+'\n').encode(),
                         (OUT/'material_pairing.json').read_bytes())
        self.assertEqual(data['scan']['archives'],30)
        self.assertEqual(data['scan']['matches'], [
            ['DATA2/ADDART.CSF',3452,'0xa431efee'],
            ['DATA2/UI.CSF',380044,'0xb516cf30']])
        setup,*ui = data['draws']
        self.assertEqual(setup['vectors'],[(130,163)])
        self.assertEqual((setup['blend'],setup['opacity']),(3,.75))
        self.assertEqual([x['vectors'][1:] for x in ui],
                         [[(0,0),(256,17)],[(0,0),(256,17)],
                          [(0,17),(256,17)],[(0,34),(256,14)]])
        self.assertTrue(all(x['handle']==42 and x['blend']==0 for x in ui))

    def test_addart(self):
        result = self.trace.addart()
        self.assertEqual([(i,k) for i,_,k in result],
                         [(32,0x145f60e1),(1352,0x9f8efc1b),(3440,0xa431efee)])
        self.assertEqual(result[-1][1],'dnas_64')

    def test_gates(self):
        t = self.trace
        self.assertEqual(t.setup(visible=False),41)
        self.assertEqual(t.draws,[])
        self.assertEqual(t.setup(prior=7),7)
        self.assertEqual(t.names,['dnas_64'])
        self.assertEqual(t.draws[0]['handle'],7)

    def test_dictionary_type_and_absence(self):
        t = self.trace
        t.dictionary(kind=2)
        self.assertEqual(t.setup(),0xffffffff)
        self.assertEqual(t.draws,[])
        self.assertEqual(t.ui(247),0)
        self.assertEqual(t.draws[0]['handle'],42)
        t.m.store(DICT+12,0)
        self.assertEqual(t.ui(248),0xffffffff)
        self.assertEqual(len(t.draws),1)

    def test_table(self):
        t = self.trace
        self.assertEqual((t.m.read(UI+16),t.m.read(UI+20)),(39,4))
        self.assertEqual(t.ui(250),0)
        self.assertEqual(t.names,['loading_please_wait'])
        self.assertTrue({0x8c0660,0x8c0408,0x8c4b48,0x8bf038,0x808538,0x8011b0} <= t.m.visited)

    def test_raster_material(self):
        t = self.trace
        t.setup()
        t.ui(247)
        t.ui(248)
        self.assertEqual([t.material(s) for s in t.draws],
                         [(41,3,1),(42,0,1),(42,0,0)])


if __name__ == '__main__':
    unittest.main()
