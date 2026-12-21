"""Differential portal parser, clip stack and world traversal tests."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.portal import Room,Portal,clip_polygon,lava_rooms,portal_plane,read_room
from tools.portal_oracle import PortalEE,compare
from tools.portal_audit import run_cases, ROOM_TABLES, OUT
from tools.portal_world import audit,LeafEE,load_world
from tools.room_trace import LAVA


def pair(loop=False):
    # Plane faces -X in this order. The first face lies at x = 0.
    points = ((0.,1.,-1.),(0.,1.,1.),(0.,-1.,1.),(0.,-1.,-1.))
    cut = Portal(1,points,portal_plane(points))
    r = Room(0,0,0,0,(-2.,-2.,-2.,2.,2.,2.),(cut,))
    return {0:r, 1:Room(1,0,0,0,r.bounds,(Portal(0,points,cut.plane),) if loop else ())}


class Portals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rooms = lava_rooms()
        cls.cpu = PortalEE()

    def test_table_and_record(self):
        data = LAVA.read_bytes()
        sources = {i:r for i,r in self.rooms.items() if r.portals}
        self.assertEqual(list(sources),[491,492,496,845,878,879])
        self.assertFalse(any(r.portals for r in lava_rooms(1).values()))
        self.assertEqual([p.target for p in sources[491].portals],[845,496,492,845])
        for r in [self.rooms[206],*sources.values()]:
            self.cpu.verify_record(data,r)
        sample = bytearray(data[sources[491].offset:sources[492].offset])
        for offset in (52,56,60):
            altered = bytearray(sample)
            struct.pack_into('<I',altered,offset,0xffffffff)
            with self.assertRaises(ValueError):
                read_room(altered,0,1026)

    def test_report(self):
        report = json.loads((OUT/'portal_audit.json').read_bytes())
        self.assertEqual(report['totals']['portals'],3856)
        self.assertEqual(report['totals']['reverse_links'],3856)
        self.assertEqual(report['portal_tsv_sha256'],hashlib.sha256((OUT/'portals.tsv').read_bytes()).hexdigest())
        observed = run_cases(PortalEE(),{ROOM_TABLES[0]:self.rooms})
        self.assertEqual(json.loads(json.dumps(observed)),report['traversal'])

    def test_world(self):
        self.assertEqual(json.loads(json.dumps(audit())),json.loads((OUT/'portal_world.json').read_bytes()))

    def test_volume_leaves(self):
        cpu,world = LeafEE(),load_world()
        rows = json.loads((OUT/'portal_world.json').read_bytes())['runs']
        for restrict,total in ((False,1082),(True,1067)):
            n = sum(len(cpu.replay(world,self.rooms,row,restrict)) for row in rows)
            self.assertEqual(n,total)
        self.assertEqual((cpu.steps,len(cpu.visited)),(110045,70))

    def test_multiple_portals(self):
        actors = {491:[9],845:[10,11]}
        result = compare(self.cpu,self.rooms,491,(4600,0,4800),actors=actors)
        self.assertEqual(result.sprites,[845,491])
        self.assertEqual(result.actors,[10,11,10,11,9])
        self.assertNotEqual(result.actor_planes[0],result.actor_planes[2])
        self.assertEqual(result.actor_planes[-1],())
        proxy = compare(self.cpu,self.rooms,491,(4600,0,4800),actors=actors,loaded=set())
        self.assertEqual(proxy.sprites,[])
        self.assertEqual(proxy.actors,result.actors)

    def test_threshold_and_back_face(self):
        rooms = pair()
        actors = {0:[27],1:[28]}
        for x,n in ((-.02,1),(-.019,0),(0.,0),(.1,0)):
            t = compare(self.cpu,rooms,0,(x,0,0),actors=actors)
            self.assertEqual(t.actors,[27] if x>0 else [28,27])
            self.assertEqual(len(t.volumes),n)
        t = compare(self.cpu,rooms,0,(-.019,0,0),actors=actors,query=True)
        self.assertEqual(len(t.volumes),1)

    def test_cycle_and_unwind(self):
        t = compare(self.cpu,pair(True),0,(0.,0.,0.),actors={0:[1],1:[2]})
        self.assertEqual(t.actors,[1,2,1])
        self.assertEqual(t.sprites,[0,1])
        self.assertFalse(t.active)
        for query in (False,True):
            fail = compare(self.cpu,pair(),0,(-1.,0.,0.),actors={1:[2]},actor_failure=2,query=query)
            self.assertEqual((fail.status,fail.depth,fail.active),(-1,2,{(0,0)}))

    def test_clip_and_bounds(self):
        rooms = pair()
        points = rooms[0].portals[0].vertices
        self.assertEqual(clip_polygon(points,[(1.,0.,0.,0.)]),())
        self.assertEqual(len(clip_polygon(points,[(0.,1.,0.,0.)])),4)
        for offset,actors in ((-2.,[3]),(-2.01,[])):
            t = compare(self.cpu,rooms,0,(-1,0,0),actors={0:[3]},planes=((-1.,0.,0.,-offset),))
            self.assertEqual(t.actors,actors)
        t = compare(self.cpu,rooms,0,(-3,0,0),actors={0:[3]},radius=1.)
        self.assertEqual(t.actors,[])
        q = compare(self.cpu,rooms,0,(-3,0,0),actors={0:[3]},radius=1.,query=True)
        self.assertEqual(q.actors,[3])


if __name__=='__main__':
    unittest.main()

