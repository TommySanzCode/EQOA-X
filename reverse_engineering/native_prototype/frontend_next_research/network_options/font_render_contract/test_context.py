"""Selected original NTGUI register/context instructions versus explicit contracts.

System display state and widget inputs are controlled values. No GPU, display
interrupt, widget engine, cache upload, or rasterization is emulated here.
"""
import itertools,json,random,struct,sys
from pathlib import Path
from source_tools import HERE,ROOT,original,offset,sha
GEOMETRY=HERE.parent/'font_geometry'
sys.path.insert(0,str(GEOMETRY))
from original import GeometryMachine,MASK,signed,bits
GP=0x50a7f0;OUTPUT=0x40000;WRAPPER=0x38000;PACKET=0x39000;BUFFER=0x50000
class Machine(GeometryMachine):
    def __init__(self,p,assembly):
        super().__init__(p,assembly,b'');self.r[28]=GP;self.visited=set()
    def plain(self,w):
        op,rs,rt,rd,fn=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,w&63
        if op==0 and fn in(0x24,0x26,0x27,0x2f):
            self.steps+=1
            value=self.r[rs]&self.r[rt]if fn==0x24 else self.r[rs]^self.r[rt]if fn==0x26 else ~(self.r[rs]|self.r[rt])if fn==0x27 else self.r[rs]-self.r[rt]
            self.r[rd]=value&MASK;self.r[0]=0
        elif op==0 and fn==0x34:
            self.steps+=1;assert self.r[rs]!=self.r[rt],('unhandled source trap',hex(self.pc))
        elif op==0 and fn==6:
            self.steps+=1;self.r[rd]=signed((self.r[rt]&0xffffffff)>>(self.r[rs]&31),32)&MASK;self.r[0]=0
        else:super().plain(w)
def program(addresses):
    proof=json.loads((HERE/'source_evidence.json').read_text());p={};assembly={};original_bytes=original()
    for address in addresses:
        row=next(r for r in proof['functions']if r['address']==address);raw=(HERE/'source'/f'{address:08x}.bin').read_bytes();assert sha(raw)==row['sha256']
        listing=(HERE/'source'/f'{address:08x}.instructions.tsv').read_bytes();assert sha(listing)==row['instructions_sha256']
        for line in listing.decode().splitlines()[1:]:
            a,raw,text=line.split('\t');a=int(a,16);raw=bytes.fromhex(raw);pos=offset(original_bytes,a,len(raw))
            assert raw==original_bytes[pos:pos+len(raw)];w=int.from_bytes(raw,'little');p[a]=w;assembly[w]=text.lstrip('_')
    return p,assembly
def state(m,interlace=1,mode=2,ffmd=0):
    for i,v in enumerate((interlace,mode,ffmd,0,0,0,0,0)):m.store(0x35e050+i*2,2,v)
def framebuffer(psm,w,h,interlace,ffmd):return ((w+63)//64)*((h+(63 if psm&2 else 31))//(64 if psm&2 else 32))*(1 if interlace==1 and ffmd==0 else 2)
def draw_expected(psm,w,h,depth,zpsm,seed,interlace=1,ffmd=0):
    return [(((w+63)//64)&63)<<16|(psm&15)<<24,0x4c,
        framebuffer(psm,w,h,interlace,ffmd)|(zpsm&15)<<24|(0x100000000 if depth==0 else 0),0x4e,
        ((2048-w//2)<<4)|((2048-h//2)<<36),0x18,(w-1)<<16|(h-1)<<48,0x40,
        seed[8]|1,0x1a,seed[10]|1,0x46,(seed[12]|1)if psm&2 else(seed[12]&~1),0x45,
        0x30000 if depth==0 else(depth&3)<<17|0x10000,0x47]
def draw_tests():
    p,a=program((0x18d660,0x18d598,0x18d0a0));steps=cases=words=0;rng=random.Random(0x18d660)
    actual=None
    for psm,w,h,depth,zpsm,interlace,ffmd in itertools.product((0,1,2),(320,640),(224,448,512),(0,2,3),(0x31,0x32),(0,1),(0,1)):
        for seed in([0]*16,[rng.getrandbits(64)for _ in range(16)]):
            m=Machine(p,a);state(m,interlace,2,ffmd)
            for i,v in enumerate(seed):m.store(OUTPUT+i*8,8,v)
            result,n=m.invoke(0x18d660,OUTPUT,psm,w,h,depth,zpsm);steps+=n;cases+=1
            got=[m.load(OUTPUT+i*8,8)for i in range(16)];expected=draw_expected(psm,w,h,depth,zpsm,seed,interlace,ffmd)
            assert result==8 and got==expected,(psm,w,h,depth,zpsm,interlace,ffmd,got,expected);words+=16
            if(psm,w,h,depth,zpsm,interlace,ffmd)==(0,640,448,2,0x31,1,0)and not any(seed):actual=got
    return cases,steps,words,actual
def texture_defaults_tests():
    p,a=program((0x18ded8,));steps=cases=words=0
    for value in(0,1,-1,32767,-32768):
        m=Machine(p,a);result,n=m.invoke(0x18ded8,OUTPUT,value);steps+=n;cases+=1
        got=[m.load(OUTPUT+i*8,8)for i in range(8)]
        assert result==4 and got==[0x44,0x42,value&MASK,0x49,0x810000807f,0x3b,0,0x4a];words+=8
    return cases,steps,words
def viewport_tests():
    p,a=program((0x171d00,));steps=cases=words=0
    for w,h,x,y,field,mode,callback in itertools.product((320,640),(224,448,512),(2048,2032),(2048,2064),(0,1),(0,1),(0,1)):
        m=Machine(p,a)
        for addr,v in((0x1cb6a8,mode),(0x1cb6c0,w),(0x1cb6c4,h),(0x1cb6c8,x),(0x1cb6cc,y),(0x1cb6d0,field)):m.store(addr,4,v)
        calls=[]
        def api(t):assert t==0x1717b8,hex(t);calls.append(t);m.r[2]=callback
        m.api=api;_,n=m.invoke(0x171d00,OUTPUT,OUTPUT+4,OUTPUT+8);steps+=n;cases+=1
        offset=(1-field if callback else field)if mode==1 else 0
        expected=[(x-w//2)*16,(y-h//2)*16+offset*8,offset]
        assert [m.load(OUTPUT+i*4,4)for i in range(3)]==expected
        assert m.load(0x1cb6d4,4)==1 and len(calls)==int(mode==1);words+=4
    return cases,steps,words
def display_tests():
    p,a=program((0x18d160,0x18d0a0));cases=steps=words=0;initial=None
    for psm,w,h,interlace,mode,ffmd,dx,dy in itertools.product((0,2),(320,640),(224,448,512),(0,1),(2,3),(0,1),(0,3),(0,5)):
        m=Machine(p,a);state(m,interlace,mode,ffmd);_,n=m.invoke(0x18d160,OUTPUT,psm,w,h,dx,dy);steps+=n;cases+=1
        magnification=(w+2559)//w
        x=(636 if mode==2 else 656)+dx*magnification
        y=(50 if mode==2 else 72)if interlace else(25 if mode==2 else 36)
        height=h*2 if interlace and ffmd else h
        smode=2 if not interlace else 1 if not ffmd else 3
        expected=[0x66,smode,((w+63)//64)<<9|(psm&15)<<15,
            (magnification-1)<<23|(magnification*w-1)<<32|(x&4095)|((y+dy)&4095)<<12|(height-1)<<44,0]
        actual=[m.load(OUTPUT+i*8,8)for i in range(5)];assert actual==expected,(actual,expected);words+=5
        if(psm,w,h,interlace,mode,ffmd,dx,dy)==(0,640,448,1,2,0,0,0):initial=actual
    return cases,steps,words,initial
def container_tests():
    p,a=program((0x1507ec,));cases=steps=words=0;rng=random.Random(0x1507ec)
    for bank,field,selector,screen_h,translation,top,bottom in itertools.product((0,1),(0,1),(0,1),(448,512),(0,1200),(0,123),(1400,5000)):
        m=Machine(p,a);base=0x60000;packet=base+bank*0xa0+(0x640 if selector else 0x690);saved_x=27648;saved_y=29184
        x=27376;before=rng.getrandbits(64)
        for addr,v in((base+0x4ec,bank),(base+0x82c,translation),(base+0x834,top),(base+0x83c,bottom),(GP-0x78f0,field),(GP-0x78dc,screen_h),(GP-0x78c8,selector),(GP-0x78d8,saved_x),(GP-0x78d4,saved_y)):m.store(addr,4,v)
        m.store(packet+0x10,2,x);m.store(packet+0x20,8,before)
        _,n=m.invoke(0x1507ec,base);steps+=n;cases+=1
        y=((2048-screen_h//2)*16-signed(translation,16)+(8 if field else 0))&65535
        scissor=before&0xf800f800ffffffff|(((top+field*8)>>4)&2047)<<32|((((bottom+field*8+7)>>4)-1)&2047)<<48
        actual=[m.load(packet+0x14,2),m.load(base+bank*0x50+0x794,2),m.load(base+0x85c,4),m.load(base+0x860,4),m.load(GP-0x78d8,4),m.load(GP-0x78d4,4),m.load(packet+0x20,8)]
        assert actual==[y,y,saved_x,saved_y,x,y,scissor],(actual,[y,y,saved_x,saved_y,x,y,scissor]);words+=7
    return cases,steps,words
def color_tests():
    p,a=program((0x154590,));bridge,ba=program((0x100548,0x17f598));cases=steps=words=0
    class ObservedColor(Exception):pass
    for opacity,alpha in itertools.product(range(256),(0,64,125,128,255)):
        m=Machine(p,a);base=0x60000;m.base=0x154590;m.r[4]=base
        supplied=bytes(v for i in range(4)for v in((17+i*31)&255,(231-i*41)&255,(83+i*29)&255,(alpha+i*17)&255))
        m.store(base+0x618,4,opacity)
        for i,v in enumerate(supplied):m.store(base+0x9c0+i,1,v)
        seen=[]
        def api(t):
            assert t==0x1529ac,hex(t);seen.append(bytes(m.load(m.r[4]+i,1)for i in range(16)));raise ObservedColor()
        m.api=api
        try:m.run();assert False,'Color callback not reached'
        except ObservedColor:pass
        expected=bytes(v if i%4!=3 else(opacity*v)//255 for i,v in enumerate(supplied));assert seen==[expected]
        steps+=m.steps;cases+=1;words+=16
        # Execute the actual configured bridge and conversion on all four
        # records; only the first RGBA record reaches the uniform PFont color.
        b=Machine(bridge,ba);b.store(GP-0x70e0,4,WRAPPER)
        for i,v in enumerate(expected):b.store(OUTPUT+i,1,v)
        _,n=b.invoke(0x100548,OUTPUT);steps+=n
        assert [b.load(WRAPPER+0x70+i*4,4)for i in range(4)]==[bits(v/128)for v in expected[:4]];words+=4
    return cases,steps,words
def font_prefix_tests():
    p,a=program((0x17f728,0x190b08,0x190b60,0x190c68,0x190cf0,0x190e58,0x190d08,0x190cc0,0x190db0))
    raw=original();steps=cases=words=0;ordered=None
    for old_state,result,capacity in itertools.product((0,1,-1),(0,1,-1),(3,4,512)):
        m=Machine(p,a);m.store(GP-0x70e0,4,WRAPPER);m.store(GP-0x70d4,4,old_state)
        m.store(WRAPPER+4,4,0x36000)
        for i,v in enumerate((BUFFER,BUFFER,0,0,0,0)):m.store(PACKET+i*4,4,v)
        pos=offset(raw,0x4fee40,16)
        for i,v in enumerate(raw[pos:pos+16]):m.store(0x4fee40+i,1,v)
        calls=[]
        def api(t):
            calls.append(t)
            if t==0x1804a8:m.r[2]=capacity
            elif t in(0x180e6c,0x18a858,0x18a870,0x18a888,0x18a878,0x18a890):pass
            elif t in(0x18c7f8,0x18c830):m.r[2]=result&MASK
            elif t==0x1a01c0:pass
            else:raise AssertionError(('unmapped font service',hex(t)))
        m.api=api;r,n=m.invoke(0x17f728,0x37000,PACKET,0x300000);steps+=n;cases+=1
        if capacity<=3:
            assert calls==[0x1804a8]and r==1 and m.load(PACKET,4)==BUFFER;continue
        packet=bytes(m.load(BUFFER+i,1)for i in range(m.load(PACKET,4)-BUFFER))
        # Full original packet-building helpers execute. The font/cache call is
        # observed only after their ordered A+D TEST and ALPHA words are complete.
        assert len(packet)==64,len(packet)
        values=struct.unpack_from('<4Q',packet,32)
        assert values==(0,0x47,0x44,0x42),values;words+=4
        expected=[0x1804a8,0x180e6c,0x18a858,0x18a870,0x18a888,0x18c830 if old_state==1 else 0x18c7f8]
        if old_state!=1 and result==1:expected.append(0x1a01c0)
        if result!=-1:expected +=[0x18a878,0x18a890]
        assert calls==expected and r==(-1 if result==-1 else 1),(calls,expected,r)
        if old_state==0 and result==0 and capacity==512:ordered=dict(packet_hex=packet.hex(),calls=[hex(t)for t in calls])
    return cases,steps,words,ordered
def main():
    frozen={str(p):sha(p.read_bytes())for folder in('font_recovery','font_geometry','font_native')for p in(HERE.parent/folder).rglob('*')if p.is_file()and '__pycache__'not in str(p)}
    dc,ds,dw,context=draw_tests();tc,ts,tw=texture_defaults_tests();vc,vs,vw=viewport_tests();fc,fs,fw,ordered=font_prefix_tests()
    sc,ss,sw,display=display_tests();cc,cs,cw=container_tests();colc,cols,colw=color_tests()
    assert all(sha(Path(p).read_bytes())==digest for p,digest in frozen.items())
    report=dict(status='passed',draw_environment_cases=dc,texture_defaults_cases=tc,viewport_cases=vc,font_prefix_cases=fc,display_cases=sc,container_cases=cc,color_cases=colc,original_instructions=ds+ts+vs+fs+ss+cs+cols,compared_words=dw+tw+vw+fw+sw+cw+colw,mismatches=0,
        initial_draw_register_pairs=[[hex(context[i+1]),hex(context[i])]for i in range(0,len(context),2)],font_prefix=ordered,frozen_font_files_preserved=len(frozen),
        initial_display_fields=dict(zip(('PMODE','SMODE2','DISPFB2','DISPLAY2','BGCOLOR'),[hex(v)for v in display])),
        inputs={str(p.relative_to(ROOT)):sha(p.read_bytes())for p in[Path(__file__),HERE/'source_tools.py',HERE/'source_evidence.json',GEOMETRY/'original.py',HERE.parent/'font_recovery/test_upload.py',HERE.parent/'font_recovery/test_font.py']},
        limits='Pinned original register-building, viewport and font-prefix instructions with controlled owned inputs. Font setup/cache calls observed; no GPU, widget paint, driver interrupt, display scanout, or rasterizer execution.')
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
