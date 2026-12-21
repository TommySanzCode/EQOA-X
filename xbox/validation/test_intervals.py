"""Check current and earlier private frame records, including interrupted writes."""
import struct
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'reverse_engineering/native_prototype/xemu_test'))
from startup_trace import StartupTrace

def capture(width,end,count=0):
    s=StartupTrace.__new__(StartupTrace)
    s.last_media=s.last_complete=0
    s.trace_size=None
    s.intervals=1
    block=16+128*width*4
    data=bytearray(block+(4+28*1024 if width in (29,42,48) else 0))
    struct.pack_into('<4I',data,0,0x31544658,128,width,end)
    for n in range(1,end+1):
        struct.pack_into('<%dI'%width,data,16+width*4*((n-1)%128),n,*range(1,width))
    if width in (29,42,48):
        struct.pack_into('<I',data,block,count)
        for n in range(1,count+1):
            struct.pack_into('<7I',data,block+4+28*((n-1)%1024),n,1+(n-1)//8,4,6,45,123,2)
    s.read=lambda at,size:bytes(data[:size])
    return s,data

def observe(s,frame):
    row={'presented':frame}
    s.read_intervals(row)
    return row

class CheckIntervals(unittest.TestCase):
    def test_legacy(self):
        s,_=capture(27,2)
        r=observe(s,20)
        self.assertEqual(len(r['intervals']),2)
        self.assertNotIn('vblank_ms',r['intervals'][1])
        self.assertNotIn('media',r)
    def test_pending(self):
        s,_=capture(29,4,29)
        r=observe(s,2)
        self.assertEqual(len(r['media']),16)
        self.assertEqual(r['intervals'][1]['vblank_ms'],27)
        self.assertEqual(r['intervals'][1]['command_ms'],28)
        r=observe(s,10)
        self.assertEqual(r['media'][0],(17,3,4,6,45,123,2))
        self.assertEqual(len(r['media']),13)
        self.assertNotIn('media',observe(s,10))
    def test_page_traffic(self):
        s,_=capture(48,4,31)
        a=observe(s,4)
        self.assertEqual(len(a['media']),31)
        self.assertEqual(len(a['intervals']),4)
        names='page_eligible page_reused gap_vertices queue_drains vertex_banks scenery_kib'.split()
        for f in a['intervals']:
            self.assertEqual([f[k] for k in names],list(range(42,48)))
    def test_display(self):
        s,b=capture(42,3,20)
        a=observe(s,2)
        self.assertEqual(len(a['media']),16)
        for f in a['intervals']:
            self.assertEqual([f[k] for k in 'vblanks shows held3 held4 ready deferred missed guards retries slot_conflict scan_conflict anim_reuses anim_bytes'.split()],list(range(29,42)))
        self.assertEqual(len(observe(s,3)['media']),4)
        struct.pack_into('<I',b,8,29)
        self.assertEqual(observe(s,4),{'presented':4})
    def test_wrap(self):
        s,_=capture(29,140,1100)
        r=observe(s,140)
        self.assertEqual((r['interval_loss'],r['media_loss']),(12,76))
        self.assertEqual([f['frame'] for f in r['intervals']],list(range(13,141)))
        self.assertEqual([f[0] for f in r['media']],list(range(77,1101)))
    def test_uncommitted(self):
        s,b=capture(29,2,9)
        struct.pack_into('<I',b,16+29*4,130)
        r=observe(s,2)
        self.assertEqual(len(r['intervals']),1)
        self.assertEqual(len(r['media']),8)
    def test_invalid(self):
        s,_=capture(28,2)
        self.assertEqual(observe(s,9),{'presented':9})

if __name__=='__main__':unittest.main()
