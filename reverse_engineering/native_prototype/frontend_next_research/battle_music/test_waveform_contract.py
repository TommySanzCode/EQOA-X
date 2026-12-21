"""Original MIPS register/worker traces; no PCM implementation or hardware run."""
import itertools,json,struct
from pathlib import Path
from test_controller import VM,MASK,signed,sha
HERE=Path(__file__).resolve().parent;SOURCE=HERE/'waveform_source';ROOT=HERE.parents[2]
class IOP(VM):
    def __init__(self,a,p):super().__init__(a,p);self.writes=[];self.lo=self.hi=0
    def load(self,a,n):return super().load(a&0xffffffff,n)
    def store(self,a,n,v):
        a&=0xffffffff
        if 0xbf900000<=a<0xbf900800:self.writes.append((a,n,v&((1<<(8*n))-1)))
        super().store(a,n,v)
    def plain(self,w):
        op,rs,rt,rd,fn=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,w&63
        if op==0 and fn in(0x18,0x19):
            self.steps+=1
            value=(signed(self.r[rs],32)*signed(self.r[rt],32))if fn==0x18 else(self.r[rs]&0xffffffff)*(self.r[rt]&0xffffffff)
            self.lo=signed(value,32)&MASK;self.hi=signed(value>>32,32)&MASK
        elif op==0 and fn in(0x10,0x12):self.steps+=1;self.r[rd]=self.hi if fn==0x10 else self.lo
        elif op==0 and fn in(4,0x24,0x27):
            self.steps+=1
            v=(self.r[rt]<<(self.r[rs]&31))if fn==4 else (self.r[rs]&self.r[rt])if fn==0x24 else ~(self.r[rs]|self.r[rt])
            self.r[rd]=signed(v,32)&MASK;self.r[0]=0
        else:super().plain(w)
class Yield(Exception):pass
def programs():
    proof=json.loads((SOURCE/'evidence.json').read_text());ps={'libsd':{},'snddrv':{}};static=[]
    for r in proof['functions']:
        p=SOURCE/(r['stem']+'.bin');assert sha(p)==r['sha256'];raw=p.read_bytes()
        ps[r['module']].update(zip(range(r['address'],r['address']+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
    for r in proof['libsd_static']:
        p=SOURCE/(r['stem']+'.bin');assert sha(p)==r['sha256'];static.append((r['address'],p.read_bytes()))
    return proof,ps,static
def lib_machine(a,ps,static):
    m=IOP(a,ps)
    for base,raw in static:
        for i,n in enumerate(raw):m.store(base+i,1,n)
    def api(t):
        if t==0x2130:m.events.append(('delay',m.r[4]))
        elif t==0x4744:m.store(m.r[4],4,0x55)
        elif t==0x474c:assert m.r[4]==0x55
        else:raise AssertionError(hex(t))
        m.r[2]=0
    m.api=api;return m
def lib_tests(ps,static):
    steps=cases=0
    m=lib_machine(0x4014,ps,static);m.run();steps+=m.steps;cases+=1
    for core,voice in itertools.product(range(2),range(24)):
        base=0xbf900000+core*0x400+voice*16
        assert [m.load(base+i,2)for i in(0,2,4,6,8)]==[0,0,0x3fff,0,0]
        assert all(sum(a==base+i and n==2 and v==0 for a,n,v in m.writes)==1 for i in(6,8))
    assert m.events==[('delay',3),('delay',3)]
    for mode in(0,1):
        m=lib_machine(0x1648,ps,static);m.r[4]=mode;m.run();steps+=m.steps;cases+=1
        assert m.load(0xbf90019a,2)==(0xc000 if mode==0 else 0xc080)
        assert m.load(0xbf90059a,2)==(0xc001 if mode==0 else 0xc081)
        for core in range(2):
            base=0xbf900000+core*0x400
            for off in(0x188,0x18c,0x190,0x194):assert m.load(base+off,4)==0xffffff
        assert(m.load(0xbf900198,2),m.load(0xbf900598,2))==(0xff0,0xffc)
        assert[m.load(0xbf900000+i,2)for i in(0x768,0x76a,0x790,0x792,0x76c,0x76e,0x794,0x796)]==[0,0,0x7fff,0x7fff,0,0,0,0]
    # SetCoreAttr(5,0) modifies core1 IRQ bit6 only, preserving mute/master.
    for attr in(0,1,0x40,0x41,0xc001,0xc041,0xffff):
        m=lib_machine(0x3cbc,ps,static);m.r[4]=5;m.r[5]=0;m.store(0xbf90059a,2,attr);m.writes=[];m.run();steps+=m.steps;cases+=1
        assert m.writes==[(0xbf90059a,2,attr&~0x40)]
    for selector,register,value in[(0x1601,0xbf9005a4,0xc00000),(0x1501,0xbf9005a0,0xc00000)]:
        m=lib_machine(0x372c,ps,static);m.r[4]=selector;m.r[5]=value;m.run();steps+=m.steps;cases+=1
        assert m.writes==[(register,2,0),(register+2,2,0xc0)]
    return cases,steps
def worker(ps,state=7,half=0,nax=0x60000,dma=1,read=0,gain=0x3fff,stop=0,fd=0):
    # External API results are fixtures. The original worker executes exactly
    # one main wake iteration, stopping at the following WaitVblankEnd call.
    p={a:w for a,w in ps.items()if 0x614<=a<0xbb0}
    m=IOP(0x614,p);m.r[28]=0x191f0
    for a,v in [(0x11208,0x2d),(0x1120c,0x2f),(0x11220,state),(0x11224,half),(0x1122c,stop),(0x11250,0x50000),(0x11254,0x70000),(0x11258,fd),(0x11260,gain)]:m.store(a,4,v)
    calls=[];wakes=0
    def api(t):
        nonlocal wakes
        if t==0x8e9c:
            wakes+=1
            if wakes>1:raise Yield()
            calls.append(('vblank_end',));m.r[2]=0
        elif t==0xe34:calls.append(('dma_poll',));m.r[2]=dma&MASK
        elif t==0x8ee8:assert m.r[4]==0x226d;calls.append(('nax',m.r[4]));m.r[2]=nax
        elif t==0xbb0:calls.append(('read',m.r[4]));m.r[2]=read&MASK
        elif t==0xc90:calls.append(('transfer',m.r[4]));m.r[2]=0
        elif t==0x8ef0:calls.append(('attr',m.r[4],m.r[5]));m.r[2]=0
        elif t==0x8ed8:calls.append(('switch',m.r[4],m.r[5]));m.r[2]=0
        elif t==0x1528:calls.append(('close',signed(m.r[4],32)));m.r[2]=0
        elif t==0x8ee0:calls.append(('address',m.r[4],m.r[5]));m.r[2]=0
        elif t==0x8ec8:calls.append(('param',m.r[4],m.r[5]));m.r[2]=0
        else:raise AssertionError(hex(t))
    m.api=api
    try:m.run()
    except Yield:pass
    return m,calls
def worker_tests(ps):
    cases=steps=0
    for state,half,nax,dma,read,stop,fd in itertools.product((3,6,7),(0,1),(0x50000,0x5fffe,0x60000,0x6fffe),(0,1),(0,-1),(0,1),(0,-1)):
        m,c=worker(ps,state,half,nax,dma,read,stop=stop,fd=fd);cases+=1;steps+=m.steps
        if stop or fd==-1 or state==6:
            assert c==[('vblank_end',)]
            if stop:assert m.load(0x11220,4)==6 and m.load(0x1122c,4)==0
        elif state==7:
            prefix=[('vblank_end',),('dma_poll',)]
            if dma:prefix.append(('nax',0x226d))
            crossed=dma and((half==0 and nax>=0x60000)or(half==1 and nax<0x60000))
            if crossed:
                prefix.append(('read',half));assert m.load(0x11224,4)==1-half
                if read<0:
                    prefix +=[('attr',5,0),('switch',0x1601,0xc00000),('close',0)]
                    assert m.load(0x11220,4)==6 and m.load(0x11258,4)==0xffffffff
                else:prefix.append(('transfer',half));assert m.load(0x11220,4)==7
            assert c==prefix,(state,half,nax,dma,read,stop,fd,c,prefix)
        elif read<0:assert c==[('vblank_end',),('read',0),('close',0)]and m.load(0x11220,4)==6
        elif not dma:assert c==[('vblank_end',),('read',0),('read',1),('transfer',0),('dma_poll',)]
        else:
            assert c==[('vblank_end',),('read',0),('read',1),('transfer',0),('dma_poll',),('transfer',1),('dma_poll',),
                ('address',0x206d,0x50000),('address',0x206f,0x70000),('param',0x22d,0xeb3),('param',0x22f,0xeb3),
                ('param',0x2d,0x3fff),('param',0x12d,0),('param',0x2f,0),('param',0x12f,0x3fff),('switch',0x1501,0xc00000)],c
            assert m.load(0x11220,4)==7
    # A whole-file control trace: the next refill is requested as soon as NAX
    # enters the last queued chunk. EOF then keys off that still-current chunk.
    eof=[]
    inventory=HERE/'assets/inventory.json'
    assert sha(inventory)=='dff922779838ace579e258a726526a0492645e1a3453501ca80eb7d93c4b683c'
    lengths={k:v['stereo_read_units']for k,v in json.loads(inventory.read_text())['files'].items()}
    for chunks in sorted({2,3,4,64,*lengths.values()}):
        half=0;next_chunk=2;entered=0
        while True:
            entered+=1;nax=0x60000 if half==0 else 0x50000
            m,c=worker(ps,half=half,nax=nax,read=0 if next_chunk<chunks else -1);steps+=m.steps;cases+=1
            if next_chunk==chunks:
                assert ('switch',0x1601,0xc00000)in c and entered==chunks-1
                eof.append(dict(chunks=chunks,original_files=[k for k,n in lengths.items()if n==chunks],last_entered_zero_based=entered,consumed_chunks=entered,unconsumed_current_chunk=1));break
            half=1-half;next_chunk+=1
    # Command14 waits for worker acknowledgment before disabling IRQ/KOFF/close.
    for fd in(-1,0,7):
        p={a:w for a,w in ps.items()if 0x408<=a<0x4e0};m=IOP(0x408,p);m.store(0x11258,4,fd);calls=[]
        def api(t):
            if t==0x8e9c:assert m.load(0x11220,4)==6 and m.load(0x1122c,4)==1;calls.append(('wait',));m.store(0x1122c,4,0)
            elif t==0x8ef0:calls.append(('attr',m.r[4],m.r[5]))
            elif t==0x8ed8:calls.append(('switch',m.r[4],m.r[5]))
            elif t==0x1528:calls.append(('close',m.r[4]))
            else:raise AssertionError(hex(t))
            m.r[2]=0
        m.api=api;m.run();steps+=m.steps;cases+=1
        assert calls==[('wait',),('attr',5,0),('switch',0x1601,0xc00000)]+([('close',fd)]if fd>=0 else [])
    return cases,steps,eof
def main():
    proof,ps,static=programs();lc,ls=lib_tests(ps['libsd'],static);wc,ws,eof=worker_tests(ps['snddrv'])
    report=dict(status='passed',register_cases=lc,worker_stop_eof_cases=wc,interpreted_instructions=ls+ws,mismatches=0,eof_traces=eof,
        inputs={p.name:sha(p)for p in(HERE/'test_waveform_contract.py',HERE/'test_controller.py',SOURCE/'evidence.json')},
        limits=['External VBL, DMA/CD, NAX and file results are controlled fixtures, not successful platform services.',
                'EOF test proves control ordering; NAX read-ahead, worker wake phase and audio output latency remain outside exact-duration claims.'])
    out=HERE/'host';out.mkdir(exist_ok=True);(out/'waveform_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
