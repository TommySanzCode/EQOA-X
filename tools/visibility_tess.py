"""Independent host tessellation and VIF packing for controlled format-4 strips."""
import struct
from .visibility import _single as f
from .pose_oracle import BASE, Word, bits
from .raster_oracle import (StripEE, RASTER, SPAD, PRIM, PRIMS, PALETTE,
                            PALETTES, MATERIALS, STRIPS, VERTICES, IDENTITY)
from .ee_render_oracle import RenderEE

OUTPUT = 0x30000
BOUNDS = 0x21000
TESS = RASTER + 0x40
PACKING = (1/32, 1/1024, 1/128, f(1/127))


def planes():
    """InitTree at 0082fbf8. Return plane coefficients and signed child indices."""
    for i in range(16):
        axis = 1 if i==0 else 0 if i==1 or 4<=i<8 else 2
        sign = -1 if i in (6,7,10,11,14,15) else 1
        children = (1,1) if i==0 else (2*i,2*i+1) if i<8 else (-1,-1)
        yield (*(sign if j==axis else 0 for j in range(3)), -7 if i>=4 else 0, *children)


TREE = tuple(planes())


def split(vertices, plane):
    """Emit previous endpoints, starting at the closing edge. On-plane points go to both."""
    positive, negative = [], []
    axis = next(i for i in range(3) if plane[i])
    def distance(v):
        return f(v[axis]*plane[axis]+plane[3])
    prev = vertices[-1]
    d = distance(prev)
    for cur in vertices:
        e = distance(cur)
        if d>=0:
            positive.append(prev)
        if d<=0:
            negative.append(prev)
        if d<0<e or e<0<d:
            # Interpolate from the strictly negative side in both directions.
            a,b,da,db = (prev,cur,d,e) if d<0 else (cur,prev,e,d)
            alpha = f(da/f(da-db))
            v = tuple(f(x+f(f(y-x)*alpha)) for x,y in zip(a,b))
            positive.append(v)
            negative.append(v)
        prev,d = cur,e
    return positive, negative


def tessellate(vertices, index=0):
    plane = TREE[index]
    for polygon,child in zip(split(vertices,plane), plane[4:]):
        if len(polygon)<3:
            continue
        if child>=0:
            yield from tessellate(polygon,child)
        else:
            # StoreResult emits strip order, not a triangle fan.
            order = [0,1]
            lo, hi = 2,len(polygon)-1
            while lo<=hi:
                order.append(hi)
                if lo<hi:
                    order.append(lo)
                lo,hi = lo+1,hi-1
            yield [polygon[i] for i in order]


def decode_strip(packet, translation):
    count, = struct.unpack_from('<I',packet,16)
    if len(packet)!=48+32*count or not 3<=count<=30:
        raise ValueError('format-4 input length')
    for j in range(count):
        x,y,z,group,u,v = struct.unpack_from('<6h',packet,36+32*j)
        if group:
            raise ValueError('only group zero in this fixture')
        raw = struct.unpack_from('<8b',packet,56+32*j)
        normal = tuple(f(c*PACKING[2]) for c in raw[:3])
        color = tuple(f(c*PACKING[3]) for c in raw[4:])
        pos = tuple(f(f(x*PACKING[0]+t)+f(n*f(.01))) for x,t,n in zip((x,y,z),translation,normal))
        yield (*pos,*normal,*color,u*PACKING[1],v*PACKING[1])


def reference(packet, translation):
    points = list(decode_strip(packet,translation))
    for j in range(2,len(points)):
        tri = points[j-2:j+1]
        if j&1:
            tri.reverse()
        yield from tessellate(tri)


def dma(strip):
    n = len(strip)
    header = struct.pack('<12I',0x10000000|4*n+3,0,0,0,0,0,0,0x6c008000|((4*n+1)<<16),n,0,0,0)
    vertices = b''.join(struct.pack('<16f',*p[:3],1,*p[10:12],1,0,*p[3:6],0,*p[6:10]) for p in strip)
    return header+vertices+struct.pack('<4I',0,0,0,0x14000327)


class TessEE(StripEE):
    """Run the EE draw loop through recursive subdivision and DMA cursor updates."""
    def __init__(self):
        super().__init__()
        for start,n in ((0x80a520,112),(0x80a7a0,248),(0x80ab90,160),(0x80c680,132),
                        (0x822068,8),(0x822e10,2116),(0x823658,1068),(0x82fbc8,0x83090c-0x82fbc8)):
            self.words.update({a:Word.unpack_from(self.image,a-BASE)[0] for a in range(start,start+n,4)})
        self.entry = RenderEE().read(0x8fca18)
        if self.entry!=0x327 or self.run(0x82fbc8,TESS)!=0:
            raise ValueError('tessellation initialization')
        self.scratch[0x100:0x140] = IDENTITY
        struct.pack_into('<4f', self.scratch,0x210,*PACKING)
        for a,v in ((RASTER+0x4b80,PRIMS),(PRIMS,PRIM),(PRIM+8,4),(PRIM+0x40,1),
                    (PRIM+0x58,STRIPS),(PRIM+0x5c,BOUNDS),(PRIM+0x60,VERTICES),
                    (RASTER+0x4bec,PALETTES),(PALETTES,PALETTE),(PALETTE+12,PALETTE+16),
                    (PALETTE+16,MATERIALS),(RASTER+0x4c28,OUTPUT)):
            self.store(a,v)
        for addr in (PRIM+0x14,BOUNDS+4):
            struct.pack_into('<6f',self.mem,addr,*([-512]*3+[512]*3))
        self.store(SPAD+0x1cc,bits(512.))

    def read(self,addr,n=4):
        if addr==0x8fca18 and n==4:
            return self.entry
        return super().read(addr,n)

    def draw_strip(self, packet, translation, flags=0x20, enabled=1, light=1, blend=0, mode=1):
        if len(packet)>1024:
            raise ValueError('strip fixture capacity')
        self.run(0x822068,RASTER,enabled)
        self.store(SPAD+0x222,light,1)
        self.store(MATERIALS+12,flags)
        self.store(MATERIALS+0x3c,blend)
        self.store(BOUNDS,struct.unpack_from('<I',packet,16)[0])
        self.store(RASTER+0x4c24,OUTPUT)
        self.mem[OUTPUT:OUTPUT+0x40000] = bytes(0x40000)
        struct.pack_into('<4i',self.mem,STRIPS,0,1,0,len(packet)//16)
        struct.pack_into('<3f',self.mem,RASTER+0x49f8,*translation)
        self.mem[VERTICES:VERTICES+len(packet)] = packet
        if self.run(0x822e10,RASTER,0,0,mode,step_limit=2000000)!=0:
            raise ValueError('tessellation draw')
        return bytes(self.mem[OUTPUT:self.read(RASTER+0x4c24)])

