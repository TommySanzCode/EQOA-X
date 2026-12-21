"""Execute SETUP window installation and render dispatch against controlled status/input."""
from contextlib import closing
import hashlib
import json
import sqlite3
import struct
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.asset_formats import open_archive
from tools.frame_ee import ROUTINES, STACK, UI_FOCUS
from tools.material_pairing import (BlitTrace, DICT, NODES, UI, bits, readstr,
                                    resource_hash)
from tools.map_systems import Evidence, OUT, ROOT, check, hx, word

OWNER = 0x80000
WINDOW = OWNER + 0x1e150
SCENE = OWNER + 0x6230
MANAGER = OWNER + 0xaf74
SP = STACK - 0x102b0


def splash(name,key):
    uri = (ROOT/'assets/frontiers.sqlite').as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        sql = """select a.path,a.stored_size,a.stored_sha256,a.logical_sha256,m.pos
                 from mip m join archive a on a.id=m.id
                 where m.resource_id=? and m.level=0"""
        (path,size,digest,logical,pos), = db.execute(sql,(key,))
    with open_archive(ROOT/'extracted',dict(path=path,size=size,sha256=digest)) as (data,_):
        check(hashlib.sha256(data).hexdigest()==logical,'logical archive')
        check(word(data,pos)==0x1000 and word(data,pos+12)==key,'surface key')
        width,height,fmt = struct.unpack_from('<3I',data,pos+16)
    return dict(name=name,key=hx(key),archive=path,pos=pos,width=width,height=height,format=fmt)


class Setup:
    """Execute the real dispatch. The fixture supplies objects and status words in RAM."""
    def __init__(self):
        t = self.t = BlitTrace()
        m = self.m = t.m
        e = Evidence()
        support = [a for a in ROUTINES if 0x8c7b18 <= a < 0x8c8ca0]
        support += [0x8c4b78, 0x8c4c00, 0x8c3bc8, 0x8c3be8, 0x8c1378]
        m.words.update({pc:e.read(pc) for a in support for pc in e.body(a)})
        for lo, hi in ((0xb00ddc,0xb00dec), (0xb01334,0xb01348),
                       (0xb01b78,0xb01dd8), (0xb01eb8,0xb01f00),
                       (0xb01f28,0xb020b8), (0xb06718,0xb069b8),
                       (0xb0a420,0xb0a474), (0xb0a4f0,0xb0a544),
                       (0xb0a578,0xb0ae90), (0xb0ead8,0xb0eb80)):
            m.words.update({pc:m.read(pc) for pc in range(lo,hi,4)})
        struct.pack_into('<I',m.mem,0x8ffaf0,UI)
        # One additional linked global cleared by the SETUP prologue.
        store = m.store
        def store_setup(addr,value,n=4):
            if addr==0xb93260 and n==8 and value==0:
                struct.pack_into('<Q',m.mem,addr,value)
            else:
                store(addr,value,n)
        m.store = store_setup
        m.store(UI_FOCUS,0)
        m.store(SCENE+0x4b9c,DICT)
        m.store(SCENE+0x4ba0,OWNER+0x10)
        m.store(UI+0x48,OWNER+0x10)
        self.frames = []
        self.splashes = []
        keys = [(img.key,41+i) for i,img in enumerate(t.images)]
        for i,addr in enumerate((0xb82ba8,0xb82bb8)):
            name = readstr(m,addr)
            key = m.run(0x808538,addr)
            check(key==resource_hash(name),'splash key')
            keys.append((key,43+i))
            self.splashes.append(splash(name,key))
        for i,(key,handle) in enumerate(sorted(keys),1):
            struct.pack_into('<5I',m.mem,NODES+28*i+8,0,i+1 if i<len(keys) else 0,key,1,handle)
            if handle==41:
                self.icon_type = NODES+28*i+20

        def ret(value=0):
            return lambda r:r.__setitem__(2,value)

        def clear(r):
            check(r[4] in (SP,WINDOW+0x4b0) and r[5:7]==[0,16],'status clear')
            m.store(r[4],0,16)
            r[2] = r[4]

        def frame(r):
            check(r[4]==OWNER,'owner')
            self.frames.append(dict(status=list(struct.unpack_from('<4I',m.mem,WINDOW+0x4b0)),
                                    draws=[],strings=[]))

        def endpoint(label):
            def call(r):
                check(r[4]==OWNER+0x10,'2D endpoint')
                self.frames[-1].setdefault('order',[]).append(label)
                r[2] = 0
            return call

        def draw(r):
            check(r[4]==OWNER+0x10,'setup raster')
            self.frames[-1]['order'].append(r[5])
            self.frames[-1]['draws'].append(dict(pc=hx(r[31]-8),handle=r[5],mode=r[6],
                blend=r[8],alpha=hx(m.f[12]),xy=list(struct.unpack_from('<ii',m.mem,r[7]))))
            r[2] = 0

        def panel(r):
            check(r[4]==WINDOW+0x330,'status panel')
            self.frames[-1]['order'].append('panel')
            self.frames[-1]['panel'] = list(struct.unpack_from('<4i',m.mem,r[4]+12))
            self.frames[-1]['flag'] = m.read(WINDOW+0x4c0)
            m.store(r[4]+0x28,bits(1.0))
            r[2] = 0

        def string(r):
            if self.frames:
                self.frames[-1]['strings'].append(r[5])
            r[2] = 0x73000

        def background(r):
            # Stop before the footer and text formatting. Restore the caller's FPRs.
            saved = m.f
            del m.hooks[0xb0ac58]
            try:
                m.run(0xb0ac58,r[4],registers={29:r[29]},stop=0xb0ad24,final_sp=r[29]-0x2d0)
            finally:
                m.hooks[0xb0ac58] = background
                m.f = saved
            r[2] = 0

        m.watch[0xb01eb8] = frame
        for pc in (0x838af8,0x81c420,0x8047f8,0x87e130,0x838cb0,0x8bdf08,0x8b6d48,
                   0x87ea08,0xb01dd8,0x8c79f0,0x8c6da8,0x8c6e40,0x8c4e78,
                   0x8c5ec0,0x8c5748):
            m.hooks[pc] = ret()
        for pc in (0x809470,0x809798,0x809710,0x809668,0xb0ae90):
            m.hooks[pc] = ret(0x73000)
        m.hooks.update({0x130b70:clear,0x8e0ad8:ret(0x74000),0x8be918:ret(20),
                        0x8c5ee8:ret(2),0x8c4f38:panel,0x8c0408:string,
                        0x81cbb0:draw,0xb0ac58:background,
                        0x81f078:endpoint("begin"),0x81f150:endpoint("end")})
        m.run(0xb00ddc,registers={16:OWNER},stop=0xb00dec)
        m.run(0xb01334,registers={18:OWNER,19:SCENE},stop=0xb01348)
        check(m.read(WINDOW+0x20)==0xb82c60 and readstr(m,0xb82ca0)=='9VIWndDnas','vtable')
        check(m.read(WINDOW+0x328)==SCENE and m.read(WINDOW+0x32c)==0xffffffff,'init')
        check(m.read(WINDOW+0x4c8+0x14)==WINDOW and not m.read(WINDOW+0x4c8+0x1c),'child')

    def begin(self):
        self.m.run(0xb01f28,OWNER,stop=0xb0203c,final_sp=SP)
        check(self.m.read(MANAGER+0x24)==WINDOW==self.m.read(UI_FOCUS),'focus')

    def update(self,status):
        struct.pack_into('<4I',self.m.mem,SP,*status)
        self.m.run(0xb02058,registers={16:WINDOW,19:OWNER,29:SP},stop=0xb020a8,final_sp=SP)
        return self.frames[-1]


def scan():
    """Literal ID screen at direct jumps. This deliberately omits indirect/data flow."""
    image = (OUT/'Frontiers.elf').read_bytes()
    stride,count = struct.unpack_from('<HH',image,42)
    headers = [struct.unpack_from('<5I',image,word(image,28)+i*stride) for i in range(count)]
    segments = [(base,image[pos:pos+n]) for kind,pos,base,_,n in headers if kind==1 and n]
    result = {}
    for target in (0x8c1410,0x8c1500,0x8c1618,0x8c1728,0x8c4b48):
        reg = 4 if target==0x8c4b48 else 5
        seen, hits = 0,[]
        for base,data in segments:
            for op in (2,3):
                pattern = struct.pack('<I',(op<<26)|(target>>2))
                site = data.find(pattern)
                while site!=-1:
                    if (base+site)%4==0:
                        seen += 1
                        for delta in range(-12,2):
                            pc = site+delta*4
                            if 0<=pc<=len(data)-4:
                                w = word(data,pc)
                                if w>>16 in (0x2400|reg,0x3400|reg,0x6400|reg) and 247<=w&65535<=250:
                                    hits.append([hx(base+site),hx(base+pc),w&65535])
                    site = data.find(pattern,site+1)
        result[hx(target)] = dict(sites=seen,candidates=hits)
    return dict(segments=len(segments),targets=result)


def report():
    setup = Setup()
    setup.begin()
    m = setup.m
    warmup = setup.frames[0]
    check(len(setup.frames)==20 and all(f==warmup for f in setup.frames),'initial draws')
    check(warmup['order']==['begin',43,44,'panel',41,'end'],'draw order')
    check({0xb01da4,0xb06978,0x8c7ce8,0xb0a578,0xb0a8dc} <= m.visited,'dispatch chain')
    check(0xb0203c not in m.visited,'external call boundary')
    rows = []
    probes = [(i,0,0,0) for i in (0,1,5,6,7,8,9,10)]
    probes += [(0,1,0,0),(0,0,1,1)]
    probes += [(p,0,s,0) for p in (2,3,4) for s in range(10)]
    for probe in probes:
        frame = setup.update(probe)
        check(frame['status']==list(probe),'16-byte status transfer')
        check(frame['draws']==warmup['draws'][:len(frame['draws'])],'blit consistency')
        rows.append([*probe,frame['flag'],frame['panel'][3],int(41 in frame['order']),frame['strings']])
    check(setup.t.names==['dnas_64'] and m.read(WINDOW+0x32c)==41,'cached icon')
    # Negative controls with the same dispatch and visible status.
    m.store(WINDOW+0x32c,-1)
    m.store(setup.icon_type,2)
    wrong = setup.update((0,0,0,0))
    m.store(setup.icon_type,1)
    m.store(WINDOW+0x1c,0)
    hidden = setup.update((0,0,0,0))
    check([d['handle'] for d in wrong['draws']]==[43,44] and not hidden['draws'],'controls')
    check(setup.t.names==['dnas_64','dnas_64'],'hidden suppresses lookup')
    return dict(scope='Linked SETUP dispatch with supplied services, font metrics, opacity and handles.',
                frontiers_sha256=hashlib.sha256((OUT/'Frontiers.elf').read_bytes()).hexdigest(),
                backgrounds=setup.splashes,initial_count=20,initial=warmup,
                columns=['+4b0','+4b4','+4b8','+4bc','+4c0','height','icon','text_ids'],
                updates=rows,wrong_type_order=wrong['order'],hidden_draws=hidden['draws'],
                steps=m.steps,distinct_pcs=len(m.visited),literal_scan=scan())


def encode(data):
    return (json.dumps(data,indent=2)+'\n').encode()


if __name__ == '__main__':
    data = report()
    path = OUT/'material_schedule.json'
    raw = encode(data)
    if '--write' in sys.argv and not path.exists():
        with path.open('xb') as out:
            out.write(raw)
    check(path.read_bytes()==raw,'material schedule report changed')
    print(data['steps'],data['distinct_pcs'],len(data['updates']),data['literal_scan'])
