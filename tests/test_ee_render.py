"""Compare projected matrix and resident-material outputs to EE words."""
import csv
from dataclasses import replace
from itertools import product
from pathlib import Path
import random
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import ee_render as model, ee_render_oracle as ee


class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.machine = ee.RenderEE()
        cls.uploads = cls.adds = 0

    @classmethod
    def tearDownClass(cls):
        words = cls.machine.visited
        for pc in (ee.CALC,ee.UPLOAD,ee.ADD,ee.PER_COLOR,ee.MATERIAL):
            scope = set(range(pc,pc+ee.SIZES[pc],4))
            print(f'{pc:08x} {len(scope&words)}/{len(scope)} words reached')
        print(cls.uploads,'uploads',cls.adds,'adds',len(words),'unique EE words',cls.machine.steps,'steps')

    def setUp(self):
        self.fresh()

    def fresh(self,scene=None):
        self.m = self.machine
        self.m.reset()
        self.scene = scene or model.Scene()
        self.m.scene(self.scene)
        self.host = model.Raster(ee.REF)
        self.keys = set()

    def upload(self):
        m = self.m
        before = m.read(ee.CURSOR)
        self.assertEqual(m.run(ee.CALC),0)
        clip,screen,inv,light,point = model.calc(self.scene)
        for off,expected in ((0x80,clip),(0x140,screen),(0x100,inv)):
            self.assertEqual(m.scratch[off:off+64],b''.join(model.VEC.pack(*row) for row in expected))
        self.assertEqual(m.scratch[0x180:0x18c],struct.pack('<3f',*light))
        if self.scene.enabled[2]:
            self.assertEqual(m.scratch[0x190:0x19c],struct.pack('<3f',*point))
        self.assertEqual(m.run(ee.UPLOAD,ee.DEVICE,ee.CURSOR),0)
        self.assertEqual(m.mem[before:m.read(ee.CURSOR)],self.host.initialize(self.scene))
        self.assertEqual(m.read(ee.SPAD+0x224),0)
        self.assertEqual(m.read(ee.DEVICE+0x45e0),0)
        type(self).uploads += 1

    def add(self,key,material,**opts):
        m = self.m
        addr = ee.MAT+key*0x400
        if key not in self.keys:
            self.keys.add(key)
            m.material(material.passes,material.flags,tint=material.tint,addr=addr)
        if opts.get('dirty'):
            m.put(addr+0x20,1)
        m.put(ee.DEVICE+0x458c,int(opts.get('disabled',False)))
        m.put(ee.DEVICE+0x4598,int(opts.get('multitexture',True)))
        m.put(ee.DEVICE+0x448c,int(opts.get('fog',False)))
        m.put(ee.DEVICE+0x4c2c,opts.get('stamp',77))
        m.put(0x917a90,opts.get('zbuf',0),8)
        m.fail_cache = not opts.get('cache_ok',True)
        before = m.read(ee.CURSOR)
        expected,packet = self.host.add(addr,material,self.scene,**opts)
        self.assertEqual(m.run(ee.ADD,ee.DEVICE,addr,ee.CURSOR),expected)
        self.assertEqual(m.mem[before:m.read(ee.CURSOR)],packet)
        self.assertEqual(m.read(ee.DEVICE+0x45a0),self.host.current)
        self.assertEqual(m.read(ee.DEVICE+0x459c),self.host.dither)
        self.assertEqual(m.read(ee.DEVICE+0x4c18),self.host.count)
        self.assertEqual(m.scratch[0x224:0x228],bytes(self.host.tint))
        self.assertEqual([m.read(ee.DEVICE+x) for x in (0x4c0c,0x4c10)],self.host.order)
        for slot,buf in enumerate(self.host.refs):
            start = ee.REF+slot*0x350
            self.assertEqual(m.mem[start:start+0x350],buf)
            self.assertEqual(m.read(ee.POOL+24*slot+4),self.host.lengths[slot])
            self.assertEqual(m.read(ee.POOL+24*slot+8),self.host.owners[slot] or 0xffffffff)
            self.assertEqual(m.read(ee.POOL+24*slot+12),self.host.stamps[slot])
        for k in self.keys:
            a = ee.MAT+k*0x400
            idx = self.host.owners.index(a) if a in self.host.owners else 0xffffffff
            self.assertEqual(m.read(a+0x24),idx)
        type(self).adds += 1
        return packet

    def test_constructor_microprogram_and_buffers(self):
        m = self.m
        self.assertEqual([m.read(a) for a in range(0x8fc9d0,0x8fc9e8,4)],
                         [15,0x15,0x13a,0x264,0x3a4,0x3c4])
        self.assertEqual([m.read(a) for a in range(0x8fc9e8,0x8fca2c,8)],
                         [0,0x16,0x13d,0x1ad,0x225,0x29c,0x327,0x39c,0x1a])
        self.assertEqual(m.run(ee.MICRO,ee.DEVICE,ee.CURSOR),0)
        self.assertEqual(m.mem[ee.PACKETS:m.read(ee.CURSOR)],model.raw([
            (0x10000001,0,0,0),(0,0,0,0x13000000),(0x50000000,0x901b80,0,0),
            (0x10000001,0,0,0),(0,0,0x03000015,0x02000125)]))

    def test_viewports_and_default_lights(self):
        m = self.m
        m.run(0x821bc0,ee.DEVICE,ee.SPAD)
        self.assertEqual(m.scratch[0x1a0:0x1ac],struct.pack('<3f',*self.scene.sun))
        for vals in [(0,0,640,448,640,448,0,16777215,0),
                     (5,7,319,119,640,480,1024,65535,0.25)]:
            for off,v in zip((0x4534,0x4538,0x453c,0x4540,0x4554,0x4558),vals[:6]):
                m.put(ee.DEVICE+off,v)
            for off,v in zip((0x456c,0x4570,0x4488),vals[6:]):
                m.put(ee.DEVICE+off,ee.bits(v))
            m.run(ee.VIEWPORT,ee.DEVICE)
            self.scene = replace(self.scene,viewport=model.clip_matrix(*vals))
            self.assertEqual(m.scratch[0xc0:0x100],b''.join(model.VEC.pack(*v) for v in self.scene.viewport))
            self.upload()

    def test_transforms_and_light_masks(self):
        rng = random.Random(0x8240f8)
        for i in range(72):
            def row():
                return tuple(rng.uniform(-0.5,0.5) for _ in range(3))
            affine = tuple(tuple(x+int(j==k)*2 for j,x in enumerate(row()))+(0,) for k in range(3))
            affine += ((*row(),1),)
            projection = ( (1.5,0,0,0),(0,2.25,0,0),(0,0,-0.5,-1),(0,0,2,0) )
            scene = model.Scene(model=affine,projection=projection,
                    viewport=model.clip_matrix(0,0,640,448,640,448,0,65535,2),
                    ambient=(*row(),1),sun=row() if i else (0,0,0),sun_color=(*row(),0),
                    point=(*row(),8),point_color=row(),enabled=tuple(bool(i&bit) for bit in (1,2,4)),
                    packing=(*row(),1/127),fog=(*row(),255),static=(*row(),1),clip_light=i&1)
            self.fresh(scene)
            self.upload()

    def test_material_modes_and_blends(self):
        for i,(kind,blend,fog,bits) in enumerate(product(
                ('solid','textured','wire'),(0,1,2,3,4,5),(False,True),range(4))):
            p = model.Pass(kind,blend,(i,127,253,129),i%16,scroll=(-0.25,0.5))
            material = model.Material((p,),bits|(16 if i%2 else 0),(11,127,231,255))
            self.fresh()
            self.add(0,material,fog=fog,zbuf=0xdeadbeef12345678)

    def test_disabled_point_retains_old_coordinates(self):
        self.fresh(model.Scene(enabled=(True,True,True),point=(3,5,7,10),point_color=(1,1,1)))
        self.upload()
        self.scene = replace(self.scene,enabled=(False,False,False),point=(1,2,3,0))
        self.m.scene(self.scene)
        self.upload()
        self.assertEqual(self.host.point,(3,5,7))
        self.add(0,model.Material(tint=(8,26,111,2)))

    def test_cache_reuse_refresh_eviction_and_dither(self):
        solid = model.Material((model.Pass('solid'),),16,(100,0,0,0))
        tex = model.Material((model.Pass(),),0,(100,0,0,0))
        wire = model.Material((model.Pass('wire'),))
        self.upload()
        self.assertEqual(len(self.add(0,solid)),144)
        self.assertEqual(len(self.add(0,solid)),16)
        self.assertEqual(len(self.add(1,tex)),80)
        self.add(1,tex,stamp=78)
        self.add(0,solid,stamp=78)
        self.add(2,wire,stamp=78)
        self.add(0,solid,stamp=78,dirty=True)
        self.add(1,tex,stamp=78)
        self.upload()
        self.assertEqual(len(self.add(1,tex,stamp=78)),80)

    def test_multipass_shortcuts_and_failure(self):
        passes = (model.Pass('wire'),model.Pass('textured'),model.Pass('solid'))
        mat = model.Material(passes,4)
        self.assertEqual(self.add(0,mat,disabled=True),b'')
        self.assertEqual(self.add(0,mat,cache_ok=False),b'')
        self.add(0,mat)
        self.assertEqual(self.host.lengths[0],53)
        self.add(0,mat,multitexture=False)
        self.assertEqual(self.host.lengths[1],19)

    def test_reusable_qword_fixtures(self):
        with (ee.ROOT/'analysis/ee_render_fixture.tsv').open(encoding='utf8') as f:
            data = list(csv.DictReader(f,delimiter='\t'))
        self.assertEqual(len(data),117)
        for mode in ('solid','wire','textured'):
            self.fresh()
            self.upload()
            self.add(0,model.Material((model.Pass(mode),)))
            fixture = model.fixture(mode)
            rows = {int(r['qword_hex'],16):tuple(int(r[c],16) for c in 'xyzw')
                    for r in data if r['kind']==mode}
            self.assertEqual(rows,fixture)
            for i,q in fixture.items():
                addr = ee.PACKETS+32+i*16 if i<21 else ee.REF+16+(i-0x1b3)*16
                self.assertEqual(model.QW.unpack_from(self.m.mem,addr),q)
        values = list(range(16))
        overrides = model.fixture(screen=values,clip=values[::-1],clip_to_screen=model.IDENTITY)
        self.assertEqual(overrides[0],model.vec(0,1,2,3))
        self.assertEqual(overrides[7],model.vec(3,2,1,0))


if __name__=='__main__':
    unittest.main()
