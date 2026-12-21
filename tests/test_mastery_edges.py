"""Linked initialization jump, high-word extraction and registered failure boundary."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.frame_ee import FrameEE
from tools.mastery_edges import Evidence, callback_references, frame_index, verify


class Registration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e=Evidence()
        cls.report=verify()

    def test_jump_delay_and_link_preservation(self):
        m=FrameEE(self.e)
        m.words={p:self.e.read(p) for p in (*range(0x519b74,0x519b88,4),0x518908)}
        seen=[]
        m.watch[0x518908]=lambda r:seen.append((r[4],r[5],r[31]))
        m.run(0x519b74,registers={31:0x513514},stop=0x51890c)
        self.assertEqual(seen,[(0x524590,0x541398,0x513514)])

    def test_dsrl32(self):
        m=FrameEE(self.e)
        pc=0x51884c
        m.words={pc:self.e.read(pc)}
        seen=[]
        m.words[pc+4]=self.e.read(pc+4)
        m.watch[pc+4]=lambda r:seen.append(r[2])
        for value in (-1,0,0x1234567800000000,-0x100000001):
            m.run(pc,registers={2:value},stop=pc+8)
        self.assertEqual(seen,[0xffffffff,0,0x12345678,0xfffffffe])

    def test_registered_path(self):
        normal,*failed=self.report['trials']
        self.assertEqual(normal['rows'],list(range(9)))
        self.assertFalse(normal['abort_boundary'])
        self.assertEqual(self.report['frames'],127)
        for ordinal,t in enumerate(failed,1):
            self.assertTrue(t['abort_boundary'])
            self.assertEqual(len(t['lookup']),21)
            self.assertEqual(t['lookup'][-1],'0x00444c43' if ordinal==1 else '0x00444c5b')
            self.assertEqual([pc for pc,site in t['events']],
                             ['0x00517668','0x005178b0','0x005177e8']*2+['0x00516660','0x00516650'])
            self.assertEqual(t['allocations'][-4:],[4,48,508,508])
            self.assertEqual(t['frees'][-1],508)
            self.assertEqual(t['pending'],37)

    def test_relative_targets(self):
        self.assertEqual(self.report['segments'],7)
        self.assertEqual(self.report['offset_candidates'],[])

    def test_callback_relocations(self):
        refs=callback_references(self.e,frame_index(self.e))
        self.assertEqual(refs,{0x518d48:[],0x5175e8:[],0x5188b0:[0x518900],0x5188d8:[],
                               0x518908:[0x518958,0x519b80],0x518930:[]})


if __name__=='__main__':
    unittest.main()
