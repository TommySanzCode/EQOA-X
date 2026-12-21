"""Disc-backed scene streaming, ticket sharing, readiness and pressure edges."""
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.neighbors import Scheduler
from tools.neighbors_ee import NeighborEE, LOADER, TICKETS, SCENE, TARGETS, WORLD, room
from tools.neighbors_audit import audit, compare, OUT
from tools.pose_oracle import PoseEE


class Neighbors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit()

    def test_checked_route(self):
        self.assertEqual(self.report,json.loads((OUT/'neighbors.json').read_bytes()))
        frames = self.report['frames']
        self.assertEqual([s['resident'] for s in frames[:6]],
                         [[],[],[],[491],[491,496],[491,496,492]])
        self.assertEqual([s['palette_refs'] for s in frames[:6]],[0,1,5,5,5,3])
        self.assertEqual(frames[0]['tickets'][0],[0,0xab25ba4,1,3])
        self.assertEqual(frames[0]['commands'][-1],['read',0,321536,419840])
        self.assertEqual((frames[0]['leaves'],frames[0]['unique_rooms']),(61,13))
        self.assertEqual([g['triangles'] for g in self.report['geometry']],[4652,222,144])

    def test_hysteresis_cancel_and_reload(self):
        frames = self.report['frames']
        self.assertEqual(frames[6]['handles'],[0,1,2])     # 30 from room 496
        self.assertEqual(frames[7]['handles'],[0,-1,2])    # 30.5
        self.assertEqual(frames[9]['handles'],[-1,-1,2])
        self.assertEqual(frames[11]['palette_refs'],2)
        self.assertEqual(frames[12]['commands'],[['release',3]])
        self.assertEqual(frames[12]['palette_refs'],1)
        self.assertEqual(frames[13]['decisions'][1],'halt')  # 15
        self.assertEqual(frames[14]['decisions'][1],'in')    # 14.5
        self.assertEqual(frames[-1]['handles'],[0,1,2])
        self.assertEqual(frames[-1]['tickets'],[])

    def test_room206_to_204(self):
        east = audit(east=True)
        self.assertEqual(east,json.loads((OUT/'neighbors206.json').read_bytes()))
        frames = east['frames']
        self.assertEqual(frames[4]['commands'],[])
        self.assertEqual(frames[5]['commands'][0],['load',0x1d958677,1935194,102819])
        self.assertEqual(frames[-2]['handles'],[0,1])
        self.assertEqual(frames[-1]['resident'],[204])

    def test_pending_read_and_halt(self):
        m = NeighborEE()
        m.seed(m.rooms)
        model = Scheduler(m.rooms,m.keys,TARGETS)
        p = (4600.,-60.,5125.)
        queued = compare(m,model,{},p,False)
        self.assertEqual([r[2] for r in queued['tickets']],[0,0,0,0])
        started = compare(m,model,{},p,True)
        self.assertEqual(started['commands'],[['read',0,321536,419840]])
        blocked = compare(m,model,{},p,False)
        self.assertEqual(blocked['commands'],[])
        self.assertEqual(blocked['tickets'],started['tickets'])
        moved = compare(m,model,{},(4600.,-60.,5180.),False)
        self.assertEqual(moved['tickets'],[[0,0xab25ba4,1,1],[3,0x1d961122,0,1]])
        self.assertEqual(m.read(LOADER+0x680),0)

    def test_pressure_thresholds(self):
        m = NeighborEE()
        m.seed(m.rooms)
        full = (55.,40.,35.,25.)
        small = (30.,15.,22.5,12.5)
        struct.pack_into('<9f',m.mem,SCENE+0x2a48,*full,100.,*full)
        for kb,clock,expected,last in ((2560,0,full,0),(2559,0,small,0),
                                      (4096,2001,small,0),(4097,2001,full,2001),
                                      (4097,4001,full,2001),(4097,4002,full,4002)):
            m.kb = kb
            m.store(SCENE+0x480,clock,8)
            self.assertEqual(m.frame((4600.,-60.,5125.),False),0)
            self.assertEqual(struct.unpack_from('<4f',m.mem,SCENE+0x2a5c),expected)
            self.assertEqual(m.read(SCENE+0x2a70,8),last)
            self.assertEqual(any(e[0]=='diagnostic' for e in m.events),kb<2560)

    def test_loader_size_failure(self):
        m = NeighborEE()
        m.seed(m.rooms)
        m.store(LOADER+0x6b8,0x1000)
        stamp = m.read(WORLD+0x44)
        self.assertEqual(m.frame((4600.,-60.,5125.)),-1)
        self.assertEqual(m.read(WORLD+0x44),stamp)
        self.assertEqual(m.read(LOADER+0x684),0)
        self.assertFalse(any(e[0] in ('read','update') for e in m.events))
        self.assertEqual(m.read(room(491)+0x20),stamp)
        m.store(LOADER+0x6b8,0x100000)
        for wanted, tickets in (([496,492],3),([491,496,492],4)):
            self.assertEqual(m.frame((4600.,-60.,5125.),False),0)
            self.assertEqual([e[1] for e in m.events if e[0]=='in'],wanted)
            self.assertEqual(m.read(LOADER+0x684),tickets)
        self.assertEqual(m.read(TICKETS+4),3)
        self.assertEqual(m.read(room(491)+0x2c),3)

    def test_word_division_and_offset_mask(self):
        cpu = PoseEE()
        # Unsigned DIVU a0,a1 and a read of each signed result word.
        cpu.words = {4:0x0085001b,8:0x00001012,12:0x03e00008,16:0}
        self.assertEqual(cpu.run(4,0xffffffff,1),-1)
        cpu.words[8] = 0x00001010
        self.assertEqual(cpu.run(4,0x80000001,0xffffffff),-2147483647)
        self.assertEqual(cpu.run(4,322129,2048),593)
        cpu.words[4] = 0x0004103e  # DSRL32 v0,a0,0
        cpu.words[8] = 0
        self.assertEqual(cpu.run(4,-1),0xffffffff)


if __name__=='__main__':
    unittest.main()
