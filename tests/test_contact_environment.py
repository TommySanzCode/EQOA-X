"""Linked LAVASTM environment sampling and transitions."""
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.contact_environment import OUT, audit


class Environment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit()

    def test_field_and_walk(self):
        expected = json.loads((OUT/'contact_environment.json').read_bytes())
        self.assertEqual(json.loads(json.dumps(self.report)),expected)
        self.assertEqual(self.report['columns'],{'4':326,'miss':474})
        self.assertEqual(self.report['room_walk_samples'],224)

    def test_mask_and_first_contact(self):
        prefix = [r for r in self.report['rays'] if r['start']==(4750,-36,4250)]
        self.assertEqual(len(prefix),8)
        for r in prefix:
            hit,t,flags = r['result']
            self.assertEqual(hit,bool(r['mask'] & 4))
            if hit and r['transition']:
                self.assertTrue(0<t<1)
                self.assertEqual(flags,0)
            elif hit:
                self.assertEqual((t,flags),(0.,4))

    def test_boundary_response(self):
        cases = self.report['boundaries']
        self.assertEqual([e['room'] for e in cases],[975,975,491,491])
        self.assertEqual([e['flags'] for e in cases],[0x30,0x20,0xc0,0x80])
        for event in cases:
            self.assertEqual(event['samples'][1],0)
            self.assertNotEqual(event['samples'][2],0)
            self.assertEqual(event['fraction']>.5,event['offset']>0)


if __name__=='__main__':
    unittest.main()
