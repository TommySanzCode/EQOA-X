"""Replay the SNR1 registration callback and the mastery allocation failure chain."""
import argparse
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.audit_link import segments
from tools.frame_ee import STACK
from tools.inventory_evidence import ROOTS
from tools.map_systems import OUT, Evidence, check, hx
from tools.mastery_pool import CLIENT, MASTERY, DATA
from tools.mastery_unwind import AbortBoundary, ExceptionTrace, HEAD, REGISTRY, frame_index


def extra_offsets(images):
    """Look for relative offsets to the three entries. No target is inferred from a constant."""
    hits=[]
    for base,image in images.items():
        for pc in ROOTS:
            for shift in (0,2):
                needle=struct.pack('<I',(pc-0x400000)>>shift)
                pos=image.find(needle)
                while pos!=-1:
                    hits.append(dict(address=hx(base+pos),target=hx(pc),shift=shift))
                    pos=image.find(needle,pos+1)
        for i,(v,) in enumerate(struct.iter_unpack('<I',image[:len(image)//4*4])):
            field=base+4*i
            target=(v+field)&0xffffffff
            if target in ROOTS:
                hits.append(dict(address=hx(field),relative=hx(target)))
    return hits


def packet():
    """Offline world selector 1402, case 8, nine fixture rows."""
    return struct.pack('<HBii',0x1402,8,7,9)+b''.join(
        bytes((2,0,2,i*2,2,12,2))+struct.pack('<iH',1,65+i) for i in range(9))


def callback_references(e,spans):
    """Separate relocated frame starts from executable references to handler setters."""
    setters=(0x518d48,0x5175e8)
    for pc,cell in zip(setters,(0x523fb0,0x523620)):
        check([e.read(pc+i) for i in (0,4,8,12)]==
              [0x3c030052,0x8c620000|(cell&0xffff),0x03e00008,0xac640000|(cell&0xffff)],
              'callback swap')
        check(list(e.refs[pc])==[entry+8 for lo,hi,entry in spans if lo==pc],
              'new setter reference')
    destinations=(*setters,0x5188b0,0x5188d8,0x518908,0x518930)
    edges={a:[] for a in destinations}
    for site,patch in e.reloc.items():
        if patch['type']==4:
            target=(e.read(site)&0x3ffffff)<<2
            if target in edges:
                edges[target].append(site)
    return {k:sorted(v) for k,v in edges.items()}


class Registered(ExceptionTrace):
    def __init__(self,e,images):
        super().__init__(e)
        m=self.m
        boot=images[0x100000]
        m.words.update({pc:struct.unpack_from('<I',boot,pc-0x100000)[0]
                        for pc in range(0x1162a8,0x116330,4)})
        m.words.update({pc:e.read(pc) for lo,hi in ((0x513480,0x513530),(0x519b74,0x519b88))
                        for pc in range(lo,hi,4)})
        write=m.store
        def registry_store(addr,value,n=4):
            if REGISTRY<=addr<=0x5413b0-n:
                m.mem[addr:addr+n]=(value&((1<<(8*n))-1)).to_bytes(n,'little')
            else:
                write(addr,value,n)
        m.store=registry_store

        # Supply successful module checks/registration around the actual callback.
        def result(value):
            return lambda r:r.__setitem__(2,value)

        for pc in (0x1155d0,0x115e78,0x1160d8):
            m.hooks[pc]=result(0)
        check(e.read(0x400018)==0x513480 and e.read(0x524558)==7,'module constructor table')
        order=[e.read(0x524558+4*i) for i in range(7,0,-1)]
        self.callbacks=[]
        m.watch[0x51350c]=lambda r:self.callbacks.append(r[2])
        for pc in order[1:]:
            m.hooks[pc]=result(0)
        m.run(0x1162a8,0x400000,0)
        check(self.callbacks==order and order[0]==0x519b74 and
              m.read(REGISTRY)==0x541398 and m.read(0x5413a0)==m.read(0x5413a4)==0x524590
              and m.read(0x5413ac)==0,'registration callback')
        check(0x519b80 in m.visited and 0x519b84 in m.visited,'jump and delay slot')

        def strlen(r):
            ptr=r[4]
            r[2]=m.mem.index(0,ptr,ptr+128)-ptr

        packet_copy=m.hooks[0x1309bc]
        def copy(r):
            dst,src,size=r[4:7]
            if r[31]!=0x516e14:
                return packet_copy(r)
            check(size==16 and all(STACK-0x4000<=p<=STACK-size for p in (src,dst)),
                  'unwind stack copy')
            m.store(dst,m.read(src,size),size)
            r[2]=dst

        self.events=[]
        for pc in (0x517668,0x5178b0,0x5177e8,0x516660,0x516650):
            m.watch[pc]=lambda r,pc=pc:self.events.append((hx(pc),hx(r[31]-8)))
        data=packet()
        m.mem[DATA:DATA+len(data)]=data
        m.store(CLIENT+0x7560,0x80000)
        m.store(MASTERY+0x418,37)
        pending=iter((0x80200,0))
        self.retired=[]
        m.hooks.update({0x1338a8:strlen,0x1309bc:copy,
                        0x8d45d8:lambda r:r.__setitem__(2,next(pending)),
                        0x8d74d8:result(0),0x8d7430:result(0xfb),0x8d7438:result(DATA),
                        0x8d7440:result(len(data)),0x8d7410:lambda r:self.retired.append(r[31]-8)})

    def trial(self,ordinal,spans):
        m=self.m
        self.malloc_null=ordinal
        aborted=False
        try:
            m.run(0x420290,CLIENT)
        except AbortBoundary:
            aborted=True
        check(aborted==bool(ordinal),'unexpected termination path')
        check({0x41dc44,0x4428c0,0x444c10,0x515f08}<=m.visited,'world to allocation path')
        cap,keys=self.rows()
        pending=m.read(MASTERY+0x418)
        if ordinal:
            expected=[pc for _,_,pc in spans]
            base=m.read(0x5413a4)
            check(m.read(0x5413a8)==len(expected)==127 and
                  [m.read(base+i*4) for i in range(len(expected))]==expected,'sorted registry')
            last=0x444c43 if ordinal==1 else 0x444c5b
            check(self.lookup[-1]==last and not any(a<=last<b for a,b,_ in spans),'missing frame')
            check(all(any(a<=pc<b for a,b,_ in spans) for pc in self.lookup[:-1]),'prior lookups')
            check(self.sizes[-4:]==[4,48,508,508] and self.releases[-1:]==[508],'exception allocation')
            record=m.read(HEAD)
            check(self.live[record]==48 and self.live[m.read(record+8)]==4 and
                  m.read(record+32,8)==0 and m.read(record+20)==0,'exception retained')
            check(pending==37 and not self.retired and 0x5186c8 in m.visited,'termination state')
            check((cap,keys)==(1<<(ordinal-1),list(range(0 if ordinal==1 else 1<<(ordinal-2)))),
                  'pre-growth rows')
        else:
            check(not self.lookup and not pending and self.retired==[0x42047c] and
                  (cap,keys)==(16,list(range(9))),'normal completion')
        return dict(failed_ordinal=ordinal,abort_boundary=aborted,rows=keys,capacity=cap,
                    pending=pending,steps=m.steps,allocations=self.sizes,frees=self.releases,
                    lookup=[hx(x) for x in self.lookup],events=self.events)


def verify(write=False):
    e=Evidence()
    images=segments((OUT/'Frontiers.elf').read_bytes())
    spans=frame_index(e)
    trials=[]
    visited=set()
    for ordinal in (None,1,2,3,4,5):
        t=Registered(e,images)
        trials.append(t.trial(ordinal,spans))
        visited.update(t.m.visited)
    check(not visited.intersection(ROOTS),'unexpected isolated stream execution')
    report=dict(constructors=[hx(p) for p in t.callbacks],frames=len(spans),trials=trials,
                steps=sum(t['steps'] for t in trials),unique_words=len(visited),
                segments=len(images),offset_candidates=extra_offsets(images),
                scope='Linked image. One CLIENT frame registration, synthetic queue, supplied heap, '
                      'other constructors skipped. No retail caller inference.')
    path=OUT/'mastery_edges.json'
    raw=(json.dumps(report,indent=2)+'\n').encode()
    if write and not path.exists():
        with path.open('xb') as f:
            f.write(raw)
    check(path.read_bytes()==raw,'mastery registration report changed')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='create absent report')
    report=verify(parser.parse_args().write)
    print(report['steps'],'steps,',report['frames'],'frames,',report['unique_words'],'addresses')
