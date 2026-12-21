"""Bounded original cached-glyph R5900/COP2 instruction interpreter.

COP2 mnemonics are disassembled from the pinned words and checked byte-for-byte.
Floating arithmetic is binary32 host arithmetic, not full EE/VU flag/timing,
denormal, exceptional-value or undocumented multiply precision emulation.
"""
from pathlib import Path
import csv,json,re,struct,sys
HERE=Path(__file__).resolve().parent;FONT_DIR=HERE.parent/'font_recovery'
sys.path.insert(0,str(FONT_DIR))
from test_upload import Upload,Font,FONT,RENDERER,PACKET,RECORD,BUFFER,MASK,signed
from test_controller import bits,flt,f32

def source():
    raw=(FONT_DIR/'source/0018b9b8.bin').read_bytes()
    import hashlib
    row=next(r for r in json.loads((FONT_DIR/'source_evidence.json').read_text())['functions']if r['address']==0x18b9b8)
    assert hashlib.sha256(raw).hexdigest()==row['sha256']
    words=dict(zip(range(0x18b9b8,0x18b9b8+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
    assembly={}
    for row in csv.reader((FONT_DIR/'export_03/instructions.tsv').read_text().splitlines(),delimiter='\t'):
        try:a=int(row[0],16)
        except ValueError:continue
        if a in words:
            w=int.from_bytes(bytes.fromhex(row[1]),'little');assert w==words[a]
            text=row[2].lstrip('_')
            if w in assembly:assert assembly[w]==text or w>>26!=0x12
            assembly[w]=text
    return words,assembly

class GeometryMachine(Upload):
    def __init__(self,program,assembly,raw):
        super().__init__(program,raw);self.assembly=assembly;self.vf=[[0]*4 for _ in range(32)];self.vf[0][3]=bits(1);self.acc=[0]*4;self.q=bits(0)
    def run(self):
        pc=self.base
        while pc in self.words:
            assert self.steps<30000,hex(pc)
            self.pc=pc;w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31
            if op in(4,5,0x14,0x15,1,6,7)or(op==0x11 and rs==8):
                self.steps+=1;likely=op in(0x14,0x15)
                if op in(4,0x14):take=self.r[rs]==self.r[rt]
                elif op in(5,0x15):take=self.r[rs]!=self.r[rt]
                elif op==1:assert rt in(0,1);take=(signed(self.r[rs],64)<0)==(rt==0)
                elif op==6:take=signed(self.r[rs],64)<=0
                elif op==7:take=signed(self.r[rs],64)>0
                else:assert rt in(0,1,2,3);take=self.condition==bool(rt&1);likely=bool(rt&2)
                if take or not likely:self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op in(2,3):
                self.steps+=1;target=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
                if op==3:self.r[31]=pc+8
                self.plain(self.words[pc+4])
                if target in self.words:pc=target
                else:self.api(target);pc+=8
            elif op==0 and(w&63)==8:
                self.steps+=1;target=self.r[rs];self.plain(self.words[pc+4]);pc=target
            else:self.plain(w);pc+=4
        return pc
    def plain(self,w):
        op,rs,rt,rd,sa,fn=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>6)&31,w&63
        address=(self.r[rs]+signed(w&65535,16))&MASK
        if op==0x12:
            self.steps+=1
            if rs==5:self.vf[rd]=[(self.r[rt]>>(32*i))&0xffffffff for i in range(4)]
            elif rs==1:self.r[rt]=sum(x<<(32*i)for i,x in enumerate(self.vf[rd]))
            else:self.vector(self.assembly[w])
        elif op in(0x36,0x3e):
            self.steps+=1
            if op==0x36:self.vf[rt]=[self.load(address+4*i,4)for i in range(4)]
            else:
                for i,v in enumerate(self.vf[rt]):self.store(address+4*i,4,v)
        elif op==0x1c and fn==0x29 and sa==0x12:
            self.steps+=1;self.r[rd]=self.r[rs]|self.r[rt] # POR 128 bits.
        elif op==8:self.steps+=1;self.r[rt]=signed(self.r[rs]+signed(w&65535,16),32)&MASK
        elif op==0x11 and rs==20 and fn==0x20:self.steps+=1;self.f[sa]=bits(float(signed(self.f[rd],32)))
        elif op==0x11 and rs==16 and fn in(3,6,7,0x34):
            self.steps+=1;x,y=flt(self.f[rd]),flt(self.f[rt])
            if fn==3:self.f[sa]=bits(f32(x/y))
            elif fn==6:self.f[sa]=self.f[rd]
            elif fn==7:self.f[sa]=self.f[rd]^0x80000000
            else:self.condition=x<y
        else:super().plain(w)
        self.r[0]=0;self.vf[0]=[0,0,0,bits(1)]
    def vector(self,text):
        if text=='vwaitq':return
        if text.startswith('vdiv '):
            match=re.fullmatch(r'vdiv Q,vf(\d+)([xyzw]),vf(\d+)([xyzw])',text);assert match,text
            a,ac,b,bc=match.groups();self.q=bits(f32(flt(self.vf[int(a)]['xyzw'.index(ac)])/flt(self.vf[int(b)]['xyzw'.index(bc)])));return
        match=re.fullmatch(r'(\w+)\.([xyzw]+) (ACC|vf\d+),vf(\d+)(?:,vf(\d+)|,Q)?',text);assert match,text
        name,mask,dest,src,right=match.groups();a=self.vf[int(src)][:];b=self.vf[int(right)][:]if right else None
        target=self.acc if dest=='ACC'else self.vf[int(dest[2:])];oldacc=self.acc[:]
        for i,c in enumerate('xyzw'):
            if c not in mask:continue
            x=flt(a[i]);y=flt(b['xyzw'.index(name[-1])])if b and name[-1]in'xyzw'else flt(b[i])if b else flt(self.q)
            if name.startswith('vftoi'):
                value=f32(x*(1<<int(name[5:])));word=bits(value)
                target[i]=(0x80000000 if word>>31 else 0x7fffffff)if(word&0x7f800000)>=0x4f000000 else int(value)&0xffffffff
            elif name.startswith('vmadd'):target[i]=bits(f32(flt(oldacc[i])+f32(x*y)))
            elif name.startswith('vmul'):target[i]=bits(f32(x*y))
            elif name.startswith('vadd'):target[i]=bits(f32(x+y))
            elif name.startswith('vsub'):target[i]=bits(f32(x-y))
            elif name=='vmini':target[i]=bits(min(x,y))
            elif name=='vmax':target[i]=bits(max(x,y))
            else:raise AssertionError(text)

def execute(program,assembly,raw,g,c,capacity=40):
    m=GeometryMachine(program,assembly,raw)
    for off,value in[(0x37c,RECORD),(0x388,PACKET),(0x384,capacity),(0x2c4,1),(0x2c0,0),(0x2c8,c['override'])]:m.store(RENDERER+off,4,value)
    for off,value in[(0x35e,c['cw']),(0x360,c['ch']),(0x364,128),(0x368,c['tw']),(0x36a,c['th'])]:m.store(RENDERER+off,2,value)
    for i,v in enumerate((g.index+0x20,1,c['slot'],0,FONT+g.face,FONT+g.bitmap,FONT+g.metrics_offset,0)):m.store(RECORD+4*i,4,v)
    for i,v in enumerate((BUFFER,BUFFER,0,0,0,0)):m.store(PACKET+4*i,4,v)
    for off,values in[(0,c['projection']),(0x2d0,c['glyph']),(0x320,c['position']),(0x310,c['color']),(0x2cc,[c['extra']])]:
        for i,v in enumerate(values):m.store(RENDERER+off+4*i,4,bits(v))
    result,n=m.invoke(0x18b9b8,RENDERER,g.index+0x20)
    end=m.load(PACKET,4);packet=bytes(m.load(BUFFER+i,1)for i in range(end-BUFFER))
    if result==-1:assert end==BUFFER;return [0],n
    assert result==0 and len(packet)==640,(result,len(packet))
    tag=struct.pack('<QQ',0x302ec0000000800c,0x512);start=packet.find(tag);assert start>=0
    # A+D CLAMP record precedes the aligned primitive GIF tag.
    assert packet[40:48]==struct.pack('<Q',8)
    clamp=struct.unpack_from('<Q',packet,32)[0]
    vertices=struct.unpack_from('<144I',packet,start+16)
    result=[1,clamp,0x302ec0000000800c,0x512]+[m.load(RENDERER+0x320+4*i,4)for i in range(4)]+list(vertices)
    return result,n
