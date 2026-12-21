"""Check time-only updates and strict retries under the linked Stream loader."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.combined_inspector import build, PAGE
from tools.map_systems import OUT
from tools.retry_audit import audit


class RetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit()

    def test_repeated_file_wait(self):
        polls = self.report['polls']
        self.assertEqual([p['events'] for p in polls[1:3]],[['flush'],['flush']])
        self.assertEqual([p['terrain'] for p in polls],[None,None,None,None,1])
        self.assertEqual(polls[-1]['proxies'],14)
        self.assertEqual((OUT/'retry_audit.json').read_bytes(),
                         (json.dumps(self.report,indent=2)+'\n').encode())

    def test_walls_reject_equal_fraction(self):
        rows = self.report['moves']
        for i,fraction in ((1,.37177222967147827),(4,.09789884090423584)):
            probes = rows[i]['probes']
            self.assertEqual(probes[1]['fraction'],fraction)
            self.assertEqual(probes[2]['limit'],fraction)
            self.assertEqual(probes[2]['pc'],'008a2df0')
            self.assertIsNone(probes[2]['fraction'])

    def test_time_only_update(self):
        frames = self.report['frames']
        self.assertEqual([f['steps'] for f in frames],[7]*8)
        self.assertEqual(sum(f['elapsed'] for f in frames),1800)
        self.assertEqual([f['skipped'] for f in frames if f['skipped']],[[200]])
        self.assertEqual(self.report['counts']['substeps'],56)
        self.assertEqual(self.report['counts']['solid'],187)

    def test_offline_projection(self):
        page = build()
        self.assertEqual(page,PAGE.read_bytes())
        self.assertNotIn(b'/*data*/null',page)
        self.assertNotIn(b'<script src=',page)


if __name__=='__main__':
    unittest.main()
