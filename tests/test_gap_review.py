"""Pin the supplemental findings to this disc and the independent primary audit."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import gap_review as gaps


class GapReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.images = {t:gaps.read_image(t) for t in gaps.SHA}
        cls.util = cls.images['Frontiers'][0x200000]
        cls.data = gaps.review_util(cls.util)
        cls.leaves = {t:gaps.leaves(t,image) for t,image in cls.images.items()}

    def test_metadata_coverage(self):
        d = self.data
        self.assertEqual(len(d['halts'].keys() & d['callers'].keys()),38)
        self.assertEqual(sum(len(tags) for tags,end in d['records'].values()),116)
        self.assertEqual(sum(not s['tag'] for s in d['spans']),14)
        self.assertEqual(sum(len(s['skipped']) for s in d['spans']),203)
        self.assertEqual(len(d['overlay']),1243)
        self.assertEqual(sum(x!=y for x,y in d['overlay'].values()),1240)

    def test_word_coverage_and_summaries(self):
        for t,count in [('Frontiers',(50,3891)),('NTGUI2',(2,28))]:
            observed = gaps.verify_reports(t,self.images[t],self.data,self.leaves[t])
            self.assertEqual(observed,count)
        self.assertEqual(sum(s['listed'] for s in self.data['spans']),1117)
        self.assertEqual(sum(s['zeros'] for s in self.data['spans']),37)
        for name,body in gaps.report_tables(self.data,self.leaves).items():
            self.assertEqual((gaps.REPORTS/name).read_text(encoding='utf8'),body)

    def test_noncontiguous_leaves(self):
        items = [r for leaves in self.leaves.values() for r in leaves.values()]
        self.assertEqual(list(items[0]['words'].values()),list(items[1]['words'].values()))
        self.assertEqual([r['hole'] for r in items],[0xb69504,0xc844f4,0x104ebc,0x171cf4])
        self.assertEqual(sum(len(r['covered']) for r in items),88)
        for r in items:
            bad = dict(r['words'])
            bad[r['hole']] = 0x24020001
            with self.assertRaisesRegex(ValueError,'unreachable'):
                gaps.reachable(bad,min(bad))

    def test_reject_changed_evidence(self):
        def changed(address):
            return lambda pc:gaps.get_word(self.util,0x200000,pc) ^ int(pc==address)
        for addr in (0x2aeaf0,0x218978,0x242b30):
            with self.assertRaises(ValueError):
                gaps.validate_helpers(changed(addr))
        first = self.data['spans'][0]
        for addr in (first['start']-4, first['forward']+4, first['end']+36):
            with self.assertRaises(ValueError):
                gaps.pair_bounds(changed(addr),first['forward'],first['reverse'])
        with self.assertRaises(ValueError):
            gaps.table_index(changed(0x219028),0x219020)


if __name__=='__main__':
    unittest.main()
