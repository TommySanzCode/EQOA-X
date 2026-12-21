"""Standalone XML and NTGUI2 are independent of the STATION.PAK login page."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.platform_crosscheck import report, OUT


class Crosscheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = report()

    def test_evidence(self):
        self.assertEqual(self.data,json.loads((OUT/'platform_crosscheck.json').read_bytes()))
        page = self.data['page']
        self.assertEqual([page['standalone_size'],page['packed_size']],[5246,4585])
        self.assertEqual([page['title'],page['xy'],page['wh']],['Station Login',[200,28],[240,20]])

    def test_station_image(self):
        draw = self.data['draw']
        self.assertEqual(draw['ids'],[0x94,0xa7])
        self.assertEqual(draw['lookups'],['f8609d05','77a79c3c','f8609d05'])
        self.assertEqual([(d['xy'],d['size'],d['flags']) for d in draw['draws']],
                         [([200,28],[24,26],0),([416,28],[24,26],1)])
        self.assertEqual(draw['label_positions'],[[320,38]])
        self.assertEqual(draw['image_label'],'')
        self.assertEqual(len(draw['setup_sites']),5)

    def test_card_wrapper(self):
        trace = self.data['ntgui2']
        self.assertEqual(trace['references'],[])
        self.assertEqual(trace['rpc'],[0x10e47c0,53,0,0x10e4840,48,0x10e5d80,4,0])
        self.assertEqual([x[2] for x in trace['transport_reply_result']],
                         [0,0x5a123456,0xfffffffc,0xffffffff])


if __name__=='__main__':
    unittest.main()
