"""Exercise the linked virtual draw dispatch with one synthetic attachment."""
import struct
from .pose_oracle import BASE, Word, PoseEE
from .pose_matrices import ROUTINES, check, MAT

BATCH = {
    0x87fd28:96, 0x8406e0:252, 0x863a38:564, 0x864c90:160,
    0x864d30:116, 0x867c70:8, 0x866740:156, 0x81c828:56,
    0x81c860:8, 0x88f000:68,
}
# Projected addresses above the packed clips, below the EE stack.
RASTER, BUFFER, SKIN, LINK = 0x1f0000,0x1f6000,0x1f9000,0x1fa000
BLENDS, SPAD = 0x1f7000,0x70000000
IDENTITY = MAT.pack(*(int(i%5==0) for i in range(16)))


class RasterEE(PoseEE):
    def __init__(self):
        super().__init__()
        self.words.update({a:Word.unpack_from(self.image,a-BASE)[0]
                           for entry,size in {**ROUTINES,**BATCH}.items()
                           for a in range(entry,entry+size,4)})
        self.scratch = bytearray(0x400)
        self.scratch[:64] = IDENTITY
        self.calls = []
        self.draw_result = 0

    def read(self,addr,n=4):
        if SPAD <= addr <= SPAD+len(self.scratch)-n:
            return int.from_bytes(self.scratch[addr-SPAD:addr-SPAD+n],'little')
        return super().read(addr,n)

    def store(self,addr,value,n=4):
        if SPAD <= addr <= SPAD+len(self.scratch)-n:
            self.scratch[addr-SPAD:addr-SPAD+n] = value.to_bytes(n,'little')
        else:
            super().store(addr,value,n)

    def service(self,pc,r,f):
        if pc in (0x119a70,0x1309bc):
            dst,src = r[4:6]
            n = 64 if pc==0x119a70 else r[6]
            check(0<n<=2048 and n%16==0,'unexpected copy')
            for j in range(0,n,16):
                self.store(dst+j,self.read(src+j,16),16)
            r[2] = dst
        elif pc in (0x81f698,0x83f8c0,0x83fe28):
            self.calls.append((pc,*r[4:8]))
            r[2] = self.draw_result if pc==0x81f698 else 0
        else:
            super().service(pc,r,f)

    def attach(self,playback,sprite,scene,table,bones):
        check(self.read(0x906d78+0x1c)==0x8406e0,'character slot')
        check(self.read(0x907b58+0x1c)==0x88f000,'skin slot')
        for addr,v in ((sprite+0x3c,0x906d78),(sprite+0x40,len(playback.bones)),
                       (sprite+0x54,BLENDS),(sprite+0x68,LINK),(sprite+0x70,0),
                       (scene+0x4ba0,RASTER),(table+12,SKIN),(SKIN+0x3c,0x907b58),
                       (SKIN+0x44,71),(SKIN+0x48,82)):
            self.store(addr,v)
        self.store(sprite+0xc8,-1,8)
        self.mem[sprite+0x140:sprite+0x180]=IDENTITY
        struct.pack_into('<4i',self.mem,LINK,1,-1,-1,-1)
        # Reconstruct the original parent, child and sibling pointers.
        first=[-1]*len(playback.bones)
        for j in reversed(range(len(playback.bones))):
            parent,bind,_,fix=playback.bones[j]
            node=bones+256*j
            sibling=first[parent] if parent>=0 else -1
            struct.pack_into('<3i',self.mem,node,parent,first[j],sibling)
            struct.pack_into('<3f',self.mem,node+0x70,*fix)
            if parent>=0: first[parent]=j
        for j,(_,bind,_,_) in enumerate(playback.bones):
            struct.pack_into('<8f',self.mem,0x800,*bind)
            check(self.run(0x862358,sprite,j,0x800,0x814,f12=bind[4])==0,'bind')

    def draw(self,sprite,scene,now,flags=0x123):
        self.calls.clear()
        self.store(RASTER+0x4c24,BUFFER)
        self.store(scene+0x480,now,8)
        self.store(sprite+0xc0,now,8)  # precomputed identity center
        return self.run(0x87fd28,scene,0x555,0,flags)


PRIMS, PRIM, PALETTES, PALETTE = 0x1fa100,0x1fa500,0x1fa600,0x1faa00
MATERIALS, STRIPS, VERTICES = 0x1fab00,0x1fb000,0x1fb400


class StripEE(RasterEE):
    """Drive format 5 through the EE's REF tags. Material state is supplied."""
    def __init__(self):
        super().__init__()
        for pc,n in ((0x81f698,312),(0x823a88,464),(0x820280,12),(0x8221f0,144)):
            self.words.update({a:Word.unpack_from(self.image,a-BASE)[0] for a in range(pc,pc+n,4)})

    def load_mesh(self,packing,packets,depth):
        for a,v in ((RASTER+0x4c4c,1),(RASTER+0x4c28,BUFFER),(RASTER+0x4b80,PRIMS),
                    (PRIMS+71*12,PRIM),(PRIM+8,5),(PRIM+0x40,len(packets)),
                    (PRIM+0x58,STRIPS),(PRIM+0x60,VERTICES),(RASTER+0x4bec,PALETTES),
                    (PALETTES+82*12,PALETTE),(PALETTE+12,PALETTE+16)):
            self.store(a,v)
        struct.pack_into('<4f',self.mem,PRIM+0x30,*(2.**(-k) for k in packing),1/127)
        for i,flag in enumerate(depth):
            self.store(PALETTE+16+i*4,MATERIALS+i*64)
            self.store(MATERIALS+i*64+0x3c,int(not flag))
        addr=VERTICES
        for i,(material,data) in enumerate(packets):
            check(addr+len(data)<=0x1ff000 and len(data)%16==0,'strip payload')
            struct.pack_into('<4I',self.mem,STRIPS+16*i,material,0,(addr-VERTICES)//16,len(data)//16)
            self.mem[addr:addr+len(data)]=data
            addr+=len(data)

    def service(self,pc,r,f):
        if pc in (0x8240f8,0x824740,0x81ffa0):
            self.calls.append((pc,*r[4:8]))
            r[2]=0
        else:
            super().service(pc,r,f)
