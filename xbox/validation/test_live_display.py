"""Synthetic boundary tests for the independent live-display report."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
import json

from live_display import collect,add,DISPLAY


def row(n,blanks,changes,third=0,fourth=0,**other):
    f=dict.fromkeys(DISPLAY,0)
    f.update(frame=n,vblanks=blanks,shows=changes,held3=third,held4=fourth,
             ready=changes,reads=0,bytes=0,read_ms=0,anim_reuses=0,anim_bytes=0,errors=0)
    f.update(other)
    return f


class SampleTrace(TestCase):
    def parse(self,frames,**record):
        with TemporaryDirectory() as d:
            p=Path(d)
            (p/'startup.jsonl').write_text(json.dumps(dict(intervals=frames,**record))+'\n')
            return collect(p,{(100,24),(400,56)})

    def test_window_edges_and_idle(self):
        # Only the third and fourth refreshes fall inside the test window.
        _,d=self.parse([row(1,2,1),row(2,3,1,1),row(3,3,1,1),row(4,4,1,2,1),row(5,5,2,2,1)])
        result=add(d,range(2,5))
        self.assertEqual([result[k] for k in ('frames','vblanks','shows','held3','held4')],[3,2,0,2,1])
        self.assertEqual(add(d,[2,4,5])['changes_per_60'],20)

    def test_retry_straddles_frames(self):
        _,d=self.parse([row(1,1,0,ready=1,deferred=1),row(2,2,1,ready=2,deferred=1)])
        self.assertEqual(add(d,[1,2])['deferred'],1)
        self.assertEqual(add(d,[2])['missed'],0)

    def test_actual_and_reused_reads(self):
        _,d=self.parse([row(1,2,1,reads=1,bytes=56,read_ms=2),
                        row(2,3,2,anim_reuses=2,anim_bytes=80)],media=[[1,1,8,0,400,56,2]])
        r=add(d,[1,2])
        self.assertEqual([r[k] for k in ('anim_reads','anim_read_bytes','anim_ms','anim_reuses','anim_bytes')],
                         [1,56,2,2,80])

    def test_wrong_offset_or_cost(self):
        for offset,size,ms in [(101,24,0),(100,23,0),(100,24,3)]:
            with self.assertRaises(ValueError):
                self.parse([row(1,1,1,reads=1,bytes=24,read_ms=2)],media=[[1,1,8,0,offset,size,ms]])

    def test_missed_or_duplicated_frame(self):
        for second in (1,3):
            with self.assertRaises(ValueError):self.parse([row(1,1,1),row(second,2,2)])

    def test_capture_gaps(self):
        for key in ('interval_loss','media_loss'):
            with self.assertRaises(ValueError):self.parse([row(1,2,1)],**{key:1})
        with self.assertRaises(ValueError):self.parse([row(1,1,1)],media=[[2,1,3,0,0,20,0]])

    def test_invalid_delta(self):
        for bad in (row(2,1,1),row(2,3,3),row(2,3,2,1),
                    row(2,3,1,0,1),row(2,3,1,ready=1,deferred=1),
                    row(2,3,2,anim_reuses=1,anim_bytes=25)):
            with self.assertRaises(ValueError):self.parse([row(1,2,1),bad])


if __name__=='__main__':main()
