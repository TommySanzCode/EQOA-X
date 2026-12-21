"""Run the initial constructor and its nested original wrappers together."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'initial_composition_contract'))
from original_runner import Machine as Parent
from source_tools import get
ROOT=0x2100000
RANGES=((0x136458,0x136700),(0x10f140,0x10ff00),(0x1102f8,0x1104d0),
        (0x170638,0x1706ac),(0x170d48,0x171700),(0x179748,0x179900),(0x1a00b0,0x1a01c0))
COLORS={0x12,0x16,0x5c,0x5d,0x60,0x61,0x62,0x65}
class Machine(Parent):
    def __init__(self):
        super().__init__(include=RANGES);self.nodes=[];self.api=self.service
    def resolve(self,key,value):
        return dict(key=key,color=self.bytes(value,16).hex())if key in COLORS else dict(key=key,value=value)
    def service(self,a):
        if a in(0x161d24,0x166958,0x1513b4):
            ident=0x2400000+len(self.nodes)*0x1000
            props=[self.resolve(k,v)for k,v in self.props(self.r[6],self.r[7])]
            node=dict(id=ident,factory=a,parent=self.r[4]&0xffffffff,name=self.r[5]&0xffffffff,properties=props)
            self.nodes.append(node);self.events.append(dict(kind='create',node=len(self.nodes)-1));self.r[2]=ident
        elif a==0x11b760:
            key=self.r[4]&0xffffffff;self.events.append(dict(kind='dictionary',key=key));self.r[2]=0x3000000+key*256
        elif a==0x14b1a8:self.events.append(dict(kind='tail',id=self.r[4]&0xffffffff))
        elif a==0x14cfb8:self.events.append(dict(kind='hide',id=self.r[4]&0xffffffff))
        elif a==0x14c93c:self.events.append(dict(kind='properties',id=self.r[4]&0xffffffff,properties=[self.resolve(k,v)for k,v in self.props(self.r[5],self.r[6])]))
        elif a==0x14ca54:self.events.append(dict(kind='event',id=self.r[4]&0xffffffff,event=self.r[5]&0xffffffff,callback=self.r[6]&0xffffffff,value=self.r[7]&0xffffffff))
        elif a==0x10db58:self.events.append(dict(kind='help',id=self.r[4]&0xffffffff,text=self.r[5]&0xffffffff))
        elif a==0x137358:self.events.append(dict(kind='common_helpers_hidden'))
        else:raise AssertionError(('Unmodelled scene construction service',hex(a)))
    def build(self,flags=0,body=0x3f2e147a,title=0x3f1930bd,colors=None):
        self.nodes=[];self.events=[];self.store(0x1b8d2c,4,ROOT);self.store(0x1b6104,4,flags);self.zero(0x10c7508,0x50)
        self.zero(0x1b6b60,0x220)
        for src,dst,n in((0x4f8820,0x1b6b60,32),(0x4f8870,0x1b6bc0,16),(0x4f8980,0x1b6d10,64)):self.write(dst,get(self.data,src,n))
        focus=bytearray(get(self.data,0x4f8860,16));focus[3::4]=bytes([128]*4);self.write(0x1b6bb0,focus)
        if colors is not None:
            assert len(colors)==96
            self.write(0x1b6bc0,colors[:16]);self.write(0x1b6bb0,colors[16:32]);self.write(0x1b6d10,colors[32:])
        self.store(0x1b6d70,4,body);self.store(0x1b6d74,4,title)
        _,steps=self.invoke(0x136458)
        return dict(nodes=self.nodes,events=self.events,handles=[self.load(0x10c7508+4*i,4)for i in range(20)],original_instructions=steps)
