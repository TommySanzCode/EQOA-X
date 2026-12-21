"""PF lookup/metrics and byte decoding versus actual original instruction slices."""
from pathlib import Path
import json,random,struct,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'battle_music'))
from test_waveform_contract import IOP
from test_controller import MASK,signed
from font_model import Font,next_utf8
from extract_assets import sha
SOURCE=HERE/'source';FONT=0x500000;RENDERER=0x30000;OUTPUT=0x31000;TEXT=0x32000
class Original(IOP):
    def __init__(self,program,raw=b''):
        super().__init__(0,program);self.font=raw
        self.api=lambda target:(_ for _ in ()).throw(AssertionError(('unmapped source target',hex(target))))
    def load(self,a,n):
        a&=0xffffffff
        if FONT<=a and a+n<=FONT+len(self.font):return int.from_bytes(self.font[a-FONT:a-FONT+n],'little')
        return super().load(a,n)
    def plain(self,w):
        op,rs,rt,rd=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31
        if op==0x21:
            self.steps+=1;self.r[rt]=signed(self.load((self.r[rs]+signed(w&65535,16))&MASK,2),16)&MASK;self.r[0]=0
        elif op==0 and(w&63)in(0x18,0x19):
            # R5900 MULT also writes rd; the reused IOP leaf has only HI/LO.
            super().plain(w)
            if rd:self.r[rd]=self.lo
        elif op==0x1c and(w&63)==2:
            self.steps+=1;value=signed(self.r[rs],32)*signed(self.r[rt],32);self.r[rd]=signed(value,32)&MASK;self.lo=signed(value,32)&MASK;self.hi=signed(value>>32,32)&MASK;self.r[0]=0
        else:super().plain(w)
    def invoke(self,address,*args):
        self.base=address;self.steps=0;self.r[29]=0x20000;self.r[31]=0xfffffffc
        for i,v in enumerate(args):self.r[4+i]=v&MASK
        result=self.run();assert result==0xfffffffc,hex(result)
        return signed(self.r[2],32),self.steps
def program():
    evidence=json.loads((HERE/'source_evidence.json').read_text());out={}
    for address in(0x18a670,0x18caa0,0x18cb28,0x18cbc8):
        row=next(r for r in evidence['functions']if r['address']==address);raw=(SOURCE/(f'{address:08x}.bin')).read_bytes();assert sha(raw)==row['sha256']
        out.update(zip(range(address,address+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
    return out
def main():
    p=program();steps=cases=0;summary=[];rng=random.Random(0x18a670)
    assets=json.loads((HERE/'asset_evidence.json').read_text())['assets']
    for filename in('JAPANESE.PF','EUROPEAN.PF'):
        raw=(HERE/'assets'/filename).read_bytes();assert sha(raw)==next(r['sha256']for r in assets if r['disc_path'].endswith(filename))
        font=Font(raw);m=Original(p,raw);m.store(RENDERER+0x380,4,FONT)
        codes=set(range(256));codes.update(rng.randrange(0x110000)for _ in range(2000));codes.update((0xd818,-1,0x7fffffff))
        for face in font.faces:
            for start,end,_,_ in font.ranges(face):codes.update((start-1,start,start+1,end-1,end,end+1))
        # Every mapped code in every real face, not just the visible English subset.
        for face in font.faces:
            for start,end,_,_ in font.ranges(face):
                for code in range(start,end+1):
                    if font.lookup(code)is not None:codes.add(code)
        found=missing=0
        for code in sorted(codes):
            for i in range(4):m.store(OUTPUT+4*i,4,0x55555555+i)
            result,n=m.invoke(0x18a670,RENDERER,code,OUTPUT);steps+=n;cases+=1;g=font.lookup(code)
            if g is None:assert result==-1 and[m.load(OUTPUT+4*i,4)for i in range(4)]==[0x55555555+i for i in range(4)],(filename,hex(code));missing+=1
            else:
                assert result==0 and[m.load(OUTPUT+4*i,4)for i in range(4)]==[FONT+g.face,FONT+g.bitmap,FONT+g.metrics_offset,0],(filename,hex(code),g)
                assert struct.unpack('<8h',m.font[g.metrics_offset:g.metrics_offset+16])==g.metrics;found+=1
        summary.append(dict(font=filename,found=found,missing=missing,faces=len(font.faces)))
    m=Original(p);utf_cases=0
    byte_cases=[bytes([x,0])for x in range(256)]+[s.encode()+b'\0'for s in('Network Settings','Test Connection ','é','日本語','😀')]
    byte_cases += [bytes(x)for x in[(0xc0,0x80,0),(0xed,0xa0,0x80,0),(0xf7,0xbf,0xbf,0xbf,0),(0xe1,0x20,0),(0xf0,0x80,0xc0,0)]]
    byte_cases += [bytes(rng.getrandbits(8)for _ in range(8))+b'\0'for _ in range(2000)]
    for raw in byte_cases:
        # Guard bytes make actual original reads defined for incomplete prefixes.
        raw+=b'\0'*4
        for i,b in enumerate(raw):m.store(TEXT+i,1,b)
        cursor=0
        for _ in range(len(raw)):
            m.store(RENDERER+0x390,4,TEXT+cursor);m.store(RENDERER+0x38c,4,TEXT)
            result,n=m.invoke(0x18cb28,RENDERER);expected,next_cursor=next_utf8(raw,cursor)
            assert result==expected and m.load(RENDERER+0x390,4)==TEXT+next_cursor,(raw,cursor,result,expected)
            steps+=n;cases+=1;utf_cases+=1
            if result<=0:break
            # The original rewind must restore the start of each just-read code.
            result,n=m.invoke(0x18cbc8,RENDERER);steps+=n;cases+=1
            assert result==0 and m.load(RENDERER+0x390,4)==TEXT+cursor,(raw,cursor)
            cursor=next_cursor
    out=HERE/'host';out.mkdir(exist_ok=True);report=dict(status='passed',cases=cases,instructions=steps,mismatches=0,fonts=summary,utf8_forward_cases=utf_cases,
        inputs={p.name:sha(p.read_bytes())for p in [Path(__file__),HERE/'font_model.py',HERE/'source_evidence.json',HERE/'asset_evidence.json']},
        limits='Actual original integer lookup/UTF-8 slices; raw PF assets and metrics. No VU geometry, palette rasterization, or native/emulator drawing claim.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
