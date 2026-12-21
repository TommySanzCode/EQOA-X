"""Check linked creation, release, reuse, and a failed insertion without rollback."""
from pathlib import Path
import struct
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.scene_disc import load_world
from tools.scene_lifetime import LifetimeEE
from tools.scene_oracle import actor,SCENE,SPRITE
from tools.map_systems import Evidence


class ActorLifetime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e=Evidence()
        cls.world=load_world()

    def test_release_and_reuse(self):
        m=LifetimeEE(self.e,self.world)
        self.assertEqual(m.handles(),[])
        a=m.create((5434,48,5295))
        b=m.create((6000,0,5000),(.25,.5,1.5),1.25)
        c=m.create((5435,48,5295))
        self.assertEqual(m.handles(),[a,b,c])
        self.assertEqual(m.read(SPRITE+4),4)
        self.assertEqual(m.run(0x887d90,SCENE),0)
        self.assertEqual(m.read(SCENE+0x544),6)
        self.assertEqual(m.release(b),c)
        self.assertEqual(m.read(SPRITE+4),3)
        self.assertEqual(m.records(),[(0,206,0),(0,206,2)])
        self.assertEqual(m.handles(),[a,c])
        self.assertEqual(m.create((5434,48,5295)),b)
        self.assertEqual(m.handles(),[a,c,b])
        for ptr,expected in [(a,c),(b,0x7fffffff),(c,0x7fffffff)]:
            self.assertEqual(m.release(ptr),expected)
        self.assertEqual((m.handles(),m.records(),m.read(SPRITE+4)),([],[],1))

    def test_static_proxy(self):
        m=LifetimeEE(self.e,self.world)
        p=m.create((6000,0,5000),proxy_key=0x1d958679)
        self.assertEqual(m.handles(),[p])
        self.assertEqual((m.read(p+0x40),m.read(p+0x60),m.read(p+0x64)),(12,0xffffffff,0x1d958679))
        self.assertEqual([m.run(pc,SCENE,p) for pc in (0x882708,0x882718,0x882b50)],[1,1,1])
        self.assertEqual(m.records(),[(0,173,0)])
        self.assertEqual(m.mem[p:p+64],bytes(64))
        color=struct.unpack_from('<4f',m.mem,p+0x70)
        for actual,channel in zip(color,(42,119,224,255)):
            self.assertAlmostEqual(actual,channel/255,places=6)
        self.assertEqual(m.release(p),0x7fffffff)
        self.assertEqual(m.read(SPRITE+4),1)
        self.assertFalse(m.records())

    def test_failure_preserves_owned_actor(self):
        m=LifetimeEE(self.e,self.world,capacity=1)
        self.assertEqual(m.create((6000,50,5300)),-1)
        self.assertEqual(m.handles(),[actor(0)])
        self.assertEqual(m.read(SPRITE+4),2)
        self.assertEqual(m.records(),[(0,140,0)])
        # Explicit fixture cleanup using the handle seen in the scene list.
        self.assertEqual(m.release(actor(0)),0x7fffffff)
        self.assertEqual((m.handles(),m.records(),m.read(SPRITE+4)),([],[],1))


if __name__=='__main__':
    unittest.main()
