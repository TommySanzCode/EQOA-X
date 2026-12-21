"""Bounded VU1 dataflow interpreter for Frontiers strips and the PATH1 handoff.

Raw lanes preserve integer flags, GIFtags and register bits across MOVE/LQ/SQ.
Only the specified code ranges and finite fixture arithmetic are supported.
See docs/RENDERING.md for the timing assumptions and external state.
"""
from collections import Counter
import math
import struct
from .vu_skin import microcode, lanes, require

I = struct.Struct('<I')
F = struct.Struct('<f')
QW = struct.Struct('<4I')
LIMIT = F.unpack(I.pack(0x7f7fffff))[0]


def word(value):
    if abs(value)>LIMIT: value=math.copysign(LIMIT,value)
    return I.unpack(F.pack(value))[0]


def real(bits):
    # The last speculative LQI reads packed input beyond the compacted
    # vertices. Retain raw bits on moves but bound arithmetic on those lanes.
    if bits&0x7f800000==0: return -0. if bits>>31 else 0.
    if bits&0x7f800000==0x7f800000: return -LIMIT if bits>>31 else LIMIT
    return F.unpack(I.pack(bits))[0]


def f32(v):
    return real(word(v))


def signed(v,n=16):
    bit=1<<(n-1)
    return (v^bit)-bit


def floats(values):
    return [word(v) for v in values]


def clip_bits(p):
    w=abs(p[3])
    return sum((int(v>w) | (int(v < -w)<<1)) << (2*k) for k,v in enumerate(p[:3]))


def gif_extent(row):
    lo,hi,_,_=row
    require(lo&0x8000 and not hi>>26&3,'expected EOP packed GIF tag')
    return 1+(lo&0x7fff)*(hi>>28 or 16)


class DrawVU:
    """Run only the original paired words. PC and memory addresses use VU units."""
    def __init__(self,program=None):
        self.program=program or microcode()
        self.trace=Counter()
        self.calls=Counter()
        self.steps=0
        self.reset()

    def reset(self):
        self.mem=[[0]*4 for _ in range(1024)]
        self.vi=[0]*16
        self.vf=[[0]*4 for _ in range(33)]
        self.vf[0][3]=word(1.)
        self.q=self.p=0.
        self.mac=self.clip=0
        self.flags={}
        self.kicks=[]
        self.top=21

    def load(self,index,data):
        require(0<=index<1024 and len(data)==4,'bad qword')
        self.mem[index]=list(data)

    def kick(self,pc,addr):
        end=addr+gif_extent(self.mem[addr])
        require(end<=1024,'GIF transfer exceeds VU memory')
        self.kicks.append((pc,addr,b''.join(QW.pack(*q) for q in self.mem[addr:end])))

    def upper(self,u):
        # The lower instruction reads the pre-write value in this pair.
        if u&0x7fffffff==0x2ff: return None
        s,t,d,op,ext=u>>11&31,u>>16&31,u>>6&31,u&63,u&2047
        vf=self.vf
        a,b=vf[s],vf[t]
        mask=lanes(u)
        if ext==0x1ff:
            v=[real(a[k]) for k in range(3)]+[real(b[3])]
            self.flags[self.steps+4]=('clip',clip_bits(v))
            return None
        if ext in (0x13c,0x13e):
            scale=1. if ext==0x13c else 1./4096
            return t,[(k,word(signed(a[k],32)*scale)) for k in mask]
        if ext in (0x17c,0x17d):
            scale=1 if ext==0x17c else 16
            return t,[(k,max(-2147483648,min(2147483647,int(real(a[k])*scale)))&0xffffffff)
                      for k in mask]
        if op>=60:
            d=32
        values=[]
        flags=0
        for k in mask:
            x=real(a[k])
            y=real(b[k if op in (0x28,0x2a,0x2c) or ext in (0x2bc,0x2bd) else op&3])
            if ext==0x2fe or op==0x2e:
                w=f32(real(a[(k+1)%3])*real(b[(k+2)%3]))
                if op==0x2e: w=real(vf[32][k])-w
            elif ext in (0x1bc,0x1bd,0x1be,0x1bf) or 24<=op<=27 or op==0x2a: w=x*y
            elif ext in (0xbc,0xbd,0xbe,0xbf,0x2bd) or 8<=op<=11:
                w=real(vf[32][k])+f32(x*y)
            elif ext in (0xfc,0xfd,0xfe,0xff): w=real(vf[32][k])-f32(x*y)
            elif op==0x1c: w=x*self.q
            elif op in (0x2c,4,5,6,7): w=x-y
            elif op in (0x28,0,1,2,3) or ext==0x2bc: w=x+y
            elif 16<=op<=19: w=max(x,y)
            elif 20<=op<=23: w=min(x,y)
            else: raise ValueError(f'unsupported VU upper {u:08x}')
            bits=word(w)
            flags|=((bits>>31)<<4 | int((bits&0x7fffffff)==0))<<(3-k)
            values.append((k,bits))
        if not 16<=op<=23:
            self.flags[self.steps+4]=('mac',flags)
        return d,values

    def run(self,pc,budget=30000):
        after=pc+1
        end=False
        vi,vf,m=self.vi,self.vf,self.mem
        for _ in range(budget):
            require(0<=pc<=0x7af,f'outside draw range {pc:03x}')
            self.trace[pc]+=1
            self.steps+=1
            if self.steps in self.flags:
                kind,v=self.flags.pop(self.steps)
                if kind=='clip': self.clip=((self.clip<<6)|v)&0xffffff
                else: self.mac=v
            w,u=self.program[pc]
            here,pc,after=pc,after,after+1
            pending=self.upper(u)
            op,s,t,d=w>>25,w>>11&31,w>>16&31,w>>6&31
            code,fn=w&63,w&2047
            imm=signed(fn,11)
            if w in (0x8000033c,0x800003bf): pass
            elif op in (8,9):
                value=(w>>10&0x7800)|fn
                vi[t]=(vi[s]+(value if op==8 else -value))&65535
            elif op==64 and code in (48,49,52,53):
                x,y=vi[s],vi[t]
                vi[d]=(x+y if code==48 else x-y if code==49 else x&y if code==52 else x|y)&65535
            elif op in (4,5) or op==64 and fn in (0x3fe,0x3ff):
                addr=vi[s]+(imm if op!=64 else 0)
                require(0<=addr<1024,'integer qword address')
                lane,=lanes(w)
                if op==4 or op==64 and fn==0x3fe: vi[t]=m[addr][lane]&65535
                else: m[addr][lane]=vi[t]
            elif op==0 or op==64 and fn==0x37c:
                addr=vi[s]+(imm if op==0 else 0)
                require(0<=addr<1024,'LQ address')
                for k in lanes(w): vf[t][k]=m[addr][k]
                if op==64: vi[s]+=1
            elif op==1 or op==64 and fn in (0x37d,0x37f):
                if op==64 and fn==0x37f: vi[t]-=1
                addr=vi[t]+(imm if op==1 else 0)
                require(0<=addr<1024,'SQ address')
                for k in lanes(w): m[addr][k]=vf[s][k]
                if op==64 and fn==0x37d: vi[t]+=1
            elif op==64 and fn in (0x33c,0x33d):
                src=vf[s][:]
                for k in lanes(w): vf[t][k]=src[(k+(fn==0x33d))%4]
            elif op==64 and fn==0x3fc: vi[t]=vf[s][w>>21&3]&65535
            elif op==64 and fn==0x3fd:
                for k in lanes(w): vf[t][k]=signed(vi[s])&0xffffffff
            elif op==64 and fn in (0x3bc,0x3be):
                a,b=real(vf[s][w>>21&3]),real(vf[t][w>>23&3])
                # The software pipeline can speculatively divide a padding lane.
                if b==0: self.q=real(0x7f7fffff|((word(a)^word(b))&0x80000000))
                else: self.q=f32(a/(math.sqrt(abs(b)) if fn==0x3be else b))
            elif op==64 and fn in (0x73e,0x73f):
                length=math.sqrt(sum(real(v)**2 for v in vf[s][:3]))
                self.p=f32(length if fn==0x73e else 1/length) if length else 0.
            elif op==64 and fn==0x67c:
                for k in lanes(w): vf[t][k]=word(self.p)
            elif op==64 and fn==0x6bc: vi[t]=self.top
            elif op==64 and fn==0x6fc: self.kick(here,vi[s])
            elif op==0x1c: vi[t]=self.clip&4095
            elif op==0x1a: vi[t]=self.mac&vi[s]
            elif op in (0x20,0x21,0x24,0x28,0x29,0x2d,0x2e,0x2f):
                if op==0x24:
                    after=vi[s]
                    self.calls[here,after]+=1
                else:
                    if op==0x21: vi[t]=here+2
                    if (op in (0x20,0x21) or op==0x28 and vi[s]==vi[t] or op==0x29 and vi[s]!=vi[t]
                        or op==0x2d and signed(vi[s])>0 or op==0x2e and signed(vi[s])<=0
                        or op==0x2f and signed(vi[s])>=0):
                        after=here+1+imm
            else: raise ValueError(f'unsupported VU lower {w:08x} at {here:03x}')
            vi[0]=0
            if pending and pending[0]:
                for k,v in pending[1]: vf[pending[0]][k]=v
            if end: return here+1
            end=bool(u&0x40000000)
        raise ValueError(f'VU budget exhausted at {pc:03x}')

    def setup(self,state,top=21):
        self.reset()
        require(top in (21,314),'invalid VIF bank')
        self.top=top
        for addr,row in state.items(): self.load(addr,row)
        require(self.run(0)==22,'RInit end')

    def draw(self,vertices):
        # Supply position, (u,v,1), normal and color for a direct RStrip.
        require(3<=len(vertices)<=24,'strip count')
        self.load(self.top,[len(vertices),0,0,0])
        for j,v in enumerate(vertices):
            for k,row in enumerate(v):
                self.load(self.top+1+4*j+k,floats(list(row)+[0]*(4-len(row))))
        return self.execute(0x13d)

    def weighted(self,unpacked,matrices):
        for j,mat in enumerate(matrices):
            for r in range(4): self.load(612+4*j+r,floats(mat[4*r:4*r+4]))
        for i,row in unpacked.items():
            self.load(self.top+i,[0 if x is None else int(x)&0xffffffff for x in row])
        return self.execute(0x29c)

    def execute(self,start):
        self.kicks.clear()
        ends={0x1a:(0x9f,),0x13d:(0x191,),0x1ad:(0x20b,0x591),0x225:(0x282,),
              0x29c:(0x191,),0x327:(0x37a,),0x39c:(0x3f1,),0x547:(0x591,)}
        require(start in ends and self.run(start) in ends[start] and self.vi[15]==1024,'draw return or stack')
        return list(self.kicks)
