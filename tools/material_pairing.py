"""Recover references for the two indexed 4-bit surfaces at the UI/raster boundary."""
from contextlib import closing
import hashlib
import json
import sqlite3
import struct
import sys

from tools.asset_formats import open_archive, objects, resource_hash
from tools.cache_modes import textures
from tools.frame_ee import FrameEE, STACK
from tools.map_systems import OUT, ROOT, Evidence, check, hx, word
from tools.pose_oracle import bits, real

TABLE = 0x909df8
UI, TEXT, ROWS = 0x10000, 0x11000, 0x12000
DICT, NODES, RASTER, PANEL, SCENE, DISPLAY = 0x15000,0x16000,0x17000,0x18000,0x19000,0x20000
POINT = 0x21000
ROUTINES = (0x8bf038,0x808538,0x8c1410,0x8c4b48,0x8c0408,0x8095c8,0x809528,
            0x8c12c0,0x800618,0x8006a8,0x8011b0,0x800810,0x8c0660,0x809378,0x511928)


def archive_refs(images):
    hits = []
    index = (ROOT/'assets/frontiers.sqlite').as_uri()+'?mode=ro'
    total = 0
    with closing(sqlite3.connect(index,uri=True)) as db:
        sql = 'select path,stored_size,stored_sha256,logical_sha256 from archive order by path'
        archives = list(db.execute(sql))
        for path,size,sha,digest in archives:
            entry = dict(path=path,size=size,sha256=sha)
            with open_archive(ROOT/'extracted',entry) as (data,_):
                check(hashlib.sha256(data).hexdigest()==digest,'archive content')
                total += len(data)
                for texture in images:
                    key = struct.pack('<I',texture.key)
                    pos = data.find(key)
                    while pos != -1:
                        hits.append([path,pos,hx(texture.key)])
                        pos = data.find(key,pos+1)
    return dict(archives=len(archives),bytes=total,matches=hits)


def readstr(m,addr):
    end = m.mem.index(0,addr,addr+512)
    return m.mem[addr:end].decode('ascii')


class BlitTrace:
    def __init__(self):
        e = Evidence()
        m = self.m = FrameEE(e)
        m.words = {pc:e.read(pc) for a in ROUTINES for pc in e.body(a)}
        for a in (0x81cbb0,0x81d2c8,0x818960):
            m.words.update({pc:e.read(pc) for pc in e.body(a)})
        # FrameEE normally maps just CLIENT and SUPPORT. Map SETUP read-only too.
        image = (OUT/'Frontiers.elf').read_bytes()
        stride,count = struct.unpack_from('<HH',image,42)
        headers = [struct.unpack_from('<5I',image,word(image,28)+i*stride) for i in range(count)]
        (_,pos,base,_,n), = [h for h in headers if h[0]==1 and h[2]==0xb00000]
        m.mem.extend(bytes(base+n-len(m.mem)))
        m.mem[base:base+n] = image[pos:pos+n]
        m.code.append(range(base,base+n))
        for lo,hi in ((0xb0a5b8,0xb0a5ec),(0xb0a87c,0xb0a8e4)):
            m.words.update({pc:m.read(pc) for pc in range(lo,hi,4)})
        self.draws,self.names = [],[]
        self.fmt = readstr(m,0x909460)
        self.images = textures()

        def format_icon(r):
            dest,size,fmt,name = r[4:8]
            check(size==512 and fmt in (0x909460,0x53f548) and
                  readstr(m,fmt)==self.fmt,'icon format')
            label = readstr(m,name)
            self.names.append(label)
            path = (self.fmt % label).encode('ascii')
            check(len(path)<size,'path size')
            m.mem[dest:dest+len(path)+1] = path+b'\0'
            r[2] = len(path)

        def allocate(r):
            check(0 < r[4] < 0x1000,'string table extent')
            r[2] = ROWS

        def zero(r):
            addr,v,n = r[4:7]
            check(addr==ROWS and not v and n < 0x1000,'string array initialization')
            m.mem[addr:addr+n] = bytes(n)
            r[2] = addr

        def draw(r):
            check(r[4]==RASTER,'raster')
            args = [struct.unpack_from('<ii',m.mem,r[7])]
            if r[31]-8==0x8c1338:
                args.extend(struct.unpack_from('<ii',m.mem,p) for p in r[8:10])
                blend = r[10]
            else:
                blend = r[8]
            self.draws.append(dict(caller=hx(r[31]-8),handle=r[5],mode=r[6],blend=blend,
                                   opacity=real(m.f[12]),vectors=args))
            r[2] = 0

        m.hooks = {0x809140:format_icon,0x8e0ad8:allocate,0x130b70:zero,0x81d2c8:draw,0x81cbb0:draw}
        table = (ROOT/'extracted/DATA/TEXTURES.TXT').read_bytes()
        self.table_hash = hashlib.sha256(table).hexdigest()
        check(table[:2]==b'\xff\xfe' and len(table)<ROWS-TEXT,'UTF-16LE table')
        # Supply the buffer immediately after ProcessRawFile strips its BOM.
        m.mem[TEXT:TEXT+len(table)] = table[2:]+b'\0\0'
        m.store(UI+0x18,TEXT)
        check(m.run(0x8c0660,UI+0x10)==0,'text fixup')
        m.store(UI+0x48,RASTER)
        m.store(UI+0x50,DICT)
        m.store(PANEL+0x328,SCENE)
        m.store(SCENE+0x4b9c,DICT)
        m.store(SCENE+0x4ba0,RASTER)
        struct.pack_into('<4i',m.mem,DISPLAY+12,320,240,420,180)
        m.store(DISPLAY+0x28,bits(.75))
        struct.pack_into('<2i',m.mem,POINT,24,36)
        m.store(DICT+8,NODES)
        self.dictionary()

    def dictionary(self,kind=1):
        # Two entries using real keys and supplied positive handles.
        self.m.store(DICT+12,1)
        for i,t in enumerate(self.images,1):
            struct.pack_into('<5I',self.m.mem,NODES+28*i+8,0,2 if i==1 else 0,t.key,kind,40+i)

    def setup(self,prior=-1,visible=True):
        m = self.m
        m.store(PANEL+0x32c,prior)
        m.run(0xb0a5b8,registers={18:PANEL,3:-1},stop=0xb0a5ec)
        sp = STACK-0x500
        hidden = not visible and m.read(PANEL+0x32c)<0x80000000
        m.run(0xb0a87c,registers={16:sp+0x400,17:DISPLAY,18:PANEL,22:int(visible),
                                  29:sp,30:RASTER},stop=0xb0a954 if hidden else 0xb0a8e4,
              final_sp=sp)
        return m.read(PANEL+0x32c)

    def ui(self,index):
        return self.m.run(0x8c1410,UI,index,POINT)

    def material(self,draw):
        """Replay a captured call through its first material writes, before geometry."""
        m = self.m
        raster,material,slots = 0x30000,0x40000,0x41000
        small = draw['caller']==hx(0xb0a8dc)
        start,stop,size = ((0x81cbb0,0x81cc98,0xc0) if small else (0x81d2c8,0x81d3c8,0xf0))
        m.store(raster+0x45b8,material)
        m.store(raster+0x4bbc,slots)
        m.store(raster+0x4c4c,1)
        m.store(material+0x20,0)
        args = [raster,draw['handle'],draw['mode'],POINT]
        if not small:
            args.extend((POINT+8,POINT+16))
        hook = m.hooks.pop(start)
        try:
            m.run(start,*args,draw['blend'],stop=stop,final_sp=STACK-size,
                  floats={12:bits(draw['opacity'])})
        finally:
            m.hooks[start] = hook
        return tuple(m.read(material+i) for i in (0x30,0x3c,0x20))

    def addart(self):
        """Cross-check both format-1 neighbors through their CLIENT hash functions."""
        index = (ROOT/'assets/frontiers.sqlite').as_uri()+'?mode=ro'
        with closing(sqlite3.connect(index,uri=True)) as db:
            row = db.execute("select path,stored_size,stored_sha256 from archive where path=?",
                             (self.images[0].archive,)).fetchone()
        result = []
        calls = ((0x4a2b6c,0x511928,0x533f60),(0x414cc0,0x808538,0x525e88),
                 (0xb0a5d0,0x8bf038,0xb82b38))
        with open_archive(ROOT/'extracted',dict(path=row[0],size=row[1],sha256=row[2])) as (data,_):
            for obj,(pc,target,name) in zip(objects(data),calls,strict=True):
                check(self.m.read(pc)==0x0c000000 | (target>>2),'hash call')
                label = readstr(self.m,name)
                key = self.m.run(target,name)
                check(obj.kind==0x1000 and word(data,obj.payload)==key,'ADDART surface key')
                result.append((obj.offset,label,key))
        return result


def report():
    t = BlitTrace()
    check(t.setup()==41,'SETUP typed lookup')
    ids = [i for i in range(252) if t.m.read(TABLE+i*36+4)==36]
    check(ids==[247,248,249,250],'icon row references')
    for i in ids:
        check(t.ui(i)==0,'VIUI::Blit')
    check(len(t.draws)==5,'draw requests')
    check(t.names == ['dnas_64']+['loading_please_wait']*4,'icon names')
    refs = []
    for label,image in zip(t.names,t.images):
        path = t.fmt % label
        check(resource_hash(path)==image.key,'path key')
        refs.append(dict(name=label,path=path,key=hx(image.key),archive=image.archive,
                         offset=image.offset))
    return dict(scope='Controlled UI calls ending at VIRaster::Blit. Handles 41 and 42 supplied.',
                table_sha256=t.table_hash,resources=refs,ui_ids=ids,draws=t.draws,
                steps=t.m.steps,distinct_pcs=len(t.m.visited),scan=archive_refs(t.images))


if __name__ == '__main__':
    data = report()
    path = OUT/'material_pairing.json'
    raw = (json.dumps(data,indent=2)+'\n').encode()
    if '--write' in sys.argv and not path.exists():
        with path.open('xb') as out:
            out.write(raw)
    check(path.read_bytes()==raw,'material report changed')
    print(data['steps'],data['distinct_pcs'],data['scan'])
