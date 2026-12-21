from pathlib import Path
import csv,importlib.util,sys
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE.parent/'text_layout_contract'))
spec=importlib.util.spec_from_file_location('draw_text_base',HERE.parent/'text_layout_contract/original.py');base=importlib.util.module_from_spec(spec);sys.modules[spec.name]=base;spec.loader.exec_module(base)
from navigation_model import flt,bits
# Use a uniquely named import: frozen text's module named source is already loaded.
spec=importlib.util.spec_from_file_location('draw_source',HERE/'source.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
STATE=base.STATE;TEXT=base.TEXT;OUTPUT=base.OUTPUT;OBJ=0x2550000
ALL=source.listing()[0]
RANGES=((0x1005a0,0x100718),(0x152a54,0x152a94),(0x1546b4,0x1547b4),(0x17f4a0,0x17f500),(0x17f538,0x17f550))
class Machine(base.Machine):
    def __init__(self,font):
        super().__init__(font);merged=dict(self.words);merged.update(ALL)
        self.draw_words={a:w for a,w in merged.items()if any(lo<=a<hi for lo,hi in RANGES)}
        self.words=self.draw_words;self.events=[];self.draw_return=1;self.packet_end=0x2600200
        self.api=self.service
    def service(self,a):
        if a==0x190ae8:self.events.append(('packet_begin',self.r[4]&0xffffffff,self.r[5]&0xffffffff));return
        if a==0x17f728:
            text=[];p=self.r[4]&0xffffffff
            for i in range(4096):
                b=self.load(p+i,1)
                if not b:break
                text.append(b)
            else:raise AssertionError('Unbounded service text')
            self.events.append(('draw',p,bytes(text).hex(),self.r[5]&0xffffffff,self.r[6]&0xffffffff,
                self.load(STATE+0x58,4),self.load(STATE+0x3c,4),self.load(STATE+0x60,4),self.load(STATE+0x64,4)))
            self.r[2]=self.draw_return&((1<<64)-1);return
        if a==0x190bb8:self.events.append(('packet_finish',self.r[4]&0xffffffff,self.r[5]&0xffffffff));return
        if a==0x190b08:self.events.append(('packet_end',self.r[4]&0xffffffff));self.r[2]=self.packet_end;return
        if a==0x171828:self.events.append(('queue',self.r[4]&0xffffffff));return
        raise AssertionError(('Unmodelled draw service',hex(a)))
    def setup(self):
        super().setup();self.store(0x502888,4,0x2600000);self.store(0x503904,4,0x2600000)
        self.store(0x10dd70c,4,0x1005a0)
    def invoke_draw(self,raw,scale,x,y,spacing,start,count,result=1,wrapper=True):
        self.write(TEXT,raw);self.events=[];self.draw_return=result;self.f[12]=scale
        before=self.bytes(TEXT,len(raw));ret,n=self.invoke(0x152a54 if wrapper else 0x1005a0,x,y,spacing,start,count,TEXT)
        assert self.bytes(TEXT,len(raw))==before,'Source temporary terminator was not restored'
        return ret,self.events[:],n
