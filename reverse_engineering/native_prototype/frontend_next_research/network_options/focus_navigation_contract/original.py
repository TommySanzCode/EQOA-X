"""Original integer/FPU paths with explicit widget property service boundaries."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('focus_integer_base',HERE.parent/'initial_input_contract/original_integer.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
from source_pin import offset
from navigation_model import bits,flt,f32
MASK=base.MASK;signed=base.signed
class Machine(base.Machine):
    def __init__(self,data,words):
        super().__init__(words);self.data=data;self.f=[0]*32;self.condition=False;self.trace=[];self.ratios=[];self.visited=set()
    def load(self,a,n):
        a&=0xffffffff
        if all(a+i in self.memory for i in range(n)):return super().load(a,n)
        try:p=offset(self.data,a,n)
        except ValueError:return super().load(a,n)
        return int.from_bytes(self.data[p:p+n],'little')
    def run(self,pc):
        while pc!=0xfffffffc:
            if self.steps>=100000:raise AssertionError(('Instruction bound',hex(pc)))
            if pc not in self.words:raise AssertionError(('Unexported instruction',hex(pc)))
            self.visited.add(pc)
            if pc==0x19ba68:self.ratios.append(self.f[12])
            self.pc=pc;w=self.words[pc];op=w>>26;rs=w>>21&31;rt=w>>16&31;fn=w&63
            if op in(4,5,6,7,0x14,0x15,0x16,0x17,1)or(op==0x11 and rs==8):
                self.steps+=1;likely=op in(0x14,0x15,0x16,0x17)
                if op==0x11:assert rt in(0,1,2,3);take=self.condition==bool(rt&1);likely=bool(rt&2)
                elif op in(4,0x14):take=self.r[rs]==self.r[rt]
                elif op in(5,0x15):take=self.r[rs]!=self.r[rt]
                elif op in(6,0x16):take=signed(self.r[rs],64)<=0
                elif op in(7,0x17):take=signed(self.r[rs],64)>0
                else:assert rt in(0,1,2,3);take=(signed(self.r[rs],64)<0)==(rt%2==0);likely=rt>=2
                if take or not likely:self.visited.add(pc+4);self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op in(2,3)or(op==0 and fn in(8,9)):
                self.steps+=1;target=(((pc+4)&0xf0000000)|((w&0x3ffffff)<<2))if op in(2,3)else self.r[rs]&0xffffffff
                link=op==3 or(op==0 and fn==9)
                if link:self.r[31 if op==3 else w>>11&31]=pc+8
                self.visited.add(pc+4);self.plain(self.words[pc+4])
                if target in self.words or target==0xfffffffc:pc=target
                else:self.api(target);pc=pc+8 if link else self.r[31]&0xffffffff
            else:self.plain(w);pc+=4
    def plain(self,w):
        op,rs,rt,rd,sa,fn=w>>26,w>>21&31,w>>16&31,w>>11&31,w>>6&31,w&63
        if op in(0x31,0x39):
            self.steps+=1;a=(self.r[rs]+signed(w&65535,16))&0xffffffff
            if op==0x31:self.f[rt]=self.load(a,4)
            else:self.store(a,4,self.f[rt])
        elif op==0x11:
            self.steps+=1
            if rs==0:self.r[rt]=signed(self.f[rd],32)&MASK
            elif rs==4:self.f[rd]=self.r[rt]&0xffffffff
            elif rs==20 and fn==0x20:self.f[sa]=bits(float(signed(self.f[rd],32)))
            elif rs==16:
                x,y=flt(self.f[rd]),flt(self.f[rt])
                if fn==0:self.f[sa]=bits(f32(x+y))
                elif fn==1:self.f[sa]=bits(f32(x-y))
                elif fn==2:self.f[sa]=bits(f32(x*y))
                elif fn==3:
                    if y==0:raise AssertionError('Unmodelled exceptional division')
                    self.f[sa]=bits(f32(x/y))
                elif fn==5:self.f[sa]=self.f[rd]&0x7fffffff
                elif fn==6:self.f[sa]=self.f[rd]
                elif fn==7:self.f[sa]=self.f[rd]^0x80000000
                elif fn==0x32:self.condition=x==y
                elif fn==0x34:self.condition=x<y
                elif fn==0x36:self.condition=x<=y
                else:raise AssertionError(('Unknown COP1',hex(self.pc),hex(w)))
            else:raise AssertionError(('Unknown COP1 transfer',hex(self.pc),hex(w)))
        else:super().plain(w)
        self.r[0]=0
def execute(data,words,primary,secondary,widgets,current,x,y,direction,guard):
    machine=Machine(data,words);machine.zero(0x10bb000,44);machine.store(0x10bb028,4,current)
    for bank,entries in enumerate((primary,secondary)):
        array=0x2100000+bank*0x10000;descriptor=0x10bb000+20*bank
        machine.store(descriptor,4,array);machine.store(descriptor+12,4,len(entries))
        for n,e in enumerate(entries):
            for k,value in enumerate((e.widget,e.flags,e.left,e.right,e.up,e.down,e.gate)):machine.store(array+n*28+k*4,4,value)
    table=0x2200000;machine.zero(table,0x120)
    for off,target in((0x90,0x3000020),(0x9c,0x3000010),(0x104,0x3000030)):machine.store(table+off,4,target)
    for handle in widgets:machine.store(handle+0x4c,4,table)
    def api(target):
        handle=machine.r[4]&0xffffffff;widget=widgets[handle]
        if target==0x3000010:kind='position';values=(widget.x,widget.y)
        elif target==0x3000020:kind='size';values=(widget.width,widget.height)
        elif target==0x3000030:kind='opacity';values=(widget.opacity,)
        else:raise AssertionError(('Unexpected external boundary',hex(target)))
        machine.trace.append((kind,handle));machine.store(machine.r[5],4,values[0])
        if len(values)==2:machine.store(machine.r[6],4,values[1])
    machine.api=api;output=0x2300000;machine.store(output,4,0x13572468);machine.store(output+4,4,0x24681357)
    result,count=machine.invoke(0x106c98,x,y,direction,int(guard),output)
    point=(signed(machine.load(output,4),32),signed(machine.load(output+4,4),32))
    assert machine.load(0x10bb028,4)==current
    return result,point,machine.trace,machine.ratios,count,machine.visited
