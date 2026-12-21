"""Frame-level comparisons, including zero time, direction and failure."""
import ctypes as c
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import process_native as host
from tools.contact import library
from tools.movement_step import State, StepWalk
from tools.movement_report import GROUND, planes
from tools.walk_native import Query


class Process(unittest.TestCase):
    def test_recorded_and_seeded(self):
        report = host.audit()
        host.save('process_native',report)
        self.assertEqual(sum(report['frames'].values()),161)
        self.assertEqual(sum(report['steps'].values()),334)
        self.assertEqual(sum(report['recorded_queries'].values()),897)
        self.assertEqual(report['steps']['remote'],12)

    def test_turn_direction_and_overshoot(self):
        ee = StepWalk()
        sweep = planes(GROUND)

        @Query
        def ground(_,kind,a,b,r,out):
            if kind<3:
                hit = sweep(tuple(a.contents),tuple(b.contents),r)
                if hit:
                    out.contents.hit = 1
                    out.contents.fraction = hit[0]
                    out.contents.normal[:] = hit[1]
            return 1

        with library(walk=True) as lib:
            replay = host.FrameReplay(lib)
            for sign in (-1,1):
                for aim in (0,0x100):
                    state = State(position=(0,.001,0),flags=1|aim,target=.001*sign,
                                  torque=(sign,0.,0.),spin=(2.*sign,0.,0.))
                    result,landing,steps = ee.compare_process(state,32,sweep)
                    replay.advance('yaw',host.Controller.start(state),None,32,False,
                                   ground,result,steps,landing)
                    if aim:
                        self.assertEqual(result.spin[0],0.)
                        self.assertEqual(result.angles[0],state.rounded().target)
                    else:
                        self.assertEqual(result.locomotion,4 if sign>0 else 5)

    def test_late_failure(self):
        calls = []

        @Query
        def fail(_,kind,a,b,r,out):
            calls.append(kind)
            return int(len(calls)<10)

        with library(walk=True) as lib:
            host.FrameReplay(lib)
            s = host.Controller.start(State(position=(1,2,3),flags=1))
            frame = host.Frame(landing=123)
            original = bytes(s),bytes(frame)
            self.assertEqual(lib.eqoa_walk_process(s,None,200,0,fail,None,c.byref(frame)),0)
            self.assertEqual(len(calls),10)
            self.assertEqual((bytes(s),bytes(frame)),original)


if __name__=='__main__':
    unittest.main()
