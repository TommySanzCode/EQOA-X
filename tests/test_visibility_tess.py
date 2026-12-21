"""Compare the linked tessellation path and its generated VIF payloads."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.visibility_tess import TessEE, TREE, TESS, dma, reference
from tools.room_trace import iter_strips
from tools.vu_draw import DrawVU, QW
from tools.gif_path import decode
from tools.ee_render import fixture

TRANSLATION = (155.,83.,204.)


class Tessellation(unittest.TestCase):
    def test_room_payloads(self):
        m = TessEE()
        for i,node in enumerate(TREE):
            self.assertEqual(struct.unpack_from('<4f2i',m.mem,TESS+i*24),node)
        total = [0]*5
        digest = sha256()
        for key,i,packet in iter_strips():
            strips = list(reference(packet,TRANSLATION))
            emitted = m.draw_strip(packet,TRANSLATION)
            expected = b''.join(dma(strip) for strip in strips)
            self.assertEqual(len(emitted),len(expected),i)
            self.assertTrue(emitted==expected, f'material {key} strip {i}')
            self.assertEqual(m.read(TESS+0x300),0xffffffff)
            digest.update(emitted)
            counts = [1,QW.unpack_from(packet,16)[0]-2,len(strips),sum(map(len,strips)),len(emitted)]
            total = [a+b for a,b in zip(total,counts)]
        self.assertEqual(total,[287,1096,1344,4280,359936])
        self.assertEqual(digest.hexdigest(),'cc89da49bc2a5dcb95884592307f286c87513c3c6c67a50962313cb0f3bbe047')
        print('Tessellation comparison',m.steps,'instructions',len(m.visited),'addresses')

    def test_gates(self):
        m = TessEE()
        p = next(iter_strips())[2]
        for kwargs in ({'flags':0},{'enabled':0},{'light':0},{'mode':2},{'blend':1}):
            self.assertEqual(m.draw_strip(p,TRANSLATION,**kwargs),b'',kwargs)
        self.assertEqual(m.draw_strip(p,TRANSLATION,blend=1,mode=2),
                         m.draw_strip(p,TRANSLATION))

    def test_first_strip_vu(self):
        m, vu = TessEE(), DrawVU()
        data = m.draw_strip(next(iter_strips())[2],TRANSLATION)
        state = fixture(screen=((1,0,0,0),(0,1,0,0),(0,0,1,0),(128,128,1024,1)),
                        clip=((1/128,0,0,0),(0,1/128,0,0),(0,0,1/128,0),(0,0,0,1)))
        i = draws = 0
        while i<len(data):
            count = QW.unpack_from(data,i+32)[0]
            vu.setup(state,21 if draws%2==0 else 314)
            for j in range(4*count+1):
                vu.load(vu.top+j,QW.unpack_from(data,i+32+16*j))
            i+=64+64*count
            cmd = QW.unpack_from(data,i-16)[3]
            self.assertEqual(cmd,0x14000327)
            kicks = vu.execute(cmd&65535)
            self.assertEqual(len(kicks),2)
            prim,vertices = decode(kicks[1][2])
            self.assertEqual((prim&7,len(vertices)),(4,count))
            draws+=1
        self.assertEqual((i,draws),(len(data),8))


if __name__=='__main__':
    unittest.main()

