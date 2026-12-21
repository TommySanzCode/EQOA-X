"""Original-word checks for actor visibility and dispatch. No console session."""
from pathlib import Path
import json
import struct
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.visibility import Actor, query_nearest, box_culled, sphere_culled, room_in_range
from tools.visibility_audit import audit
from tools.visibility_ee import (VisibilityEE, SCENE, CAMERA, FRAME, ORIGIN, CLIP, QUERY, ZONE,
                                 VARS, RASTER, TABLE, IDENTITY, put_floats, bits)
from tools.raster_oracle import LINK, SKIN, BUFFER


def candidate(i, x=2., flags=0):
    return Actor(0x10000+i*256, flags,(x,0.,0.),(x,0.,0.,1.),3,10.,5,i)


class Visibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = VisibilityEE()

    def setUp(self):
        self.m.reset()

    def test_report(self):
        report = audit()
        self.assertEqual(json.loads((ROOT/'analysis/visibility.json').read_bytes()),report)
        self.assertEqual(report['word_coverage']['00886fb0'], [89,89])

    def test_flags(self):
        m = self.m
        a = candidate(1).handle
        for value in (0,1,-1,2):
            for mask in range(64):
                initial=mask|0x80000000
                m.store(a+0x40,initial)
                self.assertEqual(m.run(0x882b20,SCENE,a,value),0)
                self.assertEqual(m.read(a+0x40), (initial&~1)|int(not value))
                self.assertEqual(m.run(0x882b50,SCENE,a), int(bool(value)))
                self.assertEqual(m.run(0x882b60,SCENE,a,-1 if value else 0),0)
                self.assertEqual(m.read(a+0x40), (initial&~3)|(2 if value else 1))
                self.assertEqual(m.run(0x882b90,SCENE,a),int(bool(value)))
                self.assertEqual(m.run(0x882708,SCENE,a),mask>>2&1)
                self.assertEqual(m.run(0x882718,SCENE,a),mask>>3&1)

    def test_cull_and_retry(self):
        m = self.m
        a = candidate(1)
        m.actor(a)
        for x,answer in ((.99,1),(1.,0)):
            planes=[(1.,0.,0.,-x)]
            box=(1.,0.,0.,3.,1.,2.)
            put_floats(m,0x20000,box)
            m.clip(planes)
            self.assertEqual(m.run(0x83c060,CLIP,0x20000),answer)
            self.assertEqual(m.run(0x83c160,CLIP,a.handle+0x88),answer)
            self.assertEqual(box_culled(box,planes),bool(answer))
            self.assertEqual(sphere_culled(a.sphere,planes),bool(answer))
            self.assertEqual(m.run(0x885da0,SCENE,CAMERA,a.handle,CLIP),0)
            self.assertEqual(m.read(a.handle+0x80),3 if answer else FRAME)
        self.assertFalse(room_in_range(box,(0.,0.,0.),1.))
        m.store(a.handle+0x80,3)
        m.init_query(1)
        for x in (.99,1.):
            m.clip([(1.,0.,0.,-x)])
            m.run(0x886fb0,SCENE,a.handle,ORIGIN,QUERY)
        m.run(0x88ccb8,QUERY)
        self.assertEqual(m.handles(),[a.handle])

    def test_shadow_limit_and_color(self):
        m = self.m
        for i in range(129):
            a=candidate(i)
            # Keep all sprite and actor records disjoint in the guest.
            a.handle=0x50000+i*256
            m.actor(a,color=0)
            self.assertEqual(m.run(0x885da0,SCENE,CAMERA,a.handle,CLIP),0)
            self.assertEqual(m.calls[-1],(0x81f880,RASTER,17,531,37+i,1))
        self.assertEqual(m.read(SCENE+0x1a88),128)
        self.assertEqual(m.run(0x87ed90,SCENE),0)
        self.assertEqual(m.shadows,[0x50000+i*256 for i in range(128)])

    def test_deferred_room(self):
        m = self.m
        actors=[candidate(i) for i in range(8)]
        for a in actors:
            m.actor(a)
        m.room(actors+[actors[0]],room_sprite=3)
        m.draw_result=-1
        self.assertEqual(m.run(0x8b10d0,ZONE,0,VARS),0)
        self.assertEqual(m.allocations,[12,24,48,96,192])
        self.assertEqual(m.read(SCENE+0x458),9)
        self.assertEqual([c[3] for c in m.calls],[40]+list(range(37,45)))
        for draw_actors, draw_rooms in ((0,0),(0,1),(1,0),(1,1)):
            m.calls.clear()
            self.assertEqual(m.run(0x8869d0,SCENE,CAMERA,draw_actors,draw_rooms),0)
            self.assertEqual([c[3] for c in m.calls],
                             [40]*draw_rooms+list(range(37,45))*draw_actors)
            self.assertTrue(all(c[-1]==2 for c in m.calls))

    def test_defer_failure(self):
        m = self.m
        a = candidate(1)
        m.actor(a,color=0)
        m.draw_result=1
        m.fail_alloc=True
        self.assertEqual(m.run(0x885da0,SCENE,CAMERA,a.handle,CLIP),-1)
        self.assertEqual(m.read(a.handle+0x80),FRAME)
        self.assertEqual(m.read(SCENE+0x458),0)
        self.assertEqual(m.read(SCENE+0x45c),1)
        self.assertEqual((m.read(SCENE+0x444),m.read(SCENE+0x448)),(0,0))
        self.assertEqual(m.read(SCENE+0x1a88),1)

    def test_query_ties_hidden_and_range(self):
        m = self.m
        actors = [candidate(0,2,1),candidate(1,-2),candidate(2,2),candidate(3,1),
                  candidate(4,2,4),candidate(5,10)]
        m.init_query(3,radius=10.)
        for a in actors:
            m.actor(a)
        m.room(actors)
        self.assertEqual(m.run(0x87f7a8,SCENE,ORIGIN,QUERY),0)
        self.assertEqual(m.handles(),[actors[i].handle for i in (3,0,1)])
        self.assertEqual(m.handles(),query_nearest(actors,FRAME,(0.,0.,0.),[],10.,3)[0])
        self.assertEqual([m.read(a.handle+0x80) for a in actors],[FRAME]*4+[3,FRAME])
        self.assertEqual(m.read(SCENE+0x544),FRAME+1)

    def test_world_failure(self):
        m = self.m
        m.room([])
        m.init_query(2)
        m.portal_result=-1
        self.assertEqual(m.run(0x87f7a8,SCENE,ORIGIN,QUERY),-1)
        self.assertEqual(m.read(SCENE+0x544),FRAME)
        self.assertEqual(m.read(CLIP),1)

    def test_two_attachments(self):
        from test_playback import project, S, ACTOR, BONES
        from tools.character_playback import Playback, build, fixtures
        with tempfile.TemporaryDirectory() as tmp:
            lib=build(tmp)
            try:
                b=Playback(lib,next(fixtures(lib,{437945})))
                m=VisibilityEE()
                project(m,b)
                m.attach(b,S,SCENE,TABLE,BONES)
                second=SKIN+0x200
                m.mem[ACTOR:ACTOR+64]=m.mem[CAMERA+0x30:CAMERA+0x70]=IDENTITY
                for a,v in ((SCENE+0x544,FRAME),(CLIP,1),(CLIP+8,0x8b00),(CLIP+0x20,0x8c00),
                            (S+0x30,bits(30)),(ACTOR+0x6c,-1),(RASTER+0x4c24,BUFFER),
                            (TABLE+24,second),(second+0x3c,0x907b58),(second+0x44,27),
                            (second+0x48,32),(SCENE+0x187c,bits(100.))):
                    m.store(a,v)
                put_floats(m,ACTOR+48,(1.,0.,0.))
                put_floats(m,ACTOR+0x44,(1.,0.,0.))
                put_floats(m,CAMERA+0x60,(-1.,0.,0.))
                put_floats(m,CAMERA+0x1c,(1.,0.,0.))
                struct.pack_into('<8i',m.mem, LINK, 1,-1,1,-1,2,5,-1,0)
                m.store(S+0xc0,0,8)
                self.assertEqual(m.run(0x885da0,SCENE,CAMERA,ACTOR,CLIP),0)
                self.assertEqual(m.calls[:2],[(0x81f698,RASTER,71,82,1),(0x81f698,RASTER,27,32,1)])
                self.assertEqual(m.draw_matrices[0],IDENTITY)
                node=BONES+5*256+0x30
                self.assertEqual(m.draw_matrices[1],m.mem[node:node+64])
                self.assertNotEqual(m.draw_matrices[0],m.draw_matrices[1])
                self.assertEqual(m.read(SCENE+0x1a88),1)
                self.assertEqual(m.read(RASTER+0x4c24),BUFFER+163*16)
            finally:
                if sys.platform=='win32':
                    import _ctypes
                    _ctypes.FreeLibrary(lib._handle)


if __name__=='__main__':
    unittest.main()

