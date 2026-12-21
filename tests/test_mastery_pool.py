"""Linked mastery growth, detail ownership and callback selection."""
from itertools import product
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.map_systems import Evidence
from tools.mastery_pool import (CLIENT, DETAIL, LIST, MASTERY, PRIMARY, SECONDARY, WINDOW,
                                MasteryTrace, ThrowPath, detail_target, growth, signed)


def summary(n):
    return bytes([8])+struct.pack('<ii',7,n)+b''.join(
        bytes((2,0,2,i*2,2,12,2))+struct.pack('<iH',1,65+i) for i in range(n))


def detail():
    text=struct.pack('<iH',1,86)
    return (bytes((9,))+struct.pack('<i',40)+bytes((2,0,2,4,2,12,6))+
            bytes(9)+text+bytes((4,))+text+text+bytes((4,1,6,2,8))+
            bytes((4,))+text+b'k'+text+b'g'+bytes((4,))+text*2)


class Pool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e=Evidence()
        cls.steps=0
        cls.pcs=set()

    @classmethod
    def tearDownClass(cls):
        print('Mastery:',cls.steps,'EE steps,',len(cls.pcs),'addresses')

    def trace(self):
        t=MasteryTrace(self.e)
        def collect():
            Pool.steps+=t.m.steps
            Pool.pcs.update(t.m.visited)
        self.addCleanup(collect)
        return t

    def test_growth(self):
        for shift in (0,4):
            t=self.trace()
            t.misalignment=shift
            for n in (0,1,2,3,8,9,17,33,0):
                t.sizes.clear()
                record=summary(n)
                self.assertEqual(t.apply(record),len(record))
                self.assertEqual((t.sizes,*t.rows()),growth(range(n)))
                ptr=t.m.read(LIST+8)
                for i in range(n):
                    self.assertEqual(t.m.read(ptr+i*160+24),65+i)
                self.assertEqual(list(t.live.values()),[160*t.rows()[0]] if n else [])

    def test_malloc_retry_and_throw(self):
        for ordinal in range(1,6):
            t=self.trace()
            t.inject_retry(ordinal)
            self.assertEqual(t.apply(summary(9)),len(summary(9)))
            self.assertEqual(t.events,[('retry',)])
            sizes,cap,retained=growth(range(9))
            sizes.insert(ordinal,sizes[ordinal-1])
            self.assertEqual((t.sizes,*t.rows()),(sizes,cap,retained))
            t=self.trace()
            t.malloc_null=ordinal
            with self.assertRaises(ThrowPath):
                t.apply(summary(9))
            self.assertEqual(t.rows(),(1<<(ordinal-1),list(range(0 if ordinal==1 else 1<<(ordinal-2)))))
            self.assertEqual(t.m.read(MASTERY+0x418),37)

    def test_conditional_null_append(self):
        for ordinal in range(1,6):
            t=self.trace()
            t.inject_null(ordinal)
            self.assertEqual(t.apply(summary(9)),len(summary(9)))
            self.assertEqual((t.sizes,*t.rows()),growth(range(9),ordinal))

    def test_detail_arrays(self):
        for ordinal in (1,2,3):
            t=self.trace()
            t.inject_null(ordinal)
            t.m.store(WINDOW+0x1c,1)
            self.assertLess(t.apply(detail()),len(detail()))
            self.assertEqual(t.sizes,[16,260,256][:ordinal])
            self.assertEqual(t.events,[])
            self.assertEqual(t.live,{})
            self.assertEqual(t.m.read(DETAIL+0x33c,24),0)
            self.assertEqual(signed(t.m.read(DETAIL)),-1)
        t=self.trace()
        t.m.store(WINDOW+0x1c,1)
        for _ in range(2):
            self.assertEqual(t.apply(detail()),len(detail()))
            self.assertEqual(list(t.live.values()),[16,260,256])
            self.assertEqual(t.events,[('bind',PRIMARY,DETAIL),('focus',CLIENT,PRIMARY)])
            t.events.clear()
        self.assertEqual(t.releases,[16,260,256])
        t.m.store(WINDOW+0x1c,0)
        self.assertEqual(t.apply(detail()),len(detail()))
        self.assertEqual(t.live,{})
        self.assertEqual(t.events,[])

    def test_detail_callback(self):
        t=self.trace()
        m=t.m
        t.apply(summary(3))
        for active,focus,second,index,key in product((0,1),(0,1),(0,1),(-1,0),(2,99)):
            t.events.clear()
            m.store(WINDOW+0x1c,active)
            m.store(CLIENT+0x2bd40,WINDOW if focus else 0)
            m.store(WINDOW+0x22c,second)
            m.store(WINDOW+0x1c0,index)
            m.store(WINDOW+0x1e4,index)
            m.store(DETAIL+8,key)
            for ptr in (PRIMARY,SECONDARY):
                m.store(ptr+0x1c,0)
            result,dest=detail_target(active,focus,second,index,key==2)
            self.assertEqual(signed(m.run(0x4805c8,WINDOW,DETAIL)),result)
            self.assertEqual(t.events,[] if dest is None else [
                ('bind',dest,DETAIL),('focus',CLIENT,dest)])
            for ptr in (PRIMARY,SECONDARY):
                self.assertEqual(m.read(ptr+0x1c),int(dest==ptr))


if __name__=='__main__':
    unittest.main()

