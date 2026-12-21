"""Executable checks of frame tables in the disc-linked modules and client_main."""
import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.audit_link import BASES, segments, u32
from tools.frame_ee import signed, STACK
from tools.inventory_evidence import ROOTS
from tools.map_systems import Evidence, OUT, check, hx
from tools.mastery_edges import packet
from tools.mastery_pool import CLIENT, MASTERY, WINDOW, DATA
from tools.mastery_unwind import AbortBoundary, ExceptionTrace, HEAD, REGISTRY, frame_index
from tools.pose_oracle import PoseEE

TARGETS = (0x444c43,0x444c5b,*ROOTS)
INITIALIZERS = ((0x4568c0,0x4569d0),(0x47eef0,0x47efa8),(0x499be8,0x499cc0),
                (0x4a4100,0x4a4258),(0x4c55b8,0x4c5680),(0x511bd8,0x511f58),
                (0x511928,0x5119d0),(0x808538,0x8085a0))
INIT_WRITES = ((0x5230d8,0x523168),(0x541148,0x541168),(0x541130,0x541144),
               (0x522c30,0x52300c),(0x540ad8,0x540ae8),(0x51b920,0x51b930),
               (0x51b970,0x51b980))
VECTOR_BODY = ((0x816bd8,0x816cf0),(0x805b18,0x805d00),(0x80cb10,0x80cd10),
               (0x80c4f0,0x80c520),(0x872c10,0x872da8),(0x875cf0,0x876600))
# BOOT has null SNR initialization fields. Its startup wrapper jumps to
# the callback iterator after testing its own one-time flag.
LAUNCHER = 0x1162a8


def linked_images():
    images = segments((OUT/'Frontiers.elf').read_bytes())
    audit = json.loads((OUT/'link_audit.json').read_bytes())['matched_segments']
    check(set(images)==set(BASES.values()),'ELF segments')
    for name,base in BASES.items():
        check(sha256(images[base]).hexdigest()==audit[name]['sha256'],name+' segment')
    return images


@dataclass
class FrameTable:
    name: str
    base: int
    constructor: int
    destructor: int
    callbacks: list
    fini_cell: int
    fini_callbacks: list
    register: int
    head: int
    node: int
    table: int
    blocks: int
    spans: list

    @property
    def lookup(self):
        return self.register-0x5e0

    def expected(self,pc):
        return next((rec for a,b,rec in self.spans if a<=pc<b),0)


def parse(name,image):
    """Recover tables from the linked constructor and finalizer lists."""
    base = BASES[name]
    limit = base+len(image)
    def read(p):
        check(base<=p<=limit-4 and p%4==0,'module address')
        return u32(image,p-base)

    def pair(high,low):
        check(read(high)>>26==15,'lui')
        return ((read(high)&0xffff)<<16)+signed(read(low),16)

    init,fini = ((0x10b9f0,0x10b998) if name=='BOOT' else (read(base+24),read(base+28)))
    callback_table = pair(init,init+8)
    check(callback_table==pair(init+0x70,init+0x78),'initializer table')
    count = read(callback_table)
    check(count<32 and read(callback_table+4*(count+1))==0,'initializer list')
    callbacks = [read(callback_table+4*i) for i in range(count,0,-1)]
    fini_cell = pair(fini+4,fini+16)
    first = read(fini_cell)
    fini_count = read(first-4)
    check(fini_count<32 and read(first+fini_count*4)==0,'finalizer list')
    finalizers = [read(first+4*i) for i in range(fini_count)]
    if not callbacks:
        check(name=='UTIL' and not finalizers,'empty constructor list')
        return None
    ctor,dtor = callbacks[0],finalizers[-1]
    table = pair(ctor,ctor+8)
    node = pair(ctor+4,ctor+16)
    register = (read(ctor+12)&0x3ffffff)<<2
    head = pair(register,register+4)
    check(read(ctor+12)>>26==2 and read(register+8)==0xaca4000c and
          read(register+12)==0xaca20014 and read(register+36)==0xaca00010,'registration')
    check(pair(dtor,dtor+8)==table and read(dtor+4)==0x08000000|((register+0x58)>>2),
          'deregistration')
    check(pair(register-0x5dc,register-0x5d0)==head,'local lookup head')
    blocks = read(table-4)
    check(1<=blocks<=16 and read(table+blocks*4)==0,'frame blocks')
    spans = []
    for i in range(blocks):
        cie = read(table+4*i)
        check(read(cie+4)==0 and read(cie)>=8,'descriptor')
        p = cie
        while read(p):
            n = read(p)
            check(n>=4 and n%4==0 and p+n+4<limit,'descriptor size')
            if p!=cie:
                check(n>=12 and p+4-read(p+4)==cie,'common descriptor pointer')
                start = read(p+8)
                stop = start+read(p+12)
                check(base<=start<stop<=limit,'frame range')
                spans.append((start,stop,p))
            p += n+4
    spans.sort()
    check(all(a[1]<=b[0] for a,b in zip(spans,spans[1:])),'overlap')
    return FrameTable(name,base,init,fini,callbacks,fini_cell,finalizers,register,
                      head,node,table,blocks,spans)


def entries(images):
    return [m for n,b in BASES.items() if (m:=parse(n,images[b])) is not None]


def constant(value):
    return lambda r:r.__setitem__(2,value)


class Registry(ExceptionTrace):
    """Isolated guest registers and write ranges. No external process is executed."""
    def __init__(self,e,images,tables):
        super().__init__(e)
        m = self.m
        self.tables = tables
        self.vector_steps = 0
        self.icon = None
        self.written = Counter()
        self.callbacks = []
        self.protected = []
        self.vector_pcs = set()
        # UTIL's zero-length constructor table is checked statically. Its
        # synthetic base overlaps this interpreter's stack address range.
        for table in tables:
            base = table.base
            raw = images[base]
            end = base+len(raw)
            if len(m.mem)<end:
                m.mem.extend(bytes(end-len(m.mem)))
            m.code.append(range(base,end))
            m.mem[base:end] = raw
        for lo,hi in (*INITIALIZERS,(LAUNCHER,0x116330),(0x10baa0,0x10bac0),
                      *VECTOR_BODY,(0x805d00,0x805e00),(0x872da8,0x873360),
                      (0x80d8e8,0x80d928)):
            self.code(lo,hi)
        for table in tables:
            a,r = table.callbacks[0],table.register
            for lo,hi in ((table.destructor,table.constructor+0xb0),
                          (a,a+20),(r-0xe00,r+0x470),
                          (table.fini_callbacks[-1],table.fini_callbacks[-1]+12)):
                self.code(lo,hi)
            self.protected.extend([(table.head,table.head+4),(table.node,table.node+24),
                                   (table.fini_cell,table.fini_cell+4)])
            check(not m.read(table.head),'nonempty head')
            m.watch[table.constructor+0x8c] = lambda r:self.callbacks.append(r[2])
            m.watch[table.destructor+0x2c] = lambda r:self.callbacks.append(r[3])
            if table.name!='CLIENT':
                for pc in (*table.callbacks[1:],*table.fini_callbacks[:-1]):
                    m.hooks[pc] = constant(0)

        original = m.store

        def store(addr,value,n=4):
            for lo,hi in self.protected:
                if lo<=addr<=hi-n:
                    m.mem[addr:addr+n] = (value&((1<<(8*n))-1)).to_bytes(n,'little')
                    self.written[lo]+=1
                    return
            original(addr,value,n)

        m.store = store
        m.hooks.update({pc:constant(0) for pc in (0x1155d0,0x115e78,0x1160d8)})
        m.hooks.update({0x809140:self.format_path,0x872c10:self.constructor,0x130b70:self.clear})

    def code(self,lo,hi):
        m = self.m
        m.words.update((pc,m.read(pc)) for pc in range(lo,hi,4))

    def clear(self,r):
        p,v,n = r[4:7]
        check(not v and n<=65536,'memset')
        self.m.store(p,0,n)
        r[2] = p

    def format_path(self,r):
        def string(p):
            buf = self.m.mem
            return bytes(buf[p:buf.index(0,p,p+512)])
        dest,n,template,name = r[4:8]
        path = string(template)%string(name)
        check(0<len(path)<n==512 and path.endswith(b'backpack.tga'),'icon format')
        self.icon = path.decode('ascii')
        self.m.store(dest,int.from_bytes(path,'little'),len(path)+1)
        r[2]=len(path)

    def constructor(self,r):
        """Run this SUPPORT routine under the vector interpreter on the same globals."""
        m = self.m
        check(r[4]==0x522c30,'client object')
        v = PoseEE()
        v.read,v.store = m.read,m.store
        v.words = {pc:m.read(pc) for lo,hi in VECTOR_BODY for pc in range(lo,hi,4)}
        def service(pc,regs,floats):
            check(pc==0x130b70 and regs[4:7]==[0x522cec,0,724],'vector constructor memset')
            self.clear(regs)
        v.service = service
        r[2] = v.run(0x872c10,r[4])
        check(r[2]==r[4],'constructor result')
        self.vector_steps += v.steps
        self.vector_pcs.update(v.visited)

    def register(self):
        m = self.m
        for table in self.tables:
            self.callbacks.clear()
            if table.name=='CLIENT':
                self.protected.extend(INIT_WRITES)
            if table.name=='BOOT':
                check(m.read(0x10bab0)==0x08000000|(table.constructor>>2),'BOOT initialization')
                m.run(0x10baa0)
                m.run(0x10baa0)
                check(m.read(0x162ec0)==1,'BOOT guard')
            else:
                check(m.run(LAUNCHER,table.base,0)==0,'snDllLoaded status')
            if table.name=='CLIENT':
                del self.protected[-len(INIT_WRITES):]
            check(self.callbacks==table.callbacks,'callback order')
            check(m.read(table.head)==table.node and m.read(table.node+8)==table.table
                  and m.read(table.node+12)==table.table and not m.read(table.node+20),
                  'registration state')
        check(self.icon and all(self.written[p] for p,_ in INIT_WRITES),'global constructors')
        check(m.read(0x523fb0)==0 and m.read(0x523620)==0x516650,'initial handler cells')

    def query(self,table,pc):
        observed = self.m.run(table.lookup,pc)
        check(observed==table.expected(pc),f'{table.name} frame at {pc:x}')
        return observed

    def detach(self,table):
        m = self.m
        self.callbacks.clear()
        if table.name=='CLIENT':
            self.protected.extend(INIT_WRITES)
        m.run(table.destructor)
        if table.name=='CLIENT':
            del self.protected[-len(INIT_WRITES):]
        check(self.callbacks==table.fini_callbacks and not m.read(table.head),
              f'{table.name} destructor callbacks')
        check(m.run(table.lookup,table.spans[0][0])==0,'removed head')


def refs(images,tables):
    watch = set(ROOTS)
    for t in tables:
        watch.update(t.register+i for i in (-0x58,-0x30,0,0x28,0x58))
    watch.update((0x5175e8,0x518d48,0x523fb0,0x523620,REGISTRY))
    matches = {pc:[] for pc in watch}
    for name,base in BASES.items():
        image = images[base]
        h = 0x4e480 if name=='BOOT' else 0
        rel,n,sym,ns = struct.unpack_from('<4I',image,h+4)
        for i in range(n):
            site,info,add = struct.unpack_from('<3I',image,rel-base+i*12)
            index,kind=divmod(info,256)
            check(index<ns,'relocation index')
            target=(u32(image,sym-base+12*index+4)+add)&0xffffffff
            if target in matches:
                matches[target].append([name,kind,hx(site)])
        # Also check the final linked words for immediate jump encodings
        # and aligned addresses of the three isolated stream routines.
        for word, in struct.iter_unpack('<I',image[:len(image)//4*4]):
            check(word not in ROOTS and not (word>>26 in (2,3) and
                  (word&0x3ffffff)<<2 in ROOTS),'isolated stream edge')
    for pc in ROOTS:
        check(not matches[pc],'isolated stream relocation')
    for table in tables:
        for offset in (-0x58,-0x30,0,0x28,0x58):
            check(all(r[0]==table.name for r in matches[table.register+offset]),
                  'external registration reference')
    for pc,cell in ((0x5175e8,0x523620),(0x518d48,0x523fb0)):
        check(matches[pc]==[['CLIENT',2,hx(next(rec+8 for t in tables
                  for a,b,rec in t.spans if a==pc))]],'handler setter frame')
        check(all(name=='CLIENT' for name,_,_ in matches[cell]),'foreign handler reference')
    return {hx(t):v for t,v in sorted(matches.items())}


def lifecycle(e,images,tables):
    z = Registry(e,images,tables)
    m = z.m
    z.register()
    client = next(t for t in tables if t.name=='CLIENT')
    check(client.spans==frame_index(e) and client.head==REGISTRY,'CLIENT frame cross-check')
    rows = {}
    for t in tables:
        pcs = {p for a,b,_ in t.spans for p in (a,b-1,b)}
        pcs.update(i.spans[0][0] for i in tables)
        pcs.update(TARGETS)
        found = {pc:z.query(t,pc) for pc in sorted(pcs)}
        check(not any(found[pc] for pc in TARGETS),'unexpected frame')
        index = m.read(t.node+12)
        check(m.read(t.node+16)==len(t.spans) and z.live[index]==4*len(t.spans)
              and all(m.read(index+4*i)==rec for i,(_,_,rec) in enumerate(t.spans)),
              'sorted descriptor index')
        rows[t.name] = dict(head=hx(t.head),node=hx(t.node),table=hx(t.table),
            lookup=hx(t.lookup),registration=hx(t.register),blocks=t.blocks,
            descriptors=len(t.spans),index_bytes=z.live[index],queries=len(pcs),
            hits=sum(bool(v) for v in found.values()),constructor=hx(t.constructor),
            callbacks=list(map(hx,t.callbacks)),destructor=hx(t.destructor),
            finalizers=list(map(hx,t.fini_callbacks)))
    for t in reversed(tables):
        z.detach(t)
    check(not z.live and not any(m.read(t.head) for t in tables),'remaining registry')
    return dict(modules=rows,empty_constructor_list=['UTIL'],misses_all=list(map(hx,TARGETS)),
        client_icon=z.icon,client_cell_51b970=hx(m.read(0x51b970)),
        released_bytes=z.releases,live_after_fini=len(z.live),steps=m.steps,
        distinct_pcs=len(m.visited),vector_steps=z.vector_steps,vector_pcs=len(z.vector_pcs))


QUEUE, JOURNAL, OUTPUT = 0x80000,0x83000,0x84000
CALLER_BODY = ((0x512530,0x512678),(0x40e398,0x40e3a8),(0x413270,0x413c78),
               (0x413ce0,0x414158),(0x4a2328,0x4a2338),(0x41fcb0,0x420290),
               (0x503430,0x5035bc),(0x503ae0,0x503c28),(0x8047f8,0x804808),
               (0x8d29e0,0x8d2a10),(0x87e130,0x87e140),(0x8d17c8,0x8d17f0),
               (0x8d2cb0,0x8d2cf0),(0x8d45d8,0x8d4718),(0x8d4bc8,0x8d4be8),
               (0x8d7040,0x8d7520),(0x8da760,0x8dac20),(0x897d90,0x897d98))
# Selected direct calls. These include prior calls which have returned before
# the exception, so record the stack separately from this chronological list.
CALLS = (0x40e398,0x413270,0x41fcb0,0x413ce0,0x420290,0x8d45d8,0x41c448,
         0x4428c0,0x442dc8,0x444de8,0x444c10,0x515f08,0x8d7410)


def launcher(z,client,mastery,initialize,observe):
    """Run the launcher thunk and outer object constructor in an extra control."""
    m = z.m
    for lo,hi in ((0x1016b8,0x1016d8),(0x40ad18,0x40b480),(0x442518,0x4425a0),
                  (0x444738,0x4449b8),(0x406dd8,0x406de8),(0x800418,0x800488)):
        z.code(lo,hi)
    del m.hooks[0x40ad18],m.hooks[0x800418]
    skipped = set()
    for pc in range(0x40ad18,0x40b480,4):
        word = m.read(pc)
        if word>>26==3:
            target = (word&0x3ffffff)<<2
            if target not in (0x406dd8,0x442518,0x130b70):
                skipped.add(target)
                m.hooks[target] = constant(0)
    for pc in (0x512530,0x40ad18,0x442518,0x444738,0x444800,0x4448c8,0x444990,0x800418):
        m.watch[pc] = lambda r,pc=pc:observe(pc,r)
    # Poison fields checked before supplying the world-ready state. The rest
    # of the object is a zero fixture, including the skipped subobjects.
    for p,n in ((client,4),(client+0x5c,4),(client+0x7560,4),
                (mastery,8),(mastery+0x3e8,0x38)):
        m.mem[p:p+n] = b'\xcc'*n
    def ready(r):
        check(r[4]==client and (r[6],r[8])==(0x85008,0x85108),'launcher arguments')
        check(m.read(client)==0x526b40 and not m.read(client+0x5c) and
              not m.read(client+0x7560),'client defaults')
        check(m.read(mastery)==client and not m.read(mastery+4),'mastery owner')
        check([m.read(mastery+i) for i in range(0x3e8,0x420,4)]
              ==[0]*9+[0xffffffff]*3+[0]*2,'mastery list defaults')
        initialize(r)
        r[2] = 0
    m.hooks[0x40b500] = ready
    return sorted(skipped)


def caller(e,images,tables,ordinal=None,state=0,queued=True,boot=False):
    z = Registry(e,images,tables)
    m = z.m
    z.register()
    for lo,hi in CALLER_BODY:
        z.code(lo,hi)
    z.protected.append((0x8e4f04,0x8e4f0c))
    main = STACK-0x50380
    frame = main-0x210
    client = main+16
    mastery = client+(MASTERY-CLIENT)
    data = packet()
    m.mem[DATA:DATA+len(data)] = data
    m.store(QUEUE,m.read(0x90d770))
    # 008d1140, 008d11cc..008d11e4 set up the +80 list with link index 1.
    link = m.run(0x8d7510,1)
    check(link==12 and m.read(0x8d11d0)==0x24040001,'queue link')
    m.run(0x8da760,QUEUE+0x80,link,0,0)
    if queued:
        check(m.run(0x8d7040,OUTPUT,0,0,0,0,DATA,len(data),0xfb)==0,'message allocation')
        msg = m.read(OUTPUT)
        check(m.read(msg)==0x5353454d and m.mem[msg+0x48:msg+0x48+len(data)]==data,
              'message header and payload')
        m.run(0x8d2cb0,QUEUE,msg)
        check(m.read(QUEUE+0x80)==msg+link and m.read(QUEUE+0x88)==1,'message queued')
    else:
        msg = 0
    before = len(z.sizes)
    paths = []

    def construct(r):
        check(r[4]==client,'stack-resident client')
        if not boot:
            m.store(client,0x526b40)
            m.store(mastery,client)
        m.store(client+0x5c,state)
        m.store(client+0x7560,QUEUE)
        m.store(client+0x2bb78,0x88000)
        m.store(0x88000+0x50,1)
        m.store(mastery+4,WINDOW)
        m.store(WINDOW+0x18,client)
        m.store(mastery+0x418,37)
        struct.pack_into('<3I',m.mem,client+0x160,JOURNAL,JOURNAL,32)
        r[2] = client

    def strlen(r):
        p = r[4]
        r[2] = m.mem.index(0,p,p+128)-p

    def copy(r):
        dst,src,n = r[4:7]
        ranges = ((0x31f000,STACK),(JOURNAL,JOURNAL+32),(msg+0x48,msg+0x48+len(data)))
        check(0<n<=128 and all(any(a<=p<=b-n for a,b in ranges) for p in (dst,src)),
              'fixture memcpy')
        m.store(dst,m.read(src,n),n)
        r[2] = dst

    def signature(r):
        check(r[4:7]==[QUEUE,0x90d770,4],'queue signature')
        r[2] = int(m.read(r[4])!=m.read(r[5]))

    def observe(pc,r):
        site = r[31]-8
        check(m.read(site)==0x0c000000|(pc>>2),f'direct call {site:x} to {pc:x}')
        paths.append((pc,site,r[29],r[4]))

    m.hooks.update({pc:constant(0) for pc in (0x515cb0,0x8da4a8,0x40b500,0x800418,0x8bce28)})
    m.hooks.update({0x40ad18:construct,0x1338a8:strlen,0x1309bc:copy,0x130928:signature,
                    0x8bce48:constant(1),0x8d2898:constant(1)})
    for pc in CALLS:
        m.watch[pc] = lambda r,pc=pc:observe(pc,r)
    if boot:
        skipped = launcher(z,client,mastery,construct,observe)
    stop,sp = {1:(0x51262c,main),2:(0x413c48,frame)}.get(state,(0x4134a8,frame))
    if ordinal:
        z.malloc_null = before+ordinal
    try:
        if boot:
            m.run(0x1016b8,0x85000,registers={29:STACK+16},stop=stop,final_sp=sp)
        else:
            m.run(0x512530,0,0,stop=stop,final_sp=sp)
    except AbortBoundary:
        check(ordinal,'unexpected abort')
        stop = 0x12de58
    else:
        check(not ordinal,'expected abort')
    pcs = [pc for pc,*_ in paths]
    delivered = queued and state==0
    complete = delivered and not ordinal
    check((0x413270 in pcs)==(state!=1) and (0x420290 in pcs)==(state==0)
          and (0x41c448 in pcs)==delivered and (0x8d7410 in pcs)==complete,'frame path')
    check(m.read(QUEUE+0x88)==int(queued and not delivered),'post-frame queue count')
    if msg:
        check((msg in z.live)==(not complete) and
              m.read(msg)==(0x4c4c554e if complete else 0x5353454d),'release under abort')
    check(m.read(JOURNAL,9)==(0 if state==1 else 0xff),'journal mask 3')
    count,cap,base,marker = [m.read(mastery+k) for k in (0x400,0x404,0x408,0x418)]
    keys = [m.read(base+160*i+8) for i in range(count)]
    expected = (9,16) if complete else (0,0)
    if ordinal:
        expected = (0 if ordinal==1 else 1<<(ordinal-2),1<<(ordinal-1))
        record = m.read(HEAD)
        obj = m.read(record+8)
        check(z.live[record]==48 and z.live[obj]==4 and m.read(obj)==0x53ffc8,'bad_alloc')
        t = next(t for t in tables if t.name=='CLIENT')
        miss = TARGETS[int(ordinal>1)]
        check(len(z.lookup)==21 and all(t.expected(pc) for pc in z.lookup[:-1])
              and z.lookup[-1]==miss and not any(t.expected(miss) for t in tables),
              'first failing lookup')
        check(paths[-1]==(0x515f08,miss-7,frame-0xb70,160*cap),'allocation caller')
    else:
        check(not z.lookup and not m.read(HEAD),'exception without allocation failure')
    check((count,cap)==expected and keys==list(range(count)) and marker==(0 if complete else 37),
          'pool state')
    saved = {}
    if boot:
        check(m.read(STACK-16)==0x1016cc and 0x800478 in m.visited,'launcher return')
        saved[hx(STACK-16)] = hx(0x1016cc)
    if state==0:
        for slot,pc in ((frame+0x1f0,0x512618),(frame-0x80+0x70,0x4134a8)):
            check(m.read(slot)==pc,'saved return PC')
            saved[hx(slot)] = hx(pc)
    if ordinal:
        check({0x516660,0x516650}<=m.visited,'default termination path')
        for offset,pc in ((0x90,0x42044c),(0x9f0,0x41dc4c),(0xa30,0x4429b0),
                          (0xb20,0x442e50),(0xb50,0x444e28),(0xb80,miss+1)):
            slot = frame-offset
            check(m.read(slot)==pc and any(site+8==pc for _,site,*_ in paths),
                  'retained return PC in abort stack')
            saved[hx(slot)] = hx(pc)
    check(not any(pc in m.visited for pc in ROOTS),'isolated stream path')
    result = dict(null_growth=ordinal,client_5c=state,queued=queued,stop=hx(stop),client=hx(client),
        selected_calls=[dict(entry=hx(pc),jal=hx(site),sp=hx(sp),a0=hx(arg))
                        for pc,site,sp,arg in paths],
        saved_return_pcs=saved,lookups=list(map(hx,z.lookup)),allocations=z.sizes,
        releases=z.releases,queue_count=m.read(QUEUE+0x88),message_released=0x8d7410 in pcs,
        keys=keys,capacity=cap,marker=marker,steps=m.steps,distinct_pcs=len(m.visited))
    if boot:
        result['supplied_subconstructors'] = list(map(hx,skipped))
    return result


def handler_controls(e,images,tables):
    """Explicit setter experiments in a different machine from client_main."""
    z = Registry(e,images,tables)
    m = z.m
    z.register()
    z.protected.extend([(0x523fb0,0x523fb4),(0x523620,0x523624)])
    sentinel = 0x94000
    sites = []
    m.hooks[sentinel] = lambda r:sites.append(r[31]-8)
    check(m.run(0x518d48,sentinel)==0,'new handler predecessor')
    z.malloc_null = 1
    pointer = m.run(0x515f08,160)
    check(z.sizes==[160,160] and z.live[pointer]==160 and
          not z.lookup and not m.read(HEAD),'new-handler retry')
    check(m.run(0x518d48,0)==sentinel and not m.read(0x523fb0),'restore new handler')
    check(m.run(0x5175e8,sentinel)==0x516650,'terminate predecessor')
    m.run(0x516660)
    check(m.run(0x5175e8,0x516650)==sentinel and m.read(0x523620)==0x516650,
          'restore terminate')
    check(sites==[0x515e00,0x516670],'indirect handler calls')
    return dict(synthetic_callback_calls=list(map(hx,sites)),allocation_attempts=z.sizes,
                default_new=hx(m.read(0x523fb0)),default_terminate=hx(m.read(0x523620)))


def check_report(name,report,write):
    path = OUT/name
    raw = (json.dumps(report,indent=2)+'\n').encode()
    if write and not path.exists():
        with path.open('xb') as f:
            f.write(raw)
    check(path.read_bytes()==raw,f'{name} changed')


def verify(write=False):
    images = linked_images()
    tables = entries(images)
    e = Evidence()
    report = dict(scope='Static SNR references and controlled linked instructions. '
        'Separate private heaps. Supplied startup, client state and message data. '
        'No transport, live game, retail stack, host abort or server.',
        relocations=refs(images,tables),lifecycle=lifecycle(e,images,tables),
        handler_controls=handler_controls(e,images,tables),
        trials=[caller(e,images,tables,i) for i in (None,1,2,3,4,5)],
        controls=[caller(e,images,tables,**kw) for kw in
                  (dict(queued=False),dict(state=1),dict(state=2))])
    check_report('registry_audit.json',report,write)
    launch = []
    for baseline in report['trials']:
        trial = caller(e,images,tables,baseline['null_growth'],boot=True)
        for key in ('stop','client','lookups','allocations','releases','queue_count',
                    'message_released','keys','capacity','marker'):
            check(baseline[key]==trial[key],f'launcher mismatch at {key}')
        calls = baseline['selected_calls']
        check(trial['selected_calls'][-len(calls):]==calls,'launcher recipient chain')
        check(all(trial['saved_return_pcs'][addr]==pc
                  for addr,pc in baseline['saved_return_pcs'].items()),'launcher saved PCs')
        launch.append(trial)
    check_report('registry_audit_launcher.json',dict(
        scope='Controlled BOOT thunk, CLIENT outer constructor and mastery constructor. '
              'Unrelated subconstructors and world-ready initialization supplied.',
        trials=launch),write)
    report['launcher_trials'] = launch
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='create absent report')
    report = verify(parser.parse_args().write)
    groups = list(report['lifecycle']['modules'].values())
    print(len(groups),'heads,',sum(r['descriptors'] for r in groups),'records,',
          sum(r['queries'] for r in groups),'probes,',
          len(report['trials'])+len(report['controls']),'client_main fixtures,',
          len(report['launcher_trials']),'launcher fixtures')
