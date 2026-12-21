"""Original words, with explicit service boundaries for composition tests."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus_navigation_contract'))
spec=importlib.util.spec_from_file_location('composition_source_machine',HERE.parent/'focus_navigation_contract/original.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
from navigation_model import bits,flt,signed
from source_tools import listing
class Machine(base.Machine):
    def __init__(self,include=None):
        data,words,_,_=listing()
        if include is not None:words={a:w for a,w in words.items()if any(lo<=a<hi for lo,hi in include)}
        super().__init__(data,words);self.events=[]
    def plain(self,w):
        op,rs,rt,rd,sa,fn=w>>26,w>>21&31,w>>16&31,w>>11&31,w>>6&31,w&63
        if op==0 and fn==0x14: # DSLLV, logical 64-bit variable shift
            self.steps+=1;self.r[rd]=(self.r[rt]<<(self.r[rs]&63))&((1<<64)-1)
        elif op==0 and fn==0x16: # DSRLV, logical 64-bit variable shift
            self.steps+=1;self.r[rd]=(self.r[rt]&((1<<64)-1))>>(self.r[rs]&63)
        elif op==0x1c and fn==0x18 and sa==0: # MULT1, secondary 32-bit accumulator
            self.steps+=1;product=signed(self.r[rs])*signed(self.r[rt])
            self.lo1=signed(product)&((1<<64)-1);self.hi1=signed(product>>32)&((1<<64)-1);self.r[rd]=self.lo1
        elif op==0x1c and fn==9 and sa==19: # PXOR, all 128 bits
            self.steps+=1;self.r[rd]=(self.r[rs]^self.r[rt])&((1<<128)-1)
        elif op==0x1c and fn==0x29 and sa==14: # PCPYUD: high doublewords
            self.steps+=1;self.r[rd]=((self.r[rt]>>64)<<64)|(self.r[rs]>>64)
        elif op==0x1c and fn==0x29 and sa==27: # PCPYH: replicate low halfword of each doubleword
            self.steps+=1;self.r[rd]=sum(((self.r[rt]>>(64*(i//4)))&65535)<<(16*i)for i in range(8))
        elif op==0x1c and fn==9 and sa==14: # PCPYLD: low doublewords
            self.steps+=1;mask=(1<<64)-1;self.r[rd]=((self.r[rs]&mask)<<64)|(self.r[rt]&mask)
        elif op in(0x1e,0x1f):
            self.steps+=1;a=(self.r[rs]+((w&65535)-65536 if w&32768 else w&65535))&0xffffffff
            if op==0x1e:self.r[rt]=self.load(a,16)
            else:self.store(a,16,self.r[rt])
        elif op==0x11 and rs==16 and fn==0xd:
            self.steps+=1;value=flt(self.f[rd]);assert -2147483648<=value<2147483648
            self.f[sa]=int(value)&0xffffffff
        elif op==0x11 and rs==16 and fn==0x24:
            # CVT.W.S on integral fixtures is independent of the current
            # FCR31 rounding mode. Fractional conversion is not assumed here.
            self.steps+=1;value=flt(self.f[rd]);assert value.is_integer()and -2147483648<=value<2147483648
            self.f[sa]=int(value)&0xffffffff
        else:super().plain(w)
    def bytes(self,a,n):return bytes(self.load(a+i,1)for i in range(n))
    def write(self,a,data):
        for i,b in enumerate(data):self.store(a+i,1,b)
    def props(self,p,n):
        return [(self.load(p+i*16,4),self.load(p+i*16+8,8))for i in range(n)]
