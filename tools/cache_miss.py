"""Drive the linked VIEESurfCache on cold room surfaces without prefilled residency."""
from pathlib import Path
import struct
import sys
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.room_trace import (RoomEE, Evidence, LAVA, CACHE, RASTER, SURFACE_TABLE,
                              ZONE, ROOM_INDEX, VIEW, SCENE, object_at, check,
                              verify_layers, verify_textures)

GENERATION = 0x8fca38
BUFFER = 0x180000
CURSOR = RASTER+0x4c24
FIRST, LAST = 0x200000, 0x380000


class ColdRoom(RoomEE):
    """Run the existing linked parser with an initially empty texture cache."""
    def __init__(self, evidence, data, first=FIRST, last=LAST):
        super().__init__(evidence,data)
        self.words.update({pc:evidence.read(pc) for lo,hi in (
            (0x8281f8,0x8286ec), (0x82aa80,0x82ec00)) for pc in range(lo,hi,4)})
        self.store(CURSOR, BUFFER)
        self.store(CURSOR+4, BUFFER)
        self.store(GENERATION, 1000)
        for entry,offset in ((0x8281f8,0x20),(0x828368,0x38),(0x828560,0x4c)):
            self.run(entry,CACHE+offset)
        check(self.run(0x82aa80,CACHE,first,last)==0, 'cache initialization')

    def store(self,addr,value,n=4):
        if (CACHE<=addr and addr+n<=CACHE+0x60) or addr==GENERATION:
            for j in range(n):
                self.temp[addr+j]=(value>>(8*j))&255
        else:
            super().store(addr,value,n)

    def service(self, pc, r, f):
        if pc==0x8e0a60:
            self.services[pc]+=1
            r[2]=0
        else:
            super().service(pc,r,f)

    def seed_residency(self,pal):
        # The parser already made the surfaces. Keep all cache handles cold.
        p = object_at(self.data,pal+12)[3]
        _, _, n, end = object_at(self.data,p)
        check(n==9, 'palette size')
        self.surfaces = {}
        p+=12
        for i in range(n):
            key,w,h,fmt,levels,colors = struct.unpack_from('<6I',self.data,p+12)
            ptr=self.read(SURFACE_TABLE+12*i)
            check(self.read(ptr)==key and self.read(ptr+0x18)==0xffffffff,'surface not cold')
            check(fmt==1 and colors==256 and w==h, 'expected square indexed surface')
            self.surfaces[key]=dict(ptr=ptr,width=w,height=h,cached_levels=levels-4,
                                    slot=i,offset=p)
            p=object_at(self.data,p)[3]
        check(p==end, 'surface extent')
        self.material_array=end

    def redraw(self):
        self.store(SCENE+0x544,self.read(SCENE+0x544)+1)
        check(self.run(0x8b10d0,ZONE,ROOM_INDEX,VIEW)==0,'redraw')


Q = struct.Struct('<4I')


def align(n, block):
    return (n+block-1)//block*block


def layout(surface, base):
    """Reconstruct 8-bit indexed cache offsets. Heights below 16 are absent."""
    w,h=surface['width'],surface['height']
    pos=base
    result=[]
    for _ in range(surface['cached_levels']):
        check(w>=16 and h>=16, 'retained level')
        result.append((pos,w,h))
        pos+=align(max(128,w)*(max(64,h) if w>128 else h),256)
        w,h=w//2,h//2
    return result,align(pos,8192)


def transfer(dest, source, w, h, palette=False):
    """Build one CNT/DIRECT and REF, followed separately by the referenced prefix."""
    payload=w*h*(4 if palette else 1)//16
    block=(dest>>8) | (1 if palette else max(2,w//64))<<16 | (0 if palette else 19)<<24
    packet=b''.join(Q.pack(*record) for record in (
        (0x10000005,0,0,0), (0,0,0x11000000 if palette else 0,0x50000004),
        (0x8003,0x10000000,14,0), (0,block,0x50,0),
        (0,0,0x51,0), (w,h,0x52,0), (0x30000000|payload+4,source,0,0)))
    prefix=b''.join(Q.pack(*record) for record in (
        (0,0,0,0x50000000|payload+3), (1,0x10000000,14,0),
        (0,0,0x53,0), (0x8000|payload,0x08000000,0,0)))
    return packet,prefix


def flush():
    return b''.join(Q.pack(*record) for record in (
        (0x10000003,0,0,0),(0,0,0,0x50000002),(0x8001,0x10000000,14,0),(1,0,0x3f,0)))


def residents(m):
    return [s['slot'] for s in m.surfaces.values() if m.read(s['ptr']+24)!=0xffffffff]


def verify_cold(m):
    """Compare the default arena's six uploads with independently built records."""
    materials = verify_layers(m,{})
    packets = m.packets()
    textures = verify_textures(m)
    layers = []
    for mat in materials:
        if mat['index'] in packets:
            for j,layer in enumerate(mat['layers']):
                tex0,reg=struct.unpack_from('<QQ',packets[mat['index']],32+272*j+16*5)
                check(reg==6,'TEX0 register')
                layers.append(dict(**layer, tex0=tex0))
    check([l['slot'] for l in layers]==[1,2,3,4,5,6], 'surface order')
    check(residents(m)==[1,2,3,4,5,6], 'cold residency')
    # For these sizes all six 1 KiB palettes fit in the first 8 KiB page.
    # Each subsequent index allocation begins on its own page boundary.
    base=FIRST+8192
    count=transfer_bytes=index_bytes=0
    cursor=BUFFER
    for i,layer in enumerate(layers):
        s=textures[layer['key']]
        p=s['ptr']
        palette=FIRST+1024*i
        levels,next_base=layout(s,base)
        index=m.read(p+24)
        node=m.read(CACHE+64)+104*index
        check(m.read(node+16)==s['slot'] and m.read(node+100)==1000+i,'slot and generation')
        check(m.read(node+32)==palette and m.read(node+44)==next_base-base,'cache interval')
        check(m.read(node+48)==len(levels),'mip count')
        check(all(m.read(node+52+j*4)==l[0] for j,l in enumerate(levels)),'mip destinations')
        tex0=layer['tex0']
        check((tex0&16383,(tex0>>37)&16383,(tex0>>20)&63)==(base>>8,palette>>8,19),'TEX0')
        # Skip interleaved room material/geometry and dither submissions.
        while cursor<m.read(CURSOR) and m.read(cursor)!=0x10000005:
            cursor+=16
        data=m.read(p+0x138)
        for j,(dest,w,h) in enumerate([(palette,16,16),*levels]):
            source=data+m.read(p+(0x2c if j==0 else 0x4c+24*(j-1)))-64
            record,prefix=transfer(dest,source,w,h,j==0)
            check(m.mem[cursor:cursor+len(record)]==record,f'DMA slot {i+1} level {j}')
            check(m.mem[source:source+64]==prefix,'referenced IMAGE header')
            cursor+=len(record)
            transfer_bytes+=len(record)
            count+=1
        check(m.mem[cursor:cursor+64]==flush(),'TEXFLUSH')
        cursor+=64
        transfer_bytes+=64
        index_bytes+=s['matched_index_bytes']
        base=next_base
    check(m.read(CACHE+28)==6 and m.read(GENERATION)==1006,'download count')
    return dict(ee_steps=m.steps,pcs=len(m.visited),uploads=count,matched_indices=index_bytes,
                transfer_bytes=transfer_bytes,chain_bytes=m.read(CURSOR)-BUFFER,
                reserved=m.read(CACHE+20))


if __name__=='__main__':
    machine=ColdRoom(Evidence(),LAVA.read_bytes()).load()
    print(verify_cold(machine))

