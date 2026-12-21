"""Independent bounded integer model of the original256-slot animation pool."""
from dataclasses import dataclass,field
def u(v):return v&0xffffffff
def s(v):return (v&0x7fffffff)-(v&0x80000000)
def trunc(n,d):
    if not d:raise ValueError('Original division boundary')
    return abs(n)//abs(d)*(-1 if (n<0)!=(d<0) else 1)
def lerp(a,b,t,d):return s(trunc(s(u(b*t)+u(a*(d-t))),d))
def record(target,flags=0,delay=0,duration=1,priority=0,x=0,y=0,right=0,bottom=0):
    w=[0]*45;w[:5]=map(u,(target,flags,delay,duration,priority));w[13:17]=[u(v<<4) for v in (x,y,right,bottom)]
    return w
@dataclass
class Model:
    pool:list=field(default_factory=lambda:[[0]*45 for _ in range(256)])
    locks:list=field(default_factory=lambda:[0]*256)
    blocked:int=0
    geometry:dict=field(default_factory=dict)
    events:list=field(default_factory=list)
    callbacks:dict=field(default_factory=dict)
    def block(self):
        if not self.blocked:self.events.extend([('capture_release',),('root_enabled',0)]);self.blocked=1
    def allocate_lock(self):
        for i,v in enumerate(self.locks):
            if v==0:self.locks[i]=1;self.block();return i
        return 0 # Exact original exhaustion result, not a safe native policy.
    def register(self,template):
        for i,old in enumerate(self.pool):
            if old[0]:continue
            w=template.copy()
            if w[1]&4:
                x,y,width,height=self.geometry[w[0]]
                w[13:17]=map(u,(s(w[13])+x,s(w[14])+y,s(w[15])+x+width,s(w[16])+y+height))
            w[6]=w[7]=0;w[12]=u(self.allocate_lock()) if w[1]&8 else 0xffffffff
            self.pool[i]=w;return i
        return -1
    def callback(self,address,w,target=None):
        self.events.append(('callback',address,w[0] if target is None else target,w[7]))
        if address in self.callbacks:self.callbacks[address](self,w)
    def finish(self,i):
        w=self.pool[i]
        if w[44]:self.callback(w[44],w)
        if s(w[12])>=0:self.locks[w[12]]=0;w[12]=0xffffffff
        w[0]=0
    def preempt(self,target,skip,force,priority):
        for i,w in enumerate(self.pool):
            if w[0]!=target or i==skip or (not force and s(w[2])>s(w[6])):continue
            if s(w[4])<priority:return 0
            self.finish(i)
        return 1
    def step(self,i):
        w=self.pool[i];target=w[0];clock,delay=s(w[6]),s(w[2])
        if clock<delay:w[6]=u(clock+1);return
        if clock==delay:
            x,y,width,height=self.geometry[target];w[8:12]=map(u,(x,y,x+width,y+height))
            if not self.preempt(target,i,False,s(w[4])):self.finish(i);return
            if w[42]:self.callback(w[42],w)
            w[6]=u(w[6]+1)
        t,d=s(w[7]),s(w[3])
        if t>d:self.finish(i);return
        props=[]
        if w[1]&1:props +=[(9,lerp(s(w[8]),s(w[13]),t,d)),(11,lerp(s(w[9]),s(w[14]),t,d))]
        if w[1]&2:
            props +=[(14,s(lerp(s(w[10]),s(w[15]),t,d)-lerp(s(w[8]),s(w[13]),t,d))),
                (16,s(lerp(s(w[11]),s(w[16]),t,d)-lerp(s(w[9]),s(w[14]),t,d)))]
        for j,key in enumerate(w[17:22]):
            if key:props.append((key,lerp(s(w[22+j]),s(w[27+j]),t,d)))
        if props:
            self.events.append(('properties',target,tuple(props)))
            g=list(self.geometry[target])
            for key,value in props:
                if key in (9,11,14,16):g[(9,11,14,16).index(key)]=value
            self.geometry[target]=tuple(g)
        if w[43]:self.callback(w[43],w,target)
        w[7]=u(w[7]+1)
        if s(w[7])>s(w[3]):self.finish(i)
    def reconcile(self):
        if 1 in self.locks:self.block()
        elif self.blocked:self.events.append(('root_enabled',1));self.blocked=0
    def tick(self):
        for i in range(256):
            if self.pool[i][0]:self.step(i)
        self.reconcile()
