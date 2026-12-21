"""Original cursor word execution; widget services remain explicit fixtures."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
from source_pin import BASE,program,elf
spec=importlib.util.spec_from_file_location('hit_integer_base',BASE/'initial_input_contract/original_integer.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
signed=base.signed;MASK=base.MASK
ROOT=0x60000;VTABLE=0x64000;WIDGET=0x65000;WIDGET2=0x66000;NODE=0x67000
CURRENT=0x1b8d30;DEFERRED=0x1c0920;PENDING=0x1c0924;ELIGIBLE=0x1c0928;MODE=0x1c0934;TARGET=0x10c76f4;BLOCKED=0x10bde50;CLOCK=0x502efc

class Machine(base.Machine):
    def __init__(self,addresses):
        data,words=program(addresses);super().__init__(words);self.data=data;self.f=[0]*32
    def load(self,address,count):
        address&=0xffffffff
        if all(address+i in self.memory for i in range(count)):return super().load(address,count)
        try:return int.from_bytes(elf.raw(self.data,address,count),'little')
        except ValueError:return super().load(address,count)
    def plain(self,word):
        op=word>>26
        if op==0 and word&63==0x14: # DSLLV, variable lower64 shift.
            self.steps+=1;rs=word>>21&31;rt=word>>16&31;rd=word>>11&31
            self.r[rd]=(self.r[rt]<<(self.r[rs]&63))&MASK;self.r[0]=0;return
        if op in(0x31,0x39):
            self.steps+=1;rs=word>>21&31;rt=word>>16&31;address=(self.r[rs]+signed(word&65535,16))&0xffffffff
            if op==0x31:self.f[rt]=self.load(address,4)
            else:self.store(address,4,self.f[rt])
            return
        if op==0x11:
            self.steps+=1;rs=word>>21&31;rt=word>>16&31;rd=word>>11&31;fd=word>>6&31;fn=word&63
            if rs==4:self.f[rd]=self.r[rt]&0xffffffff
            elif rs==0:self.r[rt]=signed(self.f[rd],32)&MASK
            elif (rs,fn)in((20,0x20),(16,0x24)):
                if self.f[rd]!=0:raise AssertionError('Only exact zero conversion is in this cursor fixture domain')
                self.f[fd]=0
            elif rs==16 and fn==0:
                if self.f[rd]!=0 or self.f[rt]!=0:raise AssertionError('Only exact zero addition is in this cursor fixture domain')
                self.f[fd]=0
            else:raise AssertionError(('Cursor FPU boundary',hex(self.pc),hex(word)))
            self.r[0]=0;return
        super().plain(word)
    def values(self,address,count):return [self.load(address+i*4,4)for i in range(count)]
