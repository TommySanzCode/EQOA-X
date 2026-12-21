"""Replay the two format-0 disc textures under controlled VIEESurfCache conditions."""
from contextlib import closing
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import struct
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.asset_formats import open_archive
from tools.cache_miss import (ColdRoom, BUFFER, CACHE, CURSOR, FIRST, GENERATION,
                               LAVA, Q, RASTER, SURFACE_TABLE, align, flush)
from tools.map_systems import Evidence, ROOT, check
from tools.room_trace import FILE, LRU, PACKETS, object_at
from tools.ee_render import Pass, pair, pass_qwords, raw


PAGE = 8192


@dataclass(frozen=True)
class Texture:
    archive: str
    offset: int
    key: int
    width: int
    height: int
    source: bytes

    @property
    def image_bytes(self):
        """PSMT4 reservation in bytes. The two real images have one level each."""
        rows = max(128, self.height) if self.width > 128 else self.height
        return align(max(128, self.width)*rows//2, PAGE)


def textures():
    images = []
    with closing(sqlite3.connect((ROOT/'assets/frontiers.sqlite').as_uri()+'?mode=ro', uri=True)) as db:
        sql = """select path,stored_size,stored_sha256,pos,resource_id,width,height,stride
                 from archive join mip using(id) where format=0 and level=0 order by path"""
        for path, size, digest, pos, key, w, h, stride in db.execute(sql):
            with open_archive(ROOT/'extracted', dict(path=path,size=size,sha256=digest)) as (data, _):
                tag, version, children, end = object_at(data, pos)
                check((tag, version, children) == (0x1000, 0, 0), "ESF surface")
                check(struct.unpack_from('<6I', data, pos+12) == (key,w,h,0,1,16), "format-0 metadata")
                check(struct.unpack_from('<I',data,pos+100)[0] == stride == w//2, "4-bit stride")
                check(pos+104+stride*h == end, "surface extent")
                images.append(Texture(path, pos, key, w, h, bytes(data[pos:end])))
    check([(t.archive,t.offset) for t in images] ==
          [('DATA2/ADDART.CSF',3440),('DATA2/UI.CSF',380032)], "format-0 inventory")
    return tuple(images)


def upload(t, palette, image, clut_ref, image_ref):
    """Rebuild both DMA control packets and the IMAGE headers at their REF targets."""
    stream = bytearray()
    refs = {}
    for dest, src, w, h, is_clut in ((palette,clut_ref,8,2,True),
                                     (image,image_ref,t.width,t.height,False)):
        payload = w*h//4 if is_clut else w*h//32
        target = (dest>>8) | (1<<16 if is_clut else (max(2,w//64)<<16)|(20<<24))
        records = ((0x10000005,0,0,0), (0,0,0x11000000 if is_clut else 0,0x50000004),
                   (0x8003,0x10000000,14,0), (0,target,0x50,0), (0,0,0x51,0),
                   (w,h,0x52,0), (0x30000000|(payload+4),src,0,0))
        stream.extend(b''.join(Q.pack(*r) for r in records))
        refs[src] = b''.join(Q.pack(*r) for r in (
            (0,0,0,0x50000000|(payload+3)), (1,0x10000000,14,0),
            (0,0,0x53,0), (0x8000|payload,0x08000000,0,0)))
    return bytes(stream)+flush(), refs


def registers(t, palette, image, flags, bias):
    """Active TEX0_1 and TEX1_1 fields on single-level format-0 input."""
    tex0 = ((image>>8) | (max(2,t.width>>6)<<14) | (20<<20) |
            ((t.width.bit_length()-1)<<26) | ((t.height.bit_length()-1)<<30) |
            ((1 if flags&1 else 3)<<34) | ((palette>>8)<<37) | (1<<61))
    signed_byte = (int(-127*bias)+128)%256-128
    tex1 = ((signed_byte<<32) | (0x140 if flags&8 else 0x160)) & ((1<<64)-1)
    return tex0,6,tex1,0x14


class FourBitCache(ColdRoom):
    """Inherit the linked cache and memory setup. Only the standalone surface parser runs."""
    def __init__(self, evidence, images, pages):
        super().__init__(evidence, LAVA.read_bytes(), FIRST, FIRST+pages*PAGE)
        for lo, hi in ((0x82a8d8,0x82aa80),(0x85a2f8,0x85a490)):
            self.words.update((pc, evidence.read(pc)) for pc in range(lo, hi, 4))
        self.images = images
        self.slots = []
        for i, t in enumerate(images):
            self.data = t.source
            check(self.parse(0x851118,0) == i, "surface handle")
            ptr = self.read(SURFACE_TABLE+12*i)
            check((self.read(ptr),self.read(ptr+16),self.read(ptr+24)) == (t.key,0,0xffffffff),
                  "cold surface state")
            check((self.read(ptr+40),self.read(ptr+64),self.read(ptr+80)) ==
                  (16,1,t.width//2), "surface layout")
            data = self.read(ptr+0x138)
            clut = data+self.read(ptr+0x2c)
            image = data+self.read(ptr+0x4c)
            check(self.mem[clut:clut+64] == t.source[36:100], "16-color palette bytes")
            check(self.mem[image:image+len(t.source)-104] == t.source[104:], "packed indices")
            self.slots.append((ptr,clut-64,image-64))
        check(self.read(CURSOR)==BUFFER and self.read(CACHE+20)==0, "unprimed cache")

    def service(self, pc, r, f):
        if pc == 0x8076c8:
            # These objects contain no skipped lower mips, unlike LAVASTM.
            check(r[4]==FILE and self.file_stack.pop()==(0x1000,0,0,self.pos), "single mip end")
            r[2] = 0
        else:
            super().service(pc,r,f)

    def bind(self, i, *, flags=0, bias=0., dirty=False, stale=False):
        """Supply one material and pass per texture. Select the normal LRU path."""
        ptr, clut_ref, image_ref = self.slots[i]
        mat = 0x1a0000+0x200*i
        layer = mat+0x30
        self.store(mat+0x20,int(dirty))
        self.store(layer,i)
        self.store(layer+4,flags)
        struct.pack_into('<f',self.mem,layer+0x34,bias)
        if stale:
            self.store(layer+0x48,0xffffffff)
        before = self.read(CURSOR)
        self.visited.clear()
        result = self.run(0x82abb8,CACHE,ptr,mat,layer,RASTER,CURSOR,0)
        after = self.read(CURSOR)
        state = dict(slot=i, result=result, reserved=self.read(CACHE+20),
                     resident=[j for j,(p,_,_) in enumerate(self.slots) if self.read(p+24)!=0xffffffff],
                     sent=after-before, set_pass=0x82b280 in self.visited)
        if result != 1:
            check(before==after and 0x82c198 not in self.visited, "unexpected download")
        if result == -1:
            check(0x82ad34 in self.visited and 0x82ad18 in self.visited and
                  self.read(ptr+24)==0xffffffff, "expected image shortage after CLUT allocation")
            return state
        t = self.images[i]
        node = self.read(CACHE+64)+104*self.read(ptr+24)
        palette, image = self.read(node+32), self.read(node+52)
        check((self.read(node+16),self.read(node+28),self.read(node+40),self.read(node+44),
               self.read(node+48)) == (i,256,20,t.image_bytes,1), "PSMT4 node")
        check(self.read(layer+0x48)==self.read(node+100), "generation")
        check(struct.unpack_from('<4Q',self.mem,layer+0x50)==registers(t,palette,image,flags,bias),
              "TEX0 and TEX1")
        check(bool(self.read(mat+0x20))==state['set_pass'], "material update flag")
        if result == 1:
            command, refs = upload(t,palette,image,clut_ref,image_ref)
            check(self.mem[before:after]==command, "DMA and TEXFLUSH")
            for ref, prefix in refs.items():
                check(self.mem[ref:ref+64]==prefix, "referenced image prefix")
        state.update(palette=palette, image=image, generation=self.read(node+100))
        return state


def run(evidence, images, pages):
    m = FourBitCache(evidence,images,pages)
    sequence = (0,1,1,1,0) if pages==2 else (0,0,1,1,0,1)
    steps = [m.bind(i) for i in sequence]
    count = sum(s['result']==1 for s in steps)
    check(m.read(GENERATION)==1000+count and m.read(CACHE+28)==count, "generation count")
    check(m.read(CURSOR)==BUFFER+288*count, "command count")
    return dict(pages=pages, downloads=count, chain_bytes=288*count, calls=steps)


def material_packet(images, bases):
    """A constructed two-pass material with zero color and UV input rows."""
    words = [(0,0,0x10000000,0x6c2301b3), (2,0,0,0)]
    for i, (t, image) in enumerate(zip(images,bases,strict=True)):
        flags = i*9
        layer = Pass('textured',i,(0,0,0,0),flags,((0,0,0),)*3)
        qs = pass_qwords(layer,0x13)
        tex0, reg0, tex1, reg1 = registers(t,FIRST+256*i,image,flags,0.)
        widths = (2<<14)|(2<<34)|(2<<54)
        qs[5:9] = pair(tex0,reg0),pair(tex1,reg1),pair(widths,0x34),pair(widths,0x36)
        words.extend(qs)
    return raw(words)


def dual_pass(evidence, images, pages):
    """Follow the sole direct Cache caller using both parsed textures and supplied pass inputs."""
    m = FourBitCache(evidence, images, pages)
    mat = 0x1a0000
    for offset, value in ((8,2),(12,0x13),(32,1),(36,-1),(0x30,0),
                          (0xc0,1),(0xc4,9),(0xcc,1)):
        m.store(mat+offset,value)
    bases = (FIRST+PAGE, FIRST+(2 if pages==4 else 1)*PAGE)
    calls = []
    for draw in range(2):
        before = m.read(CURSOR)
        result = m.run(0x81ffa0, RASTER, mat, CURSOR)
        check(result==(-1 if pages==2 else 0), "AddMaterial status")
        chain = bytearray()
        if not draw or pages<4:
            for i in range(1 if pages==2 else 2):
                _,clut_ref,image_ref = m.slots[i]
                # After the failed first UI attempt, one palette allocation remains.
                palette = FIRST+256*i
                packet,refs = upload(images[i],palette,bases[i],clut_ref,image_ref)
                chain.extend(packet)
                for ref,prefix in refs.items():
                    check(m.mem[ref:ref+64]==prefix, "dual pass REF prefix")
        if result == 0:
            if not draw:
                chain.extend(raw([(0x10000003,0,0,0),(0,0,0x10000000,0x50000002),
                                  pair(0x1000000000008001,14),pair(0x6071243571603524,0x44)]))
            slot = draw if pages==3 else 0
            dest = PACKETS+1024*slot
            check((m.read(mat+36),m.read(LRU+slot*24))==(slot,dest), "material LRU")
            chain.extend(Q.pack(0x30000024,dest,0,0))
            actual = bytearray(m.mem[dest:dest+576])
            # Single-level textures never use these six mip addresses per pass.
            # Leave register IDs and widths in the byte comparison.
            for q in (9,10,26,27):
                unused = 0x3fff | (0x3fff<<20) | (0x3fff<<40)
                struct.pack_into('<Q',actual,16*q,m.read(dest+16*q,8)&~unused)
            check(actual==material_packet(images,bases), "two-pass material")
        else:
            check(m.read(mat+36)==0xffffffff, "unexpected material slot on failure")
        check(m.mem[before:m.read(CURSOR)]==chain, "AddMaterial command bytes")
        calls.append(dict(status=result, sent=len(chain), downloads=m.read(CACHE+28),
                          resident=[i for i,(p,_,_) in enumerate(m.slots) if m.read(p+24)!=0xffffffff]))
    return calls


if __name__ == '__main__':
    evidence, images = Evidence(), textures()
    print(json.dumps([dict(**run(evidence,images,n), dual_pass=dual_pass(evidence,images,n))
                      for n in (4,3,2)],indent=2))
