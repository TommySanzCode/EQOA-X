"""C11 BSP queries and cross-zone comparisons with the linked EE."""
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import scene_disc as disc
from tools import world_query_audit as native, world_query_seam as seam
from tools.map_systems import OUT
from tools.pose_oracle import bits
from tools.walk_native import Reply, Vec
from tools.world_query import Actor, Visit, F, Hit, World, library


def checked(name,report):
    if (json.dumps(report,indent=2)+'\n').encode()!=(OUT/(name+'.json')).read_bytes():
        raise AssertionError(name+' changed')
    return report


class NativeWorld(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = checked('world_query',native.audit())

    def test_residency(self):
        frames = self.cases['stream']
        self.assertEqual(frames[5]['hits'][:2],[[491,77],[492,98]])
        self.assertEqual(frames[9]['hits'][:2],[[492,98],[492,98]])
        self.assertEqual([f['tick'] for f in frames if f['flags']&1],[5,6,7,17])
        self.assertEqual(frames[-1]['flags'],0x403)
        self.assertEqual(self.cases['room_visits'],858)

    def test_controller_coverage(self):
        r = self.cases
        self.assertEqual((r['frames'],r['steps'],r['direct_moves']),(49,121,17))
        self.assertEqual(r['queries'],{'solid':619,'flags':552,'environment':45})
        self.assertEqual(r['dry']['shortened_visits'],42)
        self.assertEqual(r['environment']['columns'],{'miss':474,'4':326})
        self.assertEqual(r['environment']['rays'],64)
        self.assertEqual(r['boundary_final_flags'][-2:],[[975,True,False,16],[975,True,True,32]])


class Seam(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = checked('world_query_seam',seam.audit())

    def test_exact_plane(self):
        empty,left,right,both = [p['casts'] for p in self.cases['probes']]
        self.assertTrue(all(c['hit'] is None for c in empty))
        for i in (2,7):
            self.assertEqual(both[i]['rooms'],[(1,376),(0,140)])
            self.assertEqual(both[i]['triangle'],(0,140,100))
            self.assertEqual(both[i]['hit'],left[i]['hit'])
            self.assertEqual(bits(right[i]['hit'][0])-bits(left[i]['hit'][0]),3)
            self.assertEqual(both[i+1]['rooms'],[(0,140)])
            self.assertEqual(both[i+2]['rooms'],[(1,376)])

    def test_shortening(self):
        both = self.cases['probes'][-1]['casts']
        self.assertEqual(both[0]['rooms'],[(0,140)])
        self.assertEqual(both[1]['rooms'],[(1,376)])
        self.assertEqual(both[5]['rooms'],[(0,140),(1,376)])
        self.assertEqual(both[6]['rooms'],[(1,376),(0,140)])

    def test_crossing_and_floor_loss(self):
        east,west,missing = [self.cases[k]['frames'] for k in ('east','west','missing')]
        self.assertEqual(east[:2],missing[:2])
        for row in east+west:
            self.assertEqual(row['state']['flags'],0x401)
            self.assertEqual((row['steps'],row['queries']),(7,49))
        self.assertEqual([s['hits'][0][0] for s in east],[0,0,1,1])
        self.assertEqual([s['hits'][0][0] for s in west],[1,1,0,0])
        self.assertLess(missing[-1]['state']['position'][1],53)
        self.assertEqual(missing[-1]['state']['flags'],0)


def same_room():
    top = disc.Partition(0,b'',struct.pack('<I',0),4,0)
    split = disc.NODE.pack(1.,0.,0.,0.,disc.LEAF,disc.LEAF+1)
    tree = disc.Partition(0,split,struct.pack('<4I',0,2,0,0),8,1)
    return disc.World(top,(disc.Zone(tree,0,1,(),()),))


class Service(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manager = library()
        cls.lib = cls.manager.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.manager.__exit__(None,None,None)

    def test_duplicate_room_distinct_flags(self):
        w = World(self.lib,same_room())
        route = []
        w.query.visit = Visit(lambda _,z,r:route.append((z,r)))
        a,b = (1,0,0),(-1,0,0)
        self.assertFalse(w.sweep(a,b,0.).reply.hit)
        self.assertEqual(route,[(0,0)])
        self.assertEqual(w.env((0,0,0),(0,0,0)).reply.mask,2)
        h = w.env(a,b).reply
        self.assertEqual((h.hit,h.mask,h.fraction),(1,0,.5))
        self.assertFalse(w.env(a,b,4).reply.hit)
        self.assertEqual(w.env(a,b,2,False).reply.fraction,0.)

    def test_actor_order_after_removal_and_move(self):
        w = World(self.lib,same_room())
        calls = []
        box = (F*6)(-1,-1,-1,1,1,1)
        for i in (1,0):
            w.scene.actors[i].scale = 1.
            self.assertEqual(self.lib.eqoa_scene_update(w.scene,i,box),0)

        @Actor
        def actor(_,probe,i,placement,serial,floor,slot):
            calls.append((i,serial,floor))
            if floor or probe.contents.fraction<=.5:
                return 0
            probe.contents.fraction = .5
            probe.contents.normal[:] = [0,1,0]
            slot[0] = 5
            return 1
        w.query.actor = actor
        a,b = Vec(1,0,0),Vec(-1,0,0)
        h = w.sweep(a,b,.6)
        self.assertEqual((h.reply.actor,h.slot),(1,5))
        self.assertEqual(calls,[(1,2,0),(0,2,0)])
        self.assertEqual(self.lib.eqoa_scene_remove(w.scene,1),0)
        h = w.sweep(a,b,.6)
        self.assertEqual((h.reply.actor,h.slot),(0,5))
        for op in (1,2):
            reply = Reply()
            self.assertTrue(w.service(w.context,op,a,b,.001,reply))
            self.assertFalse(reply.hit)
        self.assertEqual(calls[-2:],[(0,4,1),(0,5,1)])

    def test_invalid_tree_and_missing_faces(self):
        w = World(self.lib,same_room())
        a = Vec(1,0,0)
        mesh = w.zones[0].rooms[0]
        mesh.slot,mesh.count = 1,1
        self.assertFalse(self.lib.eqoa_world_sweep(w.query,a,a,.5,0,Hit()))
        mesh.slot = -1
        w.scene.world.targets[0] = 1
        self.assertFalse(self.lib.eqoa_world_env(w.query,a,a,15,1,Hit()))
        self.assertFalse(self.lib.eqoa_world_sweep(w.query,a,a,0.,0,Hit()))


if __name__=='__main__':
    unittest.main()
