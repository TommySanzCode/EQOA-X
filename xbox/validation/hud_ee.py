"""Execute the linked Frontiers HUD geometry with supplied game state.

Use the PS2 calls as an independent source of draw requests. Stop at the
graphics API, not a GS or framebuffer simulation. The linked CLIENT segment
starts at 00400000, while the community map uses 00BB4980.
"""
import math,struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from tools.pose_oracle import PoseEE,Word,bits,real,BASE
APP,GAME,CHAT,OPTIONS=0x20000,0x1000,0x7000,0x8000
CLIENT=0x400000
def client_segment():
    raw=(ROOT/'analysis/Frontiers.elf').read_bytes()
    headers=Word.unpack_from(raw,28)[0]
    size,n=struct.unpack_from('<HH',raw,42)
    for i in range(n):
        t,off,base,_,length,*_=struct.unpack_from('<8I',raw,headers+size*i)
        if t==1 and base==CLIENT:return raw[off:off+length]
    raise ValueError('linked CLIENT missing')

class HudEE(PoseEE):
    def __init__(self):
        super().__init__()
        self.client=client_segment()
        self.words={}
        for pc,end in [
                (0x49c1d8,0x49c948),  # OnDrawSelf, UpdateGlow
                (0x4a23f8,0x4a2a80),  # DrawGauge, DrawCompass
                (0x511f58,0x511fa0),  # ExpForLevel
                (0x8c4b48,0x8c4b78),  # GetUITexture
                (0x816e70,0x816f10),  # HPR
                (0x80c4f0,0x80c51c),(0x80c680,0x80c704),(0x80dab0,0x80db18)]:
            self.words.update({p:self.read(p) for p in range(pc,end,4)})
        self.store(GAME+0x5c,1)
        self.store(GAME+0x688,CHAT)
        self.store(GAME+0x3c,-1)
        # 0 is a valid raster slot. Skip material creation only.
        self.store(GAME+0x24,0)
        self.store(APP+0x71f8,17)
        self.store(APP+0xc140,23)
        self.menu=False
        self.values={}
    def read(self,addr,n=4):
        if CLIENT<=addr<=CLIENT+len(self.client)-n:
            return int.from_bytes(self.client[addr-CLIENT:addr-CLIENT+n],'little')
        return super().read(addr,n)
    def draw(self,hp,power,capacity,level,xp,x,y,z,region,alpha,active):
        self.pieces=[]
        self.vertices=[]
        self.origins=[]
        self.values={0x422e48:hp,0x422ea0:power,0x422eb0:capacity,0x422e38:level,0x422ec0:xp}
        self.store(OPTIONS+0x96,region,1)
        self.store(GAME+0x2c,1 if active else -1)
        self.store(GAME+0x38,bits(alpha))
        struct.pack_into('<3f',self.mem,APP+0x198,x,y,z)
        self.run(0x49c1d8,GAME)
        return self.pieces,self.vertices,self.origins,real(self.read(GAME+0x38))
    def xy(self,addr):
        return struct.unpack_from('<ii',self.mem,addr)
    def extras(self,present,hp,disposition,alpha,selected,count):
        self.menu=True
        self.pieces=[]
        self.present=present
        self.target_hp=hp
        point,bar,menu,entries=0x9000,0x9100,0x9400,0x9500
        self.store(GAME+0x38,bits(alpha))
        self.store(APP+0x2bb64,int(disposition>=0))
        self.store(APP+0x2bb6c,disposition)
        self.store(point,20)
        self.store(point+4,348)
        for pc,end in [(0x49d1d0,0x49d590),(0x4a9cb8,0x4aa168)]:
            self.words.update({p:self.read(p) for p in range(pc,end,4)})
        self.run(0x49d1d0,GAME,point)
        self.store(bar+0x24,menu)
        self.store(bar+0x1c8,selected)
        self.store(bar+0x1d0,bits(alpha))
        self.store(bar+0x1f0,430)
        self.store(bar+0x1f4,25)
        self.store(menu+8,entries)
        self.store(menu+12,count)
        for n in range(count):
            self.store(entries+n*32+4,300+n)
        self.run(0x4a9cb8,bar)
        for pc in range(0x49d1d0,0x49d590,4):self.words.pop(pc)
        self.menu=False
        return self.pieces
    def service(self,pc,r,f):
        if pc==0x8c7cb8:r[2]=APP
        elif pc in self.values:r[2]=self.values[pc]
        elif pc==0x414ef0:r[2]=0x10000 # player exists
        elif pc==0x8bed80:r[2]=OPTIONS
        elif pc==0x126368:f[0]=bits(math.cos(real(f[12])))
        elif pc==0x1270c0:f[0]=bits(math.atan2(real(f[12]),real(f[13])))
        elif pc==0x127830:f[0]=bits(math.sqrt(real(f[12])))
        elif pc==0x81f4b0:self.uv=struct.unpack_from('<ff',self.mem,r[5])
        elif pc==0x81f2a0:
            self.vertices.append((*struct.unpack_from('<ff',self.mem,r[5]),*self.uv))
        elif self.menu and pc==0x422fa0:r[2]=0 if self.present else -1
        elif self.menu and pc==0x422f70:r[2]=self.target_hp
        elif self.menu and pc==0x8c3e18:
            self.pieces.append((r[5],r[6],r[7],-1,real(self.read(r[8]+12))))
        elif self.menu and pc==0x8c1c18:
            x,y=self.xy(r[7])
            cap=self.read(0x909df8+r[8]*36+16)
            self.pieces.extend([(r[8],x,y,-1,real(f[12])),(r[9],x+cap,y,r[10]-2*cap,real(f[12])),
                                (r[8],x+r[10]-cap,y,-1,real(f[12]))])
        elif self.menu and pc==0x8c12c0:
            assert self.xy(r[7])==(22,22)
            self.pieces.append((r[5],*self.xy(r[6]),22,real(f[12])))
        elif self.menu and pc in (0x809668,0x4507c8,0x8c4698,0x809378,0x8c46e0,0x8c4728):
            r[2]=0
        elif pc in (0x8c1410,0x8c1618,0x8c1728):
            width,height=self.xy(r[7]) if pc==0x8c1728 else (-1,-1)
            assert height==-1
            self.pieces.append((r[5],*self.xy(r[6]),width,1.0 if pc==0x8c1410 else real(f[12])))
        elif pc in (0x49c948,0x49cd70,0x49d0b8,0x49d1d0):
            self.origins.append(self.xy(r[5]))
        elif pc in (0x411b80,0x8c3bc8,0x450748,0x4a2a80,0x423150,0x8c6da8,
                    0x8c6e40,0x8c6d78,0x8c6d38,0x8c6dd0,0x8c3be8,0x81ff60,
                    0x81f4f0,0x81e760,0x81e7e0,0x80d8e8):
            r[2]=0
        else:super().service(pc,r,f)

if __name__=='__main__':
    print(HudEE().draw(128,80,100,1,211,1,0,0,0,.3,True))
