"""Placement invariants and bridge tests. No server or display required."""
import csv
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.map_systems import Evidence, OUT
from tools.scene_disc import (LEAF, NODE, Partition, World, Zone, load_world,
                              read_tree, character_box)
from tools.scene_oracle import (SCENE, actor, TRANSFORM, REMOVE, PROXY,
                                UPDATE, ANGLES, SCALE, LOCATION)
from tools.scene_compare import library, Comparison
from tools.scene_view import audit
from tools.scene_inspector import build, PAGE


def split_world(same=False):
    """One world leaf. One zone plane at x=0. Both leaves can share a room."""
    world=Partition(0,b'',struct.pack('<I',0),4,0)
    node=NODE.pack(1,0,0,0,LEAF,LEAF+1)
    zone=Partition(0,node,struct.pack('<4I',0,0,0 if same else 1,0),8,1)
    return World(world,(Zone(zone,0,2,(),()),))


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence=Evidence()
        cls.lava=load_world()
        ctx=library()
        cls.lib=ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__,None,None,None)

    def make(self,world=None,**kwargs):
        return Comparison(self.lib,self.evidence,world or self.lava,**kwargs)

    def test_partition_integrity(self):
        with (OUT/'scene_trees.tsv').open() as f:
            rows=list(csv.DictReader(f,delimiter='\t'))
        self.assertEqual((len(rows),len(set(r['archive'] for r in rows))),(252,7))
        self.assertEqual([sum(int(r[k]) for r in rows) for k in ('nodes','leaves','rooms','referenced_rooms')],
                         [222737,222989,118596,118596])
        self.assertEqual([z.room_count for z in self.lava.zones],[1026,513])
        results=json.loads((OUT/'scene_placement.json').read_bytes())
        self.assertEqual(len(results['zones']),len(rows))
        self.assertEqual(results['counts']['operations'],894)
        self.assertEqual(results['counts']['links_at_centers'],992)
        self.assertEqual(tuple(results['character_bounds']),character_box())
        for row,sample in zip(rows,results['zones']):
            self.assertEqual((row['archive'],int(row['zone'])),(sample['archive'],sample['zone']))
            self.assertIn(sample['proxy'],sample['full'])

    def test_malformed_trees(self):
        for token in (0,3,LEAF+2):
            raw=struct.pack('<HHIIII',0x3220,0,48,0,1,2)
            raw+=NODE.pack(1,0,0,0,LEAF,token)+bytes(16)
            with self.assertRaises(ValueError):
                read_tree(raw,0,0x3220)

    def test_plane_equality(self):
        m=self.make(split_world())
        m.set_box((0.,)*6)
        self.assertEqual(m.move(0), (0,[(0,1,0)]))
        self.assertEqual(m.move(0,op=PROXY),(0,[(0,0,0)]))
        self.assertEqual((m.host.updates,m.host.stamp),(1,2))
        self.assertEqual(m.move(0,(1,0,0)),(0,[(0,0,0)]))
        self.assertEqual(m.move(0,(-1,0,0)),(0,[(0,1,0)]))

    def test_duplicate_leaf_and_wrap(self):
        m=self.make(split_world(True),stamp=0xffffffff)
        for expected in (0,1,2):
            self.assertEqual(m.move(0),(0,[(0,0,0)]))
            self.assertEqual(m.host.stamp,expected)

    def test_transforms(self):
        m=self.make()
        for op in (TRANSFORM,LOCATION,ANGLES,SCALE,UPDATE):
            self.assertEqual(m.move(3,(5434,48,5295),(.8,-.2,.1),1.25,op),(0,[(0,206,3)]))
        self.assertEqual(m.host.updates,5)
        self.assertEqual(m.move(3,(6000,0,5000),(0,0,0)),
                         (0,[(0,173,3),(0,522,3),(1,384,3),(1,471,3)]))
        self.assertEqual(m.move(3,(6000,0,5000),op=PROXY),(0,[(0,173,3)]))

    def test_middle_removal(self):
        m=self.make(split_world())
        for i in (0,1,2): m.move(i)
        _,links=m.move(1,op=REMOVE)
        self.assertEqual(links,[(0,0,0),(0,1,0),(0,0,2),(0,1,2)])
        for i in (0,2,2): self.assertEqual(m.move(i,op=REMOVE)[0],0)
        self.assertEqual(len(m.ee.live),0)
        self.assertEqual(m.host.count,0)

    def test_allocation_failure_then_retry(self):
        m=self.make(split_world(),capacity=1)
        self.assertEqual(m.move(0),(-1,[(0,0,0)]))
        self.assertEqual((m.host.stamp,m.host.updates),(1,0))
        self.assertEqual(m.move(0),(0,[]))
        self.assertEqual((m.host.stamp,m.host.updates),(2,1))
        self.assertEqual(m.move(0),(-1,[(0,0,0)]))
        self.assertEqual(m.move(0,(-2,0,0),op=PROXY),(0,[(0,1,0)]))

    def test_queued_and_proxy_updates(self):
        m=self.make(split_world())
        for i in (0,1):
            m.move(i)
        m.ee.store(actor(1)+0x40,4)
        desc,data=0x2400,0x2500
        struct.pack_into('<2I',m.ee.mem,desc,2,data)
        struct.pack_into('<2I',m.ee.mem,data,actor(0),actor(1))
        self.assertEqual(m.ee.run(0x887fc0,SCENE,desc),0)
        self.assertEqual(self.lib.eqoa_scene_update(m.host,0,m.bounds),0)
        self.assertEqual(self.lib.eqoa_scene_proxy(m.host,1),0)
        self.assertEqual(m.check_links(),[(0,0,0),(0,1,0),(0,0,1)])
        m.ee.store(SCENE+0x44c,2)
        m.ee.store(SCENE+0x454,data)
        self.assertEqual(m.ee.run(0x888060,SCENE),0)
        self.assertEqual(m.ee.read(SCENE+0x44c),0)
        for i in (0,1): self.assertEqual(self.lib.eqoa_scene_update(m.host,i,m.bounds),0)
        self.assertEqual(len(m.check_links()),4)

    def test_queued_failure_preserves_count(self):
        m=self.make(split_world(),capacity=0)
        m.ee.store(SCENE+0x44c,1)
        m.ee.store(SCENE+0x454,0x2500)
        m.ee.store(0x2500,actor(0))
        m.ee.store(actor(0)+0x5c,0x3f800000)
        self.assertEqual(m.ee.run(0x888060,SCENE),-1)
        self.assertEqual(m.ee.read(SCENE+0x44c),1)

    def test_offline_scene_inspector(self):
        page=build()
        self.assertEqual(PAGE.read_bytes(),page)
        self.assertNotIn(b'/*fixture*/null',page)
        self.assertNotIn(b'https://',page)
        self.assertNotIn(b'http://',page)

    def test_motion_and_portal_visits(self):
        r=audit()
        self.assertEqual(json.loads(json.dumps(r)),json.loads((OUT/'scene_views.json').read_bytes()))
        for frame in r['frames'][:10]:
            self.assertEqual(frame['actors'][0]['rooms'],[206])
            self.assertEqual(frame['render']['actor_calls'][0]['decision'],'accepted')
        a,b=r['frames'][10:12]
        decisions=lambda frame,mode:[row['decision'] for row in frame[mode]['actor_calls'] if row['id']==1]
        self.assertEqual(decisions(a,'render'),['accepted','duplicate'])
        self.assertEqual(decisions(b,'render'),['hidden_or_proxy']*2)
        self.assertEqual(decisions(b,'query'),['accepted','duplicate'])


if __name__=='__main__':
    unittest.main()
