"""C11 contact step replay and service failure semantics."""
import ctypes as c
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import walk_native as native
from tools.contact import library, Vec
from tools.map_systems import OUT


class NativeWalk(unittest.TestCase):
    def test_recorded_queries(self):
        report = native.audit()
        self.assertEqual(json.loads((OUT/'walk_native.json').read_bytes()),report)
        self.assertEqual(sum(report['steps'].values()),142)
        self.assertEqual(sum(report['queries'].values()),1033)

    def test_service_failure_keeps_original(self):
        with library(walk=True) as lib:
            native.configure(lib)
            w = native.Walk(position=Vec(1,2,3),flags=0x40,floor=2)
            prior = bytes(w)
            target = native.Point(Vec(2,2,3))
            for stop in range(8):
                calls = []

                @native.Query
                def refuse(_,role,a,b,r,out):
                    calls.append(role)
                    return int(len(calls)<=stop)

                self.assertEqual(lib.eqoa_walk_move(w,target,0,refuse,None),0)
                self.assertEqual(len(calls),stop+1)
                self.assertEqual(bytes(w),prior)
            self.assertEqual(calls,[3,0,1,2,4,4,4,4])

    def test_transition_and_mud_feet_only(self):
        with library(walk=True) as lib:
            native.configure(lib)
            w = native.Walk(position=Vec(2,4,6),velocity=Vec(0,3,0),
                            acceleration=Vec(0,2,0),flags=0x800,floor=4)
            samples = iter([0,0,0,8])

            @native.Query
            def scene(_,role,a,b,r,out):
                if role==3:
                    out.contents.hit = 1
                    out.contents.fraction = .5
                if role==4:
                    out.contents.mask = next(samples)
                return 1

            self.assertEqual(lib.eqoa_walk_move(c.byref(w),native.Point(Vec(2,4,6)),1,scene,None),1)
            self.assertEqual(w.flags,0x2000)
            self.assertEqual((w.velocity[1],w.acceleration[1]),(0,0))


if __name__=='__main__':
    unittest.main()
