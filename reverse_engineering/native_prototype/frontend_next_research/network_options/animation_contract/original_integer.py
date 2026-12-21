"""Small original R5900 integer slice executor, with explicit external services.

No CPU timing, DMA, pad driver, graphics, FPU or PS2 emulation claim. Lower 64
GPR bits are implemented; tested qword save/restore fixtures have zero upper64.
Loads are interlocked. Branch delay slots and branch-likely annulment execute.
Unknown instructions, unmapped memory and external calls fail closed.
"""
MASK=(1<<64)-1
def signed(value,width):
    value &= (1<<width)-1
    return value-(1<<width) if value&(1<<(width-1)) else value

class Machine:
    def __init__(self, words):
        self.words=words;self.r=[0]*32;self.memory={};self.steps=0;self.hi=self.lo=self.hi1=self.lo1=0;self.stops=set()
        self.api=lambda pc: (_ for _ in ()).throw(AssertionError(('Unmodelled external service',hex(pc))))
    def store(self,address,count,value):
        address &= 0xffffffff
        for i in range(count): self.memory[address+i]=(value>>(8*i))&255
    def load(self,address,count):
        address &= 0xffffffff
        try: return sum(self.memory[address+i]<<(8*i) for i in range(count))
        except KeyError as e: raise AssertionError(('Unmapped read',hex(address),count)) from e
    def zero(self,address,count):
        for i in range(count): self.memory[address+i]=0
    def invoke(self,address,*args):
        self.r[29]=0x80000;self.r[31]=0xfffffffc;self.r[28]=0x50a7f0;self.steps=0
        for i,v in enumerate(args):self.r[4+i]=v&MASK
        self.zero(0x7c000,0x4000)
        self.run(address)
        return self.r[2],self.steps
    def run(self,pc):
        while pc!=0xfffffffc:
            if pc in self.stops:return
            if self.steps>=100000:raise AssertionError(('Bound exceeded',hex(pc)))
            if pc not in self.words:raise AssertionError(('Unmapped instruction',hex(pc)))
            self.pc=pc;w=self.words[pc];op=w>>26;rs=w>>21&31;rt=w>>16&31;fn=w&63
            if op in(4,5,6,7,0x14,0x15,0x16,0x17,1):
                self.steps+=1;likely=op in(0x14,0x15,0x16,0x17)
                if op in(4,0x14):take=self.r[rs]==self.r[rt]
                elif op in(5,0x15):take=self.r[rs]!=self.r[rt]
                elif op in(6,0x16):take=signed(self.r[rs],64)<=0
                elif op in(7,0x17):take=signed(self.r[rs],64)>0
                else:
                    assert rt in(0,1,2,3),(hex(pc),rt)
                    take=(signed(self.r[rs],64)<0)==(rt%2==0);likely=rt>=2
                if take or not likely:self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op in(2,3) or(op==0 and fn in(8,9)):
                self.steps+=1
                target=(((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)) if op in(2,3) else self.r[rs]&0xffffffff
                link=op==3 or(op==0 and fn==9)
                if link:self.r[31 if op==3 else w>>11&31]=pc+8
                self.plain(self.words[pc+4])
                if target in self.words or target==0xfffffffc:pc=target
                else:
                    self.api(target)
                    pc=pc+8 if link else self.r[31]&0xffffffff
            else:self.plain(w);pc+=4
    def plain(self,w):
        self.steps+=1
        op,rs,rt,rd,sa,fn=w>>26,w>>21&31,w>>16&31,w>>11&31,w>>6&31,w&63
        imm=signed(w&65535,16);a=self.r[rs];b=self.r[rt];addr=(a+imm)&0xffffffff
        if op==0:
            if fn==0:value=signed(b<<sa,32)
            elif fn==2:value=signed((b&0xffffffff)>>sa,32)
            elif fn==3:value=signed(b,32)>>sa
            elif fn==4:value=signed(b<<(a&31),32)
            elif fn==6:value=signed((b&0xffffffff)>>(a&31),32)
            elif fn==7:value=signed(b,32)>>(a&31)
            elif fn in(0xa,0xb):value=a if (b==0)==(fn==0xa) else self.r[rd]
            elif fn in(0x20,0x21):value=signed(a+b,32)
            elif fn in(0x22,0x23):value=signed(a-b,32)
            elif fn==0x24:value=a&b
            elif fn==0x25:value=a|b
            elif fn==0x26:value=a^b
            elif fn==0x27:value=~(a|b)
            elif fn==0x2a:value=int(signed(a,64)<signed(b,64))
            elif fn==0x2b:value=int(a<b)
            elif fn==0x2d:value=a+b
            elif fn==0x2f:value=a-b
            elif fn in(0x38,0x3c):value=b<<(sa+(32 if fn==0x3c else 0))
            elif fn in(0x3a,0x3e):value=b>>(sa+(32 if fn==0x3e else 0))
            elif fn in(0x3b,0x3f):value=signed(b,64)>>(sa+(32 if fn==0x3f else 0))
            elif fn in(0x18,0x19):
                product=(signed(a,32)*signed(b,32))if fn==0x18 else(a&0xffffffff)*(b&0xffffffff)
                self.lo=signed(product,32)&MASK;self.hi=signed(product>>32,32)&MASK;value=self.lo
            elif fn in(0x1a,0x1b):
                x,y=(signed(a,32),signed(b,32))if fn==0x1a else(a&0xffffffff,b&0xffffffff)
                if y==0:raise AssertionError('Division boundary')
                q=abs(x)//abs(y)*(-1 if(x<0)!=(y<0)else 1)
                self.lo=signed(q,32)&MASK;self.hi=signed(x-q*y,32)&MASK;value=self.r[rd]
            elif fn==0x10:value=self.hi
            elif fn==0x12:value=self.lo
            elif fn==0x34:
                if a==b:raise AssertionError('Original trap')
                value=self.r[rd]
            elif fn==0x0d:raise AssertionError('Original break trap')
            else:raise AssertionError(('Unknown SPECIAL',hex(self.pc),hex(w)))
            self.r[rd]=value&MASK
        elif op==0x1c:
            if fn in (0x18,0x19):
                product=(signed(a,32)*signed(b,32)) if fn==0x18 else (a&0xffffffff)*(b&0xffffffff)
                self.lo1=signed(product,32)&MASK;self.hi1=signed(product>>32,32)&MASK;value=self.lo1
            elif fn in (0x1a,0x1b):
                x,y=(signed(a,32),signed(b,32)) if fn==0x1a else (a&0xffffffff,b&0xffffffff)
                if y==0:raise AssertionError('Division boundary')
                q=abs(x)//abs(y)*(-1 if(x<0)!=(y<0)else 1)
                self.lo1=signed(q,32)&MASK;self.hi1=signed(x-q*y,32)&MASK;value=self.r[rd]
            elif fn==0x10:value=self.hi1
            elif fn==0x12:value=self.lo1
            else:raise AssertionError(('Unknown MMI',hex(self.pc),hex(w)))
            self.r[rd]=value&MASK
        elif op in(8,9):self.r[rt]=signed(a+imm,32)&MASK
        elif op in(0x18,0x19):self.r[rt]=(a+imm)&MASK
        elif op==0xa:self.r[rt]=int(signed(a,64)<imm)
        elif op==0xb:self.r[rt]=int(a<(imm&MASK))
        elif op==0xc:self.r[rt]=a&(w&65535)
        elif op==0xd:self.r[rt]=a|(w&65535)
        elif op==0xe:self.r[rt]=a^(w&65535)
        elif op==0xf:self.r[rt]=signed((w&65535)<<16,32)&MASK
        elif op==0x1a: # Little-endian LDL: high register bytes from aligned low memory.
            n=(addr&7)+1;shift=(8-n)*8
            self.r[rt]=((b&((1<<shift)-1))|(self.load(addr&~7,n)<<shift))&MASK
        elif op==0x1b: # Little-endian LDR: low register bytes from high memory.
            n=8-(addr&7);keep=MASK^((1<<(n*8))-1)
            self.r[rt]=(b&keep)|self.load(addr,n)
        elif op==0x2c:
            n=(addr&7)+1;self.store(addr&~7,n,b>>((8-n)*8))
        elif op==0x2d:
            n=8-(addr&7);self.store(addr,n,b)
        elif op in(0x20,0x21,0x23,0x24,0x25,0x27,0x37,0x1e):
            n={0x20:1,0x21:2,0x23:4,0x24:1,0x25:2,0x27:4,0x37:8,0x1e:16}[op]
            value=self.load(addr,n)
            if op in(0x20,0x21,0x23):value=signed(value,n*8)
            if op==0x1e and value>>64:raise AssertionError('Upper128 GPR fixture boundary')
            self.r[rt]=value&MASK
        elif op in(0x28,0x29,0x2b,0x3f,0x1f):
            self.store(addr,{0x28:1,0x29:2,0x2b:4,0x3f:8,0x1f:16}[op],b)
        else:raise AssertionError(('Unknown opcode',hex(self.pc),hex(w)))
        self.r[0]=0
