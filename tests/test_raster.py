"""Trace two nested virtual calls through animation, matrix upload and drawing."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.character_playback import Playback, build, fixtures
from tools.raster_oracle import RasterEE, RASTER, BUFFER, BLENDS, SKIN, LINK, MAT
from test_playback import S, SCENE, TABLE, BONES, DRIVER, EVENT, project


class RasterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.lib=build(cls.temp.name)
        cls.fixture=next(fixtures(cls.lib,{437945}))

    @classmethod
    def tearDownClass(cls):
        if sys.platform=='win32':
            import _ctypes
            _ctypes.FreeLibrary(cls.lib._handle)
        cls.temp.cleanup()

    def setUp(self):
        self.b=Playback(self.lib,self.fixture)
        self.vm=RasterEE()
        project(self.vm,self.b)
        self.vm.attach(self.b,S,SCENE,TABLE,BONES)

    def test_action_to_draw(self):
        vm,b=self.vm,self.b
        vm.visited.clear()
        vm.steps=0
        for now in (0,100,225,475,700,900,1200,1500,1625,1800,2100):
            vm.store(SCENE+0x480,now,8)
            if now in (100,1500):
                vm.store(EVENT+4,int(now==1500))
                self.assertEqual(vm.run(0x892670,DRIVER,EVENT),0)
                b.attack(int(now==1500),now)
            b.tick(now,audio=False)
            self.assertEqual(vm.draw(S,SCENE,now),0)
            self.assertEqual([c[0] for c in vm.calls],[0x81f698,0x83f8c0,0x83fe28])
            self.assertEqual(vm.calls[0][1:],(RASTER,71,82,0x123))
            self.assertEqual(vm.read(S+0xc8,8),now)
            self.assertEqual(vm.read(RASTER+0x4c24),BUFFER+163*16)
            self.assertEqual(vm.read(BUFFER),0x100000a2)
            for i,n in enumerate(b.nodes):
                addr=BUFFER+32+64*i+(16 if i>=32 else 0)
                self.assertEqual(vm.mem[addr:addr+64],vm.mem[BLENDS+i*64:BLENDS+(i+1)*64])
                self.assertLess(max(abs(x-y) for x,y in zip(MAT.unpack_from(vm.mem,addr),n.blend)),4e-6)
        for entry in (0x8406e0,0x863a38,0x864c90,0x865300,0x866100,0x866478,0x81c8b8,0x88f000):
            self.assertIn(entry,vm.visited)
        print('Raster path:',vm.steps,'steps at',len(vm.visited),'addresses')

    def test_draw_gates(self):
        vm=self.vm
        vm.store(SCENE+0x4ba0,0)
        self.assertEqual(vm.draw(S,SCENE,0),-1)
        self.assertEqual(vm.calls,[])
        vm.store(SCENE+0x4ba0,RASTER)
        vm.draw_result=-1
        self.assertEqual(vm.draw(S,SCENE,0),1)
        vm.store(SKIN+0x40,1)
        self.assertEqual(vm.draw(S,SCENE,0),0)
        self.assertEqual([c[0] for c in vm.calls],[0x83f8c0,0x83fe28])
        vm.store(SKIN+0x40,0)
        vm.store(LINK+4,1)
        self.assertEqual(vm.draw(S,SCENE,125),1)
        self.assertEqual(vm.read(RASTER+0x4c24),BUFFER)
        self.assertEqual(vm.calls[0][0],0x81f698)

    def test_primitive_references(self):
        from tools.raster_oracle import StripEE, MATERIALS, PRIM
        from tools.vu_skin import input_packets, read_packet
        packing,packets = input_packets(raw_packets=True)
        vm=StripEE()
        project(vm,self.b)
        vm.attach(self.b,S,SCENE,TABLE,BONES)
        vm.visited.clear()
        vm.steps=0
        counts=[]
        for depth in ([True]*8,[False]*8,[i%2==0 for i in range(8)]):
            vm.load_mesh(packing,packets,depth)
            for flags in range(4):
                self.assertEqual(vm.draw(S,SCENE,0,flags),int(not all(depth)))
                expected=[(i,blob) for i,blob in packets if flags & (1 if depth[i] else 2)]
                materials=[c[2] for c in vm.calls if c[0]==0x81ffa0]
                self.assertEqual(materials,[MATERIALS+i*64 for i,_ in expected])
                self.assertEqual([c[0] for c in vm.calls[:2]],[0x8240f8,0x824740])
                self.assertEqual(vm.scratch[0x210:0x220],vm.mem[PRIM+0x30:PRIM+0x40])
                cursor=BUFFER+163*16
                for _,blob in expected:
                    tag,addr=struct.unpack_from('<2I',vm.mem,cursor)
                    self.assertEqual(tag,0x30000000|len(blob)//16)
                    data=bytes(vm.mem[addr:addr+len(blob)])
                    self.assertEqual(data,blob)
                    self.assertEqual(read_packet(data),read_packet(blob))
                    cursor+=16
                self.assertEqual(cursor,vm.read(RASTER+0x4c24))
                counts.append(len(expected))
        # Materials 0,2,4,6 have 4+8+4+10 strips. Odd IDs cover the other 34.
        self.assertEqual(counts,[0,60,0,60,0,0,60,60,0,26,34,60])
        self.assertIn(0x823a88,vm.visited)
        print('Strip dispatch:',vm.steps,'steps at',len(vm.visited),'addresses,',sum(counts),'REFs')


if __name__=='__main__':
    unittest.main()
