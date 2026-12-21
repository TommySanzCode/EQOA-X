"""Replay the local PATH1 streams and test the supplied-state draw model."""
import csv
import ctypes as ct
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.draw_audit import audit, VIEW
from tools.ee_render import fixture
from tools.gif_path import (build, Display, GSVertex, GS, decode, assemble, B, U)
from tools.render_trace import OUT, ROOT, ORIGIN, SIZE, sha, resources
from tools.vu_draw import DrawVU, QW, gif_extent, floats
from tools import zone_render as zone


def replay(path,display):
    data=path.read_bytes()
    cursor=0
    count=0
    while cursor<len(data):
        n=gif_extent(QW.unpack_from(data,cursor))*16
        display.consume(data[cursor:cursor+n])
        cursor+=n
        count+=1
    return count


class Rendering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.lib=build(cls.temp.name)

    @classmethod
    def tearDownClass(cls):
        if sys.platform=='win32':
            import _ctypes
            _ctypes.FreeLibrary(cls.lib._handle)
        cls.temp.cleanup()

    def test_differential_clipping(self):
        r=audit(self.lib)
        self.assertEqual(r,json.loads((ROOT/'analysis/draw_audit.json').read_bytes()))
        self.assertEqual(r['trials'],384)
        self.assertEqual(r['counts']['clipped_vertices'],1153)
        for k in range(6): self.assertGreater(r['counts'][f'plane_{k}'],100)
        for edge in ('6df->6e1','6df->6f8','6df->70f'):
            self.assertGreater(r['indirect'][edge],0)

    def test_draw_entry_shapes(self):
        m=DrawVU()
        for pc in (0x1a,0x13d,0x1ad,0x225,0x327,0x39c,0x547):
            for h in (0,1):
                m.setup(fixture('textured',screen=VIEW,clip_to_screen=VIEW,
                                packing=(.125,.125,1,1/127),clip_light=h))
                m.load(21,[3,0,0,0])
                index=22
                for point in [(-4,-4,0),(4,-4,0),(0,4,0)]:
                    if pc in (0x1a,0x13d,0x327):
                        vectors=[floats(a) for a in ((*[x/8 for x in point],1),(0,0,1,0),(0,0,1,0),(0,0,0,1))]
                    else:
                        vectors=[[v&0xffffffff for v in a] for a in ((*point,0),(0,0,8,0),(0,0,1,0),(0,0,0,127))]
                    for arr in vectors[:2 if pc==0x39c else 4]:
                        m.load(index,arr)
                        index+=1
                packets=m.execute(pc)
                prim,vertices=decode(packets[-1][2])
                self.assertEqual([v.x for v,_ in vertices],[1536,2560,2048],hex(pc))
                self.assertEqual([v.y for v,_ in vertices],[1536,1536,2560])
                self.assertEqual(prim&7,5 if pc==0x1a else 4)
        self.assertTrue(all(a in m.trace for a in (0x547,0x54a,0x1b3)))

    def test_shader_modes_and_stack(self):
        m=DrawVU()
        rows=[(p,(1.75,0.25,1),(0,0,1),(0,0,0,1))
              for p in ((-.5,-.5,0),(.5,-.5,0),(0,.5,0))]
        for kind,flag,entry in [('solid',0,0x433),('textured',0,0x435),('wire',0,0x437),('textured',6,0x439)]:
            m.setup(fixture(kind,screen=VIEW,clip_to_screen=VIEW,pass_flags=flag))
            self.assertEqual(m.run(0x16),0x1a)
            kicks=m.draw(rows)
            self.assertEqual([a for _,a,_ in kicks],[437,539])
            self.assertIn((0x431,entry),m.calls)
            p,v=decode(kicks[-1][2])
            self.assertEqual(len(list(assemble(p,v))),4 if kind=='wire' else 1)
            if kind=='textured':
                self.assertAlmostEqual(v[0][0].s,1.75 if flag else .75)
            self.assertEqual(m.vi[15],1024)

    def test_wire_clip(self):
        m=DrawVU()
        m.setup(fixture('wire',screen=VIEW,clip_to_screen=VIEW))
        packets=m.draw([(p,(0,0,1),(0,0,1),(0,0,0,1))
                        for p in ((-.5,-.5,0),(.5,-.5,0),(0,1.5,0))])
        self.assertEqual([pc for pc,a,d in packets if a==539],[0x693,0x64f])
        self.assertEqual(len(decode(packets[1][2])[1]),9)
        d=Display(self.lib,256,256)
        d.reg[0x4e]=1<<32
        for _,_,blob in packets: d.consume(blob)
        self.assertEqual(d.triangles,0)
        self.assertGreater(d.segments,3)
        self.assertGreater(d.fragments,100)
        self.assertFalse(any(d.depth))

    def test_destination_and_fixed_alpha(self):
        d=Display(self.lib,1,1,background=(120,100,20,127))
        g=d.gs
        v=(GSVertex*3)(*(GSVertex(x,y,50,0,0,0,1,(U*4)(40,140,80,255))
                          for x,y in [(0,0),(64,0),(0,64)]))
        g.prim,g.alpha,g.alpha_fix=0x4c,0x64,64
        g.test=0x5c000
        self.assertEqual(self.lib.eqoa_triangle(g,v),0)
        self.assertEqual(d.depth[0],0)
        g.test=0x54000
        self.assertEqual(self.lib.eqoa_triangle(g,v),1)
        self.assertEqual(list(d.pixels),[80,120,50,255])
        self.assertEqual(self.lib.eqoa_triangle(g,v),0)
        g.test=0x5c000
        g.alpha_fix=128
        self.assertEqual(self.lib.eqoa_triangle(g,v),1)
        self.assertEqual(list(d.pixels),[40,140,80,255])

    def test_packet_guards(self):
        for data in (b'',bytes(16),QW.pack(0x8001,0x20004000,65,0),
                     QW.pack(0x8000,0x24004000,65,0),QW.pack(0x8000,0x20004000,0x15,0)):
            with self.assertRaises(ValueError): decode(data)
        with self.assertRaises(ValueError): DrawVU().setup(fixture(),0)

    def test_gs_shared_edge_and_depth(self):
        d=Display(self.lib,4,4)
        g=d.gs
        g.test=0x50000
        def pt(x,y,z):
            return GSVertex(x*16,y*16,z,255,0,0,1,(U*4)(200,160,20,128))
        def draw(a,b,c):
            return self.lib.eqoa_triangle(g,(GSVertex*3)(a,b,c))
        a,b,c,e=pt(0,0,8),pt(4,0,8),pt(0,4,8),pt(4,4,8)
        self.assertEqual(draw(a,b,c)+draw(b,c,e),16)
        self.assertEqual(list(d.depth),[8]*16)
        self.assertEqual(draw(pt(0,0,7),pt(4,0,7),pt(0,4,7)),0)
        g.test=0x70000
        self.assertEqual(draw(a,b,c),0)
        g.test=0x50000
        g.zmask=1
        self.assertGreater(draw(pt(0,0,10),pt(4,0,10),pt(0,4,10)),0)
        self.assertEqual(list(d.depth),[8]*16)

    def test_texture_alpha_blend_and_fog(self):
        d=Display(self.lib,1,1,background=(10,10,10,255))
        g=d.gs
        g.tw=g.th=1
        g.texels=(B*4)(96,80,48,128)
        v=(GSVertex*3)(*(GSVertex(x,y,50,0,.5,.5,1,(U*4)(128,128,128,128))
                          for x,y in [(0,0),(64,0),(0,64)]))
        g.prim,g.test=0x1c,0x5080b
        self.assertEqual(self.lib.eqoa_triangle(g,v),1)
        self.assertEqual(list(d.pixels),[96,80,48,128])
        g.texels[3]=127
        self.assertEqual(self.lib.eqoa_triangle(g,v),0)
        g.texels[3]=64
        g.prim,g.test,g.alpha=0x5c,0x53001,0x48
        self.assertEqual(self.lib.eqoa_triangle(g,v),1)
        self.assertEqual(list(d.pixels),[144,120,72,128])
        g.prim,g.test,g.fog_color=0x3c,0x50000,0x123456
        self.assertEqual(self.lib.eqoa_triangle(g,v),1)
        self.assertEqual(list(d.pixels)[:3],[86,52,18])

    def test_sample_stream(self):
        _,textures=resources()
        report=json.loads((OUT/'report.json').read_bytes())
        stream=(OUT/'path1.bin').read_bytes()
        self.assertEqual(sha(stream),report['sha256'])
        self.assertEqual(report['kicks'],1620)
        with (OUT/'packets.tsv').open() as f:
            records=list(csv.DictReader(f,delimiter='\t'))
        self.assertEqual(len(records),1620)
        cursor=0
        for frame in report['frames']:
            display=Display(self.lib,SIZE,SIZE,offset=ORIGIN)
            for tex in textures.values(): display.bind(*tex)
            for record in records:
                if int(record['ms'])!=frame['ms']: continue
                self.assertEqual(cursor,int(record['offset']))
                n=int(record['bytes'])
                display.consume(stream[cursor:cursor+n])
                cursor+=n
            self.assertEqual(display.image(),(OUT/frame['file']).read_bytes())
            self.assertEqual(sha(display.image()),frame['sha256'])
            self.assertEqual(display.triangles,frame['triangles'])
            self.assertGreater(display.fragments,10000)
        self.assertEqual(cursor,len(stream))

    def test_zone_stream(self):
        data=zone.room_trace.LAVA.read_bytes()
        _,textures=zone.palette(data)
        translation=zone.TranslationEE()
        for origin in (zone.ORIGIN,(0.,0.,0.)):
            slots=translation.pretranslate(data,origin)
            self.assertEqual(list(slots[932]),floats([v-o for v,o in zip((5589,131,5499),origin)]+[0]))
        r=json.loads((OUT/'room.json').read_bytes())
        self.assertEqual((r['room'],r['positions'],r['strips']),(206,1670,287))
        for view in r['views']:
            d=Display(self.lib,zone.SIZE,zone.SIZE,offset=(16*(2048-384),)*2)
            for tex in textures.values(): d.bind(*tex)
            path=OUT/('room_'+view['view']+'.bin')
            self.assertEqual(sha(path.read_bytes()),view['stream_sha256'])
            self.assertEqual(replay(path,d),sum(view['packets'].values()))
            self.assertEqual(sha(d.image()),view['image_sha256'])
            self.assertEqual(d.image(),path.with_suffix('.png').read_bytes())
            self.assertEqual(d.fragments,view['pixel_writes'])
        self.assertGreater(r['views'][1]['packets']['fan'],0)


if __name__=='__main__':
    unittest.main()
