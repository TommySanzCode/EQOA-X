"""Original integer words; bounded CVT.W.S follows the pinned EE reference."""
from pathlib import Path
import hashlib,importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
assert hashlib.sha256((HERE/'references/FPU.cpp').read_bytes()).hexdigest()=='204dcb290f9f56e9112622ab313ef12d2192eda5b43d24efcf2dbc8ca3fa7344'
spec=importlib.util.spec_from_file_location('rounded_pane_machine',HERE.parent/'pane_geometry_contract/original_runner.py')
pane=importlib.util.module_from_spec(spec);spec.loader.exec_module(pane)
from source_tools import listing
from navigation_model import flt
class SampleComplete(Exception):pass
class Machine(pane.Machine):
    def __init__(self,*ranges):
        data,words,_,_=listing()
        if ranges:words={a:w for a,w in words.items()if any(lo<=a<hi for lo,hi in ranges)}
        pane.composition.base.Machine.__init__(self,data,words)
        self.events=[];self.stop_store=None
    def plain(self,w):
        op,rs,rd,sa,fn=w>>26,w>>21&31,w>>11&31,w>>6&31,w&63
        if op in (0x1a,0x1b,0x2c,0x2d):
            # Only the emitted aligned LDL7/LDR0 and SDL7/SDR0 copies.
            # Each individual admitted instruction replaces a full doubleword.
            rt=w>>16&31;imm=w&65535
            if imm&32768:imm-=65536
            a=(self.r[rs]+imm)&0xffffffff
            assert a%8==(7 if op in (0x1a,0x2c) else 0)
            a&=~7;self.steps+=1
            if op in (0x1a,0x1b):self.r[rt]=self.load(a,8)
            else:self.store(a,8,self.r[rt])
        elif op==0x11 and rs==16 and fn==0x24:
            self.steps+=1;value=flt(self.f[rd]);assert -2147483648<=value<2147483648
            self.f[sa]=int(value)&0xffffffff
        else:super().plain(w)
    def store(self,a,n,v):
        super().store(a,n,v)
        if self.stop_store is not None and a==self.stop_store:raise SampleComplete()
    def sample(self,index):
        assert 0<=index<=16384
        self.r[17]=index;self.stop_store=0x10cd6d0+index*4
        try:self.invoke(0x14edc4)
        except SampleComplete:pass
        else:raise AssertionError('Original sample did not write its table entry')
        self.stop_store=None
        return self.load(0x10cd6d0+index*4,4),self.steps
