from pathlib import Path
import ctypes as C,hashlib,json,os,random,struct,subprocess,sys
HERE=Path(__file__).resolve().parent;CONTRACT=HERE.parent/'text_layout_contract'
sys.path.insert(0,str(CONTRACT))
from original import Machine,RENDERER
from test_layout import original_layout
from measurement_model import Font
from navigation_model import bits,flt
KEYS='x y width height bias border left right top bottom pad_x pad_y horizontal vertical spacing mode truncate scale previous_x previous_y'.split()
def compile():
    out=HERE/'host';out.mkdir(exist_ok=True);compiler='C:/msys64/mingw64/bin/g++.exe';env=dict(os.environ);env['PATH']=str(Path(compiler).parent)+os.pathsep+env.get('PATH','')
    cmd=[compiler,'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-fstack-usage','-static-libgcc','-static-libstdc++','-shared',str(HERE/'text.cpp'),str(HERE/'bridge.cpp'),str(HERE.parent/'font_native/font.cpp'),'-o',str(out/'text.dll')]
    r=subprocess.run(cmd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/'compile.log').write_text(r.stdout);r.check_returncode()
    d=C.CDLL(str(out/'text.dll'));P=C.c_void_p;N=C.c_size_t
    d.text_measure.argtypes=[P,N,P,N,C.c_uint32,C.c_int32,P]
    d.text_layout.argtypes=[P,N,P,N,P,N,P,P]
    d.text_alias.argtypes=[P,N,P,N]
    d.layout_alias.argtypes=[P,N,P,N,P,N,P,C.c_uint32]
    return d
def buf(raw):return C.create_string_buffer(raw)
def fields(p):return(C.c_uint32*20)(*[p.get(k,1 if k in('mode','truncate','vertical')else 0)&0xffffffff for k in KEYS])
def sentinel(n):return(C.c_uint32*n)(*([0xa5a5a5a5]*n))
def main():
    d=compile();rng=random.Random(0x154988);cases=steps=values=failures=0
    for filename in('JAPANESE.PF','EUROPEAN.PF'):
        raw=(HERE.parent/'font_recovery/assets'/filename).read_bytes();fb=buf(raw);m=Machine(raw);m.setup()
        texts=[b'',b'Network Settings',b'Add Setting',b'Edit Setting',b'Delete Setting',b'Test Connection ']+[bytes([c])for c in range(32,127)]+[bytes(rng.randrange(32,127)for _ in range(rng.randrange(1,36)))for _ in range(80)]
        for text in texts:
            for scale in(0x3f2e147a,0x3f1930bd,0x3f1eb851):
                spacing=rng.choice((-33,-17,-1,0,15,16,33));tb=buf(text+b'\0');out=sentinel(2)
                expected,n=m.measure(text,scale,spacing);status=d.text_measure(fb,len(raw),tb,len(text)+1,scale,spacing,out)
                assert status==0 and list(out)==[int(flt(expected[i]))&0xffffffff for i in(3,1)],(filename,text,hex(scale),spacing,status,list(out),expected)
                cases+=1;steps+=n;values+=3
        print(json.dumps(dict(font=filename,measurement_cases=cases,original_instructions=steps)),flush=True)
        for i in range(260):
            text=rng.choice(texts[:6]+[b'Long Setting Name For Width Check'])+b'\0';tb=buf(text);eb=buf(b'...\0')
            p=dict(x=rng.randrange(-512,513),y=rng.randrange(-256,257),width=rng.choice((-100,0,20,400,1200,5000)),height=448,bias=rng.randrange(-16,17),border=rng.randrange(0,17),left=16,right=32,top=48,bottom=64,pad_x=rng.randrange(0,100),pad_y=16,horizontal=rng.choice((-1,0,1,2,3)),vertical=rng.choice((0,1,3,4,5)),spacing=rng.choice((-33,0,15,33)),mode=rng.choice((0,1,2)),scale=rng.choice((0x3f2e147a,0x3f1930bd,0x3f1eb851)),truncate=rng.randrange(2),previous_x=23,previous_y=-12)
            expected,events,n=original_layout(m,text,p);end_bounds,end_n=m.measure(b'...',p['scale'],p['spacing']);out=sentinel(10)
            status=d.text_layout(fb,len(raw),tb,len(text),eb,4,fields(p),out)
            wanted=expected+([*events[0],1]if events else[0,0,0])+[int(flt(end_bounds[3]))&0xffffffff]
            assert status==0 and list(out)==wanted,(filename,text,p,status,list(out),wanted)
            cases+=1;steps+=n+end_n;values+=11
        for text,scale,spacing,expected in((b'No NUL',0x3f800000,0,2),(b'A\tB\0',0x3f800000,0,2),(b'ABC\0',0x7fc00000,0,4),(b'ABC\0',0xbf800000,0,4),(b'ABC\0',0x3f800000,65537,4),(b'\x80\0',0x3f800000,0,2)):
            tb=buf(text);out=sentinel(2);status=d.text_measure(fb,len(raw),tb,len(text),scale,spacing,out)
            assert status==expected and list(out)==[0xa5a5a5a5]*2,(text,status,expected);failures+=1
        tb=buf(b'Alias check buffer\0'+bytes(40));before=bytes(tb);assert d.text_alias(fb,len(raw),tb,len(tb))==1 and bytes(tb)==before;failures+=1
        # Malformed font extent is reported before any output is published.
        out=sentinel(2);assert d.text_measure(fb,12,tb,len(tb),0x3f800000,0,out)==3 and list(out)==[0xa5a5a5a5]*2;failures+=1
        # Reject unsupported glyph geometry even when PF ownership is valid.
        modified=bytearray(raw);g=Font(raw).lookup(ord('A'));struct.pack_into('<h',modified,g.metrics_offset+12,-1)
        mb=buf(bytes(modified));ab=buf(b'A\0');out=sentinel(2)
        assert d.text_measure(mb,len(modified),ab,2,0x3f800000,0,out)==5 and list(out)==[0xa5a5a5a5]*2;failures+=1
        for scale in(0x7f800000,0xff800000,0x7fc01234):
            out=sentinel(2);assert d.text_measure(fb,len(raw),ab,2,scale,0,out)==4 and list(out)==[0xa5a5a5a5]*2;failures+=1
        eb=buf(b'...\0');out=sentinel(10);p=dict(x=1048577,width=400,height=400,scale=0x3f800000)
        assert d.text_layout(fb,len(raw),ab,2,eb,4,fields(p),out)==6 and list(out)==[0xa5a5a5a5]*10;failures+=1
        for scale,spacing in((0x40800000,-65536),(0x40800000,65536),(0,-65536),(0x3f800000,-17)):
            expected,n=m.measure(b'A B',scale,spacing);tb=buf(b'A B\0');out=sentinel(2)
            status=d.text_measure(fb,len(raw),tb,4,scale,spacing,out)
            assert status==0 and list(out)==[int(flt(expected[i]))&0xffffffff for i in(3,1)],(filename,hex(scale),spacing,status,list(out),expected)
            cases+=1;steps+=n;values+=3
        long_text=b'A'*4095+b'\0';tb=buf(long_text);out=sentinel(2)
        assert d.text_measure(fb,len(raw),tb,len(long_text),0x40800000,65536,out)==5 and list(out)==[0xa5a5a5a5]*2;failures+=1
        tb=buf(b'Alias\0'+bytes(58));eb=buf(b'...\0'+bytes(60));p=fields(dict(width=448,height=448,scale=0x3f800000))
        snapshots=[bytes(v)for v in(fb,tb,eb,p)]
        for where in range(4):
            assert d.layout_alias(fb,len(raw),tb,64,eb,64,p,where)==1
            assert [bytes(v)for v in(fb,tb,eb,p)]==snapshots;failures+=1
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_values=values,boundary_cases=failures,scope='Production native against complete original measurement/layout words; bounded finite binary32 model, valid printable UTF8 without formatting controls. Not PS2 FPU/pixel parity. Bridge excluded from Xbox object.')
    (HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
