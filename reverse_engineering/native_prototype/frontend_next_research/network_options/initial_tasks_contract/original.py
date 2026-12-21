"""Original scheduler execution; callbacks/allocation are explicitly controlled."""
from source import Machine,load,signed,MASK
P=0x10bbd28;V=0x10bdd28;CURRENT=0x10bdd40;NEXT=0x10bdd48;PAUSE=0x10bdd4c
LOCKS=0x10bdd50;BLOCKED=0x10bde50;QUEUE=0x4000000;TEMP=0x60000
class Original:
    def __init__(self,seed=0,blocked=0):
        self.m=Machine(load());self.m.api=self.api;self.events=[];self.instructions=0;self.config={};self.root_action=0
        m=self.m;m.zero(P,0x2200);m.zero(QUEUE,1024*32);m.zero(TEMP,32)
        m.store(0x1b8d2c,4,0x61000);m.store(BLOCKED,4,blocked&255)
        if blocked&256:m.store(LOCKS+3,1,1)
        for i in range(256):
            for j in range(8):m.store(P+i*32+j*4,4,seed+i*8+j)
        self.invoke(0x117de0)
    def invoke(self,address,*args):
        result,count=self.m.invoke(address,*args);self.instructions+=count;return result
    def record(self,address):return [self.m.load(address+i*4,4) for i in range(8)]
    def put(self,address,words):
        for i,w in enumerate(words):self.m.store(address+i*4,4,w)
    def nested(self,address,*args):
        m=self.m;saved=m.r[:];saved_h=(m.hi,m.lo,m.hi1,m.lo1)
        m.r[29]-=0x1000;m.zero(m.r[29]-0x800,0x800);m.r[31]=0xfffffffc
        for i,a in enumerate(args):m.r[4+i]=a&MASK
        m.run(address);result=m.r[2];m.r=saved;m.hi,m.lo,m.hi1,m.lo1=saved_h;return result
    def api(self,address):
        m=self.m;a,b,c=[x&0xffffffff for x in m.r[4:7]]
        if address==0x11b618:assert a==320;m.r[2]=QUEUE
        elif address==0x1174c0:
            # Controlled allocator can grow in place. Real append instructions
            # perform the payload copy/count update; pointer stays stable.
            assert a==V and m.load(V+4,4)<1024;m.store(V+4,4,1024)
        elif address in(0x117520,0x1177e0):pass # Controlled no-move shrink.
        elif address==0x19fefc:
            payload=[m.load(b+i,1) for i in range(c)]
            for i,w in enumerate(payload):m.store(a+i,1,w)
        elif address==0x11b6b0:assert a==QUEUE
        elif address==0x152268:
            self.events.append([1,0,0,m.load(CURRENT,4)]+[0]*8)
            if self.root_action==4:
                temp=m.r[29]-0x2000;self.put(temp,[0,0,0,0,0,0,0x70000004,0]);self.nested(0x117fc0,0,temp)
        elif address==0x14c93c:
            assert m.load(b,4)==0x11 and c==1
            self.events.append([2,m.load(b+8,8),0,m.load(CURRENT,4)]+[0]*8)
        elif 0x70000000<=address<0x70000080 and address%4==0:
            cfg=self.config[(address-0x70000000)//4];slot=(a-P)//32 if P<=a<P+8192 else 1000
            self.events.append([0,address,slot,m.load(CURRENT,4)]+self.record(a))
            if cfg['field']<8:m.store(a+cfg['field']*4,4,cfg['value'])
            action=cfg['action'];cfg['action']=0
            if action in(1,2):
                temp=m.r[29]-0x2000;self.put(temp,cfg['child'])
                self.nested(0x117ea8 if action==1 else 0x117fc0,*([temp] if action==1 else [0,temp]))
            if action==5:m.store(PAUSE,4,1)
            m.r[2]=cfg['result']&MASK
        else:raise AssertionError(('Unmodelled task external service',hex(address),a,b,c))
    def configure(self,i,result=0,field=8,value=0,action=0,child=None):
        self.config[i]=dict(result=result,field=field,value=value,action=action,child=list(child or [0]*8))
    def operation(self,op,words=None,arg=0):
        if words is not None:self.put(TEMP,words)
        if op==0:return self.invoke(0x117ea8,TEMP)&0xffffffff
        if op==1:self.invoke(0x117fc0,0,TEMP)
        if op==2:self.invoke(0x1182c0)
        if op==3:self.invoke(0x118088,arg)
        if op==4:self.invoke(0x118108,0)
        if op==5:self.m.store(PAUSE,4,arg)
        if op==6:self.m.store(LOCKS+(arg&255),1,arg>>8)
        if op==7:self.m.store(NEXT,4,arg)
        if op==8:self.root_action=arg
        return 0
    def snapshot(self):
        m=self.m;count=m.load(V+12,4)
        return [0,count,m.load(CURRENT,4),m.load(NEXT,4),m.load(PAUSE,4),m.load(BLOCKED,4)]+[
            m.load(LOCKS+i,1) for i in range(256)]+[m.load(P+i*4,4) for i in range(2048)]+[
            m.load(QUEUE+i*4,4) for i in range(count*8)]
    def drain_events(self):events=self.events[:];self.events.clear();return events
