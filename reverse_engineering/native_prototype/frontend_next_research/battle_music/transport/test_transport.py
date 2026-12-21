"""Original combined Process/queue/RPC ordering with controlled kernel calls."""
import itertools,json,random,struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];sys.path.insert(0,str(HERE.parent))
from test_waveform_contract import IOP
from test_controller import MASK,signed,sha,bits
SOURCE=HERE/'source';DEVICE=0x50000;QUEUE=0x90f640;USED=0x90fa40;SCRATCH=0x90fa48;REPLY=0x90f840;DESC=0x90fc48
def programs():
    proof=json.loads((SOURCE/'evidence.json').read_text());ps={'EE':{},'IOP':{}}
    for r in proof['functions']:
        p=SOURCE/(r['stem']+'.analysis.bin');assert sha(p)==r['analysis_sha256'];raw=p.read_bytes()
        ps['IOP'if r['module']=='SNDDRV'else'EE'].update(zip(range(r['address'],r['end'],4),struct.unpack('<%dI'%(len(raw)//4),raw)))
    return ps
def commands(m,address=QUEUE):
    result=[];off=1
    for _ in range(m.load(address,4)):
        command=m.load(address+off*4,4);n=m.load(address+(off+1)*4,4)
        result.append((command,[m.load(address+(off+2+i)*4,4)for i in range(n)]));off+=2+n
    return result
def initial(m,items):
    off=1;m.store(QUEUE,4,len(items))
    for command,args in items:
        for v in[command,len(args),*args]:m.store(QUEUE+off*4,4,v);off+=1
    m.store(USED,4,off-1)
def queue_model(items,command,args):
    used=sum(2+len(p)for _,p in items)
    if used+len(args)+3<128:items.append((command,list(args)));return True
    return False
class EE(IOP):
    def __init__(self,p):
        super().__init__(0,p);self.events=[];self.checks=0;self.check_schedule=[];self.reply_reads=[];self.watching=False
        self.allocations=0;self.failure='';self.send_calls=[];self.pending=[];self.returned_status=0x70000006;self.packet=0x70000
        self.api=self.external
        self.store(DESC,4,self.packet);self.store(DESC+4,4,19);self.store(self.packet+0x18,4,19);self.store(self.packet+0x10,4,0)
        for i in range(128):self.store(REPLY+i*4,4,0x70000000+i)
    def invoke(self,address,*args):
        self.base=address;self.r[31]=0xfffffffc
        for i,v in enumerate(args):self.r[4+i]=v&MASK
        end=self.run();assert end==0xfffffffc,hex(end)
    def load(self,a,n):
        if self.watching and(a&0xffffffff)==DESC and n==4:
            busy,complete=self.check_schedule[self.checks]if self.checks<len(self.check_schedule)else(0,False)
            self.checks+=1
            if complete:self.complete(0x222)
            packet=super().load(DESC,4);self.store(packet+0x10,4,busy)
            self.events.append(('check',busy))
        if self.watching and(a&0xffffffff)in(REPLY+16,REPLY+20,REPLY+24):self.reply_reads.append((a&0xffffffff,super().load(a,n)))
        return super().load(a,n)
    def complete(self,status):
        self.store(REPLY+24,4,status);self.returned_status=status
        packet=super().load(DESC,4);self.store(packet+0x10,4,0);self.pending=[];self.events.append(('complete',status))
    def external(self,t):
        if t==0x8b9008:self.events.append(('idle',));self.r[2]=0
        elif t==0x8b8820:self.r[2]=0 # Resident assets, no active playback fixtures in combined test.
        elif t==0x133304:self.text(self.r[4],self.string(self.r[5]));self.r[2]=self.r[4]
        elif t==0x1331c0:self.r[2]=int(self.string(self.r[4])!=self.string(self.r[5]))
        elif t==0x13ea10:
            self.allocations+=1;packet=0x71000+self.allocations*0x100
            self.events.append(('allocate_packet',))
            self.store(packet+0x18,4,self.allocations);self.store(packet+0x10,4,1)
            self.r[2]=0 if self.failure=='alloc'else packet
        elif t==0x13e798:assert self.r[4]in(QUEUE,REPLY)and self.r[5]==512;self.r[2]=0
        elif t==0x13c1e0:self.events.append(('create_semaphore',));self.r[2]=(-1 if self.failure=='sema'else 7)&MASK
        elif t==0x13c1f0:self.events.append(('delete_semaphore',));assert self.r[4]==7;self.r[2]=0
        elif t==0x13eab8:self.events.append(('free_packet',));self.r[2]=0
        elif t==0x13e5f0:
            assert self.r[4]&0xffffffff==0x8000000a and self.r[6]==64 and self.r[7]==QUEUE and self.r[9]==512
            packet=self.r[5];assert self.load(packet+0x20,4)==0x80f0 and self.load(packet+0x28,4)==REPLY and self.load(packet+0x2c,4)==512
            mode=int(signed(super().load(DESC+8,4),32)==-1);batch=commands(self)
            self.send_calls.append(dict(mode=mode,commands=batch,status_before=super().load(REPLY+24,4)))
            self.events.append(('send',mode));self.pending=list(batch);self.r[2]=0 if self.failure=='send'else 1
        elif t==0x13c220:
            assert self.r[4]==7;self.events.append(('wait_semaphore',));self.complete(0x111);self.r[2]=0
        else:raise AssertionError(('api',hex(t)))
def append_cases(p):
    cases=steps=0;rng=random.Random(0x9490)
    for used,n in itertools.product(range(0,127),range(10)):
        # Count/used are direct concrete memory fixtures; this leaf's guard does
        # not inspect earlier records, so all boundary integers are meaningful.
        m=EE(p);m.store(QUEUE,4,3);m.store(USED,4,used)
        args=[rng.getrandbits(32)for _ in range(n)]
        for i,x in enumerate(args):m.store(SCRATCH+i*4,4,x)
        m.invoke(0x8b9490,13,n);accepted=used+n+3<128
        assert m.load(QUEUE,4)==3+accepted and m.load(USED,4)==used+(n+2 if accepted else 0)
        if accepted:assert[m.load(QUEUE+(used+1+i)*4,4)for i in range(n+2)]==[13,n,*args]
        steps+=m.steps;cases+=1
    return cases,steps
def flush_cases(p):
    cases=steps=0;traces=[]
    for mode,busy,empty,failure in itertools.product((0,1,7),(0,1),(False,True),('', 'alloc','sema','send')):
        m=EE(p);items=[]if empty else[(13,list(range(9))),(15,[0x3fff])];initial(m,items);used=m.load(USED,4)
        m.failure=failure;m.check_schedule=[(busy,False)];m.watching=True;m.invoke(0x8b9420,mode);result=signed(m.r[2],32)
        if busy:assert result==-1 and commands(m)==items and m.load(USED,4)==used and not m.allocations
        elif empty:assert result==-2 and not m.allocations
        else:
            assert result==used and m.load(QUEUE,4)==0 and m.load(USED,4)==0
            failed=failure in('alloc','send')or(failure=='sema'and mode==0)
            assert (('wait_semaphore',)in m.events)==(mode==0 and not failed)
            assert m.load(REPLY+24,4)==(0x111 if mode==0 and not failed else 0x70000006)
        if not busy and not empty:traces.append(dict(mode=mode,failure=failure,events=m.events,return_words=result,remaining_words=m.load(USED,4)))
        cases+=1;steps+=m.steps
    return cases,steps,traces
def fill(used):
    if used==15:return[(2,list(range(7))),(6,list(range(4)))]
    items=[]
    if used%2:items.append((3,[0x999]));used-=3
    assert used>=0
    return items+[(3,[])for _ in range(used//2)]
def frame_cases(p):
    cases=steps=0;examples=[]
    for used,b0,b1,failure in itertools.product((0,15,114,115,116,117,120,123,124,125),(0,1),(0,1),('','alloc','send')):
        m=EE(p);prior=fill(used);initial(m,prior);m.failure=failure;m.check_schedule=[(b0,False),(b1,bool(b0 and not b1))]
        for off,txt in[(0xd6c,'bgm\\battle01.bgm'),(0xe6c,''),(0xf6c,''),(0x106c,'')]:m.text(DEVICE+off,txt)
        for off,v in[(0x116c,0),(0x1170,0),(0x1174,bits(.5)),(0xd64,bits(.75)),(0x1178,0x30000)]:m.store(DEVICE+off,4,v)
        m.store(REPLY+24,4,0);m.watching=True;m.invoke(0x8b6d48,DEVICE)
        q=list(prior);name=b'bgm\\battle01.bgm\0';payload=list(struct.unpack('<8I',name.ljust(32,b'\0')))+[0x30000]
        queue_model(q,13,payload);expected=[]
        if not b0:
            if failure not in('alloc',):expected.append((0,list(q)))
            q=[]
        queue_model(q,15,[6143]);queue_model(q,3,[])
        if not b1:
            if failure not in('alloc',):expected.append((1,list(q)))
            q=[]
        # Scratch tail is originally shared/uninitialized; compare command13's
        # decoded path and ninth word, not guessed unused filename padding.
        def norm(batch):
            return[(c,(struct.pack('<8I',*a[:8]).split(b'\0')[0].decode(),a[8])if c==13 else a)for c,a in batch]
        assert [(r['mode'],norm(r['commands']))for r in m.send_calls]==[(mode,norm(q))for mode,q in expected],(used,b0,b1,failure,m.send_calls,expected)
        assert norm(commands(m))==norm(q)
        assert m.load(DEVICE+0xc18,4)==1 and m.load(DEVICE+0x1170,4)==bits(1.0)
        wanted_status=0x222 if b0 and not b1 else (0x111 if not b0 and not failure else 0)
        assert m.load(REPLY+24,4)==wanted_status,(used,b0,b1,failure,m.events)
        assert m.checks==2
        if used in(15,116)and not failure:examples.append(dict(initial_used=used,busy=[b0,b1],events=m.events,batches=m.send_calls,remaining=commands(m),reply_reads=m.reply_reads))
        cases+=1;steps+=m.steps
    return cases,steps,examples
def main():
    p=programs();a,sa=append_cases(p['EE']);b,sb,flush=flush_cases(p['EE']);c,sc,frames=frame_cases(p['EE'])
    report=dict(status='passed',append_cases=a,flush_cases=b,combined_frame_cases=c,instructions=sa+sb+sc,mismatches=0,
        flush_examples=flush,combined_examples=frames,inputs={str(x.relative_to(HERE)):sha(x)for x in(HERE/'test_transport.py',SOURCE/'evidence.json')},
        limits=['Actual original queue, Process, SendRpc, CallRpc and CheckStatRpc instructions; controlled packet/semaphore/SIF services.',
                'No original IOP threads, native batch services or emulator run. Asynchronous completion schedule is explicit test input.'])
    out=HERE/'host';out.mkdir(exist_ok=True);(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in('status','append_cases','flush_cases','combined_frame_cases','instructions','mismatches')}))
if __name__=='__main__':main()
