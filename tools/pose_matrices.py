"""Execute the linked SUPPORT hierarchy, blend and VIF upload routines."""
import math
import struct
from .pose_oracle import BASE, PoseEE, Word

ROUTINES = {
    0x866100:156, 0x8661a0:376, 0x80e208:276, 0x80c520:120,
    0x866478:332, 0x80c4f0:44, 0x80d8e8:36, 0x843510:44,
    0x843540:56, 0x843500:12, 0x81c8b8:364,
    0x862358:536, 0x80e118:240, 0x80c788:504, 0x80f438:136,
    0x80c478:84, 0x80e750:784, 0x866080:124,
}
SPRITE, NODES, POOL, BLENDS = 0x1000, 0x2000, 0x6600, 0x7000
RASTER, PACKET = 0x9000, 0x10000
MAT = struct.Struct('<16f')


def check(value, reason):
    if not value:
        raise AssertionError(reason)


def difference(actual, expected):
    errors = [abs(a-b) for x,y in zip(actual, expected, strict=True)
              for a,b in zip(x,y,strict=True)]
    check(all(map(math.isfinite,errors)) and max(errors)<4e-6,'EE matrix disagreement')
    return max(errors)


class MatrixEE(PoseEE):
    def __init__(self):
        super().__init__()
        self.words = {a:Word.unpack_from(self.image,a-BASE)[0] for pc,n in ROUTINES.items()
                      for a in range(pc,pc+n,4)}

    def service(self, pc, r, f):
        check(pc == 0x1309bc, f'unhandled matrix service {pc:08x}')
        dst,src,n = r[4:7]
        check(BLENDS <= src < src+n <= BLENDS+68*64 and
              PACKET < dst < dst+n <= PACKET+276*16,'unexpected memcpy')
        self.mem[dst:dst+n] = self.mem[src:src+n]
        r[2] = dst

    def populate(self, frame, attachment_node):
        self.mem[:] = bytes(len(self.mem))
        bones = frame['bones']
        check(0<len(bones)<=68 and bones[0][0]==-1,'unexpected skeleton')
        for addr,value in ((0x40,len(bones)),(0x48,NODES),(0x54,BLENDS),(0x68,POOL),(0x70,0)):
            self.store(SPRITE+addr,value)
        self.store(POOL+4,attachment_node)
        self.store(POOL+8,-1)
        self.store(RASTER+0x4c24,PACKET)
        children = [[] for _ in bones]
        siblings = [-1]*len(bones)
        for j,(parent,*_) in enumerate(bones[1:],1):
            check(0 <= parent < j,'bad parent index')
            if children[parent]: siblings[children[parent][-1]]=j
            children[parent].append(j)
        for j,(bone,pose) in enumerate(zip(bones,frame['poses'],strict=True)):
            addr = NODES+j*256
            struct.pack_into('<3i',self.mem,addr,bone[0],children[j][0] if children[j] else -1,siblings[j])
            struct.pack_into('<8f',self.mem,addr+0x10,*pose)
            struct.pack_into('<3f',self.mem,addr+0x70,*bone[3])
            # SetNodeBindPose copies the disc fields, calculates the inverse
            # model bind and decomposes the child-to-parent local transform.
            struct.pack_into('<8f',self.mem,0x800,*bone[1])
            check(self.run(0x862358,SPRITE,j,0x800,0x814,f12=bone[1][4])==0,'SetNodeBindPose')
            check(self.mem[addr+0x7c:addr+0x9c]==self.mem[0x800:0x820],'bind copy')
        inv = [MAT.unpack_from(self.mem,NODES+j*256+0xa0) for j in range(len(bones))]
        self.inverse_error = difference(inv,frame['inverse'])

    def upload(self, frame, attachment_node=-1):
        self.populate(frame,attachment_node)
        size = len(frame['bones'])
        check(self.run(0x866100,SPRITE)==0,'ProcessHierarchy')
        models = [MAT.unpack_from(self.mem,NODES+j*256+0x30) for j in range(size)]
        global_error = difference(models,frame['globals'])
        check(self.run(0x866478,SPRITE,RASTER)==0,'SetBlendMatrices')
        end = self.read(RASTER+0x4c24)
        if attachment_node != -1:
            check(end == PACKET and not any(self.mem[PACKET:PACKET+276*16]),'unexpected upload')
            return None
        qwc = size*4+size//32+1
        check(self.read(0x8fc9dc)==612 and self.read(PACKET)==0x10000000|qwc,'matrix base or CNT tag')
        check(end==PACKET+(1+qwc)*16,'DMA cursor')
        cursor,rows = PACKET+16,[]
        for first in range(0,size,32):
            count=min(size-first,32)
            addr = 612+len(rows)*4
            header = struct.unpack_from('<4I',self.mem,cursor)
            check(header==(0,0,0x10000000,0x6c000000|(count<<18)|addr),'VIF matrix group')
            cursor+=16
            for _ in range(count):
                matrix = MAT.unpack_from(self.mem,cursor)
                check(matrix==MAT.unpack_from(self.mem,BLENDS+64*len(rows)),'matrix copy')
                rows.append(matrix)
                cursor+=64
        # Multiple of 32 reserves a final quadword even though the branch
        # at 0081c9a4 skips its header. The caller supplies zeroed storage.
        check(end-cursor == (0 if size%32 else 16),'unconsumed packet data')
        return rows,global_error,difference(rows,frame['blends'])
