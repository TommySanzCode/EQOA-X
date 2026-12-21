"""Original cursor word execution; widget services remain explicit fixtures."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
from source_pin import BASE,program,elf
spec=importlib.util.spec_from_file_location('cursor_integer_base',BASE/'initial_input_contract/original_integer.py')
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

ROUTINES=(0x138138,0x11aac8,0x138670,0x138708,0x1387e0,0x107838,0x14ef1c,0x14f578,0x14cdd8,0x14ccc0)
def routing_machine():
    m=Machine(ROUTINES);m.zero(ROOT,0x2000);m.zero(VTABLE,0x200);m.zero(0x1c091c,0x80);m.zero(0x10c76e0,0x20)
    m.zero(CURRENT,8);m.zero(0x10bb000,0x30);m.zero(BLOCKED,4)
    m.store(0x1b8d2c,4,ROOT);m.store(ROOT+0x4c,4,VTABLE);m.store(VTABLE+0x144,4,0x14f578)
    m.store(VTABLE+0x9c,4,0x700010);m.store(VTABLE+0x90,4,0x700020)
    for widget in(WIDGET,WIDGET2):m.store(widget+0x4c,4,VTABLE)
    m.store(MODE,4,2);m.store(ELIGIBLE,4,1);m.store(0x1c093c,4,300);m.store(0x1bf06c,4,0x20)
    return m

def route(m,held=0,mouse=(0,0,0,0),geometry=None):
    geometry=geometry or {WIDGET:(256,2272,9728,544),WIDGET2:(256,2976,9728,544)};events=[]
    def api(target):
        if target==0x1078a8:m.r[2]=0 # No per-entry free-pointer override.
        elif target==0x116730:m.r[2]=2 # Original settled initial-screen mode.
        elif target==0x11c410:m.r[2]=held
        elif target in(0x11c438,0x11c460):m.r[2]=0
        elif target in(0x144d48,0x144d68,0x144d08,0x144d58):m.r[2]=mouse[(0x144d48,0x144d68,0x144d08,0x144d58).index(target)]&MASK
        elif target in(0x700010,0x700020):
            widget=m.r[4]&0xffffffff;g=geometry[widget];pair=g[:2]if target==0x700010 else g[2:]
            events.append(('position'if target==0x700010 else'size',widget))
            m.store(m.r[5],4,pair[0]);m.store(m.r[6],4,pair[1])
        elif target==0x14d070:events.append(('cursor_opacity',m.r[4]&0xffffffff,m.r[5]&0xffffffff))
        else:raise AssertionError(('Unexpected settled routing service',hex(target)))
    m.api=api;m.invoke(0x138138)
    return events
