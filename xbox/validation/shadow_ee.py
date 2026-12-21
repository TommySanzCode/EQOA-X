"""Run the supplied Frontiers shadow projection in the linked EE interpreter.

Use explicit actor/slot matrices and triangle candidates. Capture the actual
calls to the raster instead of assuming that emulated pixels match a PS2.
"""
from __future__ import annotations
import math,struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from tools.visibility_ee import VisibilityEE,SCENE,put_floats
from tools.pose_oracle import real,bits,Word,BASE

ACTOR,LIST,TRIS,CLIP0,CLIP1,TRIANGLE=0x18000,SCENE+0x17f0,0x30000,0x33000,0x33100,0x33200
ENTRIES=[(0x87ee00,0x87f6fc),(0x80c680,0x80c704),(0x80a520,0x80a590),
         (0x80a7a0,0x80a898),(0x80b6b0,0x80b8c4),(0x882808,0x882810),
         (0x879e58,0x879edc),(0x879f28,0x87a1a0),(0x80b2c0,0x80b370),
         (0x8144c0,0x8145cc),(0x816c28,0x816ccc),(0x83a708,0x83a988)]


def floats(m,addr,count):
    return struct.unpack_from(f'<{count}f',m.mem,addr)


class ShadowEE(VisibilityEE):
    def __init__(self,child=False):
        super().__init__()
        for first,last in ENTRIES:
            self.words.update({p:Word.unpack_from(self.image,p-BASE)[0] for p in range(first,last,4)})
        self.words.pop(0x882b00,None)
        if not child:
            # Intersect gets its own stack, joined through the actual query list.
            self.subquery=ShadowEE(True)

    def project(self,matrix,slots,tris):
        self.reset()
        self.matrix=matrix
        self.slots=slots
        self.candidates=tris
        self.vertices,self.bias,self.seen=[],[],[]
        self.store(SCENE+0x1880,42)
        self.store(LIST+4,200)
        self.store(LIST+8,TRIS)
        self.store(LIST+12,9)
        self.store(LIST+16,CLIP0)
        self.store(LIST+24,CLIP1)
        put_floats(self,ACTOR+0x44,matrix[12:15])
        result=self.run(0x87ee00,SCENE,ACTOR)
        assert not result and self.seen==[5,6,4,7,0,1] and self.bias==[15,0]
        assert self.read(LIST)*3==len(self.vertices)
        return self.box,self.vertices

    def service(self,pc,r,f):
        if pc==0x832ad8:  # default scene filter
            r[2]=r[4]
        elif pc==0x882b00:
            r[2]=0x1a000
        elif pc==0x882790:
            put_floats(self,r[6],self.matrix)
            r[2]=0
        elif pc==0x83ef90:
            self.seen.append(r[5])
            q=self.slots.get(r[5],self.matrix[12:15])
            put_floats(self,r[8],[*self.matrix[:12],*q,1.])
            r[2]=0
        elif pc==0x126368:f[0]=bits(math.cos(real(f[12])))
        elif pc==0x127830:f[0]=bits(math.sqrt(real(f[12])))
        elif pc==0x887480:
            assert r[7]==LIST
            self.box=floats(self,r[5],6)
            sub=self.subquery
            sub.mem[LIST:LIST+144]=self.mem[LIST:LIST+144]
            for i,tri in enumerate(self.candidates):
                put_floats(sub,TRIANGLE,tri)
                sub.run(0x879f50,LIST,i,TRIANGLE,TRIANGLE+12,TRIANGLE+24)
            self.mem[LIST:LIST+144]=sub.mem[LIST:LIST+144]
            n=self.read(LIST)
            assert 0<=n<=200
            self.mem[TRIS:TRIS+n*40]=sub.mem[TRIS:TRIS+n*40]
            r[2]=0
        elif pc==0x81ff60:
            assert r[5]==42
        elif pc==0x8242c0:self.bias.append(r[5])
        elif pc==0x81f4f0:self.color=floats(self,r[5],4)
        elif pc==0x81f4b0:self.uv=floats(self,r[5],2)
        elif pc==0x81f3c0:
            assert self.color[:3]==(1.,1.,1.)
            self.vertices.append((*floats(self,r[5],3),*self.uv,self.color[3]))
        elif pc in (0x81e8e8,0x81e968):r[2]=0
        else:super().service(pc,r,f)
