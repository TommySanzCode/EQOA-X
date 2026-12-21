"""Original text code with bounded binary32/VU arithmetic; not full PS2 emulation."""
from pathlib import Path
import importlib.util,sys,re
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
sys.path.insert(0,str(HERE.parent/'initial_composition_contract'))
composition=module('text_composition_machine',HERE.parent/'initial_composition_contract/original_runner.py')
sys.path.insert(0,str(HERE.parent/'font_geometry'))
geometry=module('text_geometry_machine',HERE.parent/'font_geometry/original.py')
sys.path.insert(0,str(HERE))
from source import listing
from navigation_model import bits,flt,signed
SOURCE=listing()
FONT=0x2800000;STATE=0x2500000;RENDERER=0x2510000;CACHE=0x2520000;TEXT=0x2530000;OUTPUT=0x2540000
class Machine(composition.Machine):
    def __init__(self,font):
        data,words,assembly,_,_=SOURCE
        composition.base.Machine.__init__(self,data,words)
        self.assembly=assembly;self.events=[];self.font=font
        self.vf=[[0]*4 for _ in range(32)];self.vf[0][3]=bits(1.);self.acc=[0]*4;self.q=0
    def load(self,a,n):
        a&=0xffffffff
        if FONT<=a and a+n<=FONT+len(self.font):return int.from_bytes(self.font[a-FONT:a-FONT+n],'little')
        return super().load(a,n)
    def vector(self,text):
        match=re.fullmatch(r'vmr32\.([xyzw]+) vf(\d+),vf(\d+)',text)
        if match:
            mask,d,s=match.groups();src=self.vf[int(s)][:]
            for i,c in enumerate('xyzw'):
                if c in mask:self.vf[int(d)][i]=src[(i+1)%4]
        else:geometry.GeometryMachine.vector(self,text)
    def plain(self,w):
        op,rs,rt,rd,sa,fn=w>>26,w>>21&31,w>>16&31,w>>11&31,w>>6&31,w&63
        if op==0x12:
            self.steps+=1
            if rs==5:self.vf[rd]=[(self.r[rt]>>(32*i))&0xffffffff for i in range(4)]
            elif rs==1:self.r[rt]=sum(v<<(32*i)for i,v in enumerate(self.vf[rd]))
            else:self.vector(self.assembly[w])
        elif op in(0x36,0x3e):
            self.steps+=1;a=(self.r[rs]+((w&65535)-65536 if w&32768 else w&65535))&0xffffffff
            if op==0x36:self.vf[rt]=[self.load(a+4*i,4)for i in range(4)]
            else:
                for i,v in enumerate(self.vf[rt]):self.store(a+4*i,4,v)
        elif op==0x1c and fn==0x29 and sa==0x12:
            self.steps+=1;self.r[rd]=self.r[rs]|self.r[rt]
        elif op in(0x1a,0x1b,0x2c,0x2d):
            self.steps+=1;a=(self.r[rs]+((w&65535)-65536 if w&32768 else w&65535))&0xffffffff
            b=self.r[rt];mask=(1<<64)-1
            if op==0x1a:
                n=(a&7)+1;shift=(8-n)*8;self.r[rt]=((b&((1<<shift)-1))|(self.load(a&~7,n)<<shift))&mask
            elif op==0x1b:
                n=8-(a&7);self.r[rt]=(b&(mask^((1<<(n*8))-1)))|self.load(a,n)
            elif op==0x2c:
                n=(a&7)+1;self.store(a&~7,n,b>>((8-n)*8))
            else:self.store(a,8-(a&7),b)
        elif op==0x11 and rs==16 and fn==0x24:
            # Reference model: pinned PCSX2 FPU.cpp CVT_W uses truncation,
            # independently of FCR31. Restrict to finite signed32 input here.
            self.steps+=1;x=flt(self.f[rd]);assert -2147483648<=x<2147483648
            self.f[sa]=int(x)&0xffffffff
        else:super().plain(w)
        self.r[0]=0;self.vf[0]=[0,0,0,bits(1.)]
    def setup(self):
        self.zero(STATE,0x1000);self.zero(RENDERER,0x1000);self.zero(CACHE,0x1000)
        self.store(0x503710,4,STATE);self.store(0x502880,4,RENDERER)
        self.store(STATE+4,4,RENDERER)
        self.store(RENDERER+0x380,4,FONT);self.store(RENDERER+0x37c,4,CACHE)
        self.store(CACHE+8,4,0);self.store(RENDERER+0x394,4,0x17f99c)
        self.store(STATE+0x54,4,bits(1.));self.store(STATE+0x58,4,bits(1.))
        self.store(STATE+0x18,4,1)
        import struct
        h0,h1,h2=struct.unpack_from('<3h',self.font,0x50)
        self.store(STATE+0xc,4,h2);self.store(STATE+0x10,4,h0);self.store(STATE+0x14,4,h0-h1)
        self.store(0x50288c,4,bits(-1.));self.store(0x502890,4,0x7fffffff)
        self.store(0x10dd6f4,4,0x1003c8);self.store(0x10dd6f0,4,0x100318)
    def measure(self,text,scale,spacing=0):
        self.write(TEXT,text+b'\0');self.zero(OUTPUT,16);self.f[12]=scale
        result,n=self.invoke(0x1003c8,spacing,TEXT,OUTPUT)
        return [self.load(OUTPUT+4*i,4)for i in range(4)],n
