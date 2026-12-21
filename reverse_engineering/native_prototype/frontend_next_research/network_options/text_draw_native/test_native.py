from pathlib import Path
import ctypes as C,hashlib,json,os,random,struct,subprocess,sys
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'text_draw_contract'
sys.path.insert(0,str(SOURCE))
from original_draw import Machine,STATE,TEXT,base
from navigation_model import bits,flt
def compile():
    out=HERE/'host';out.mkdir(exist_ok=True);compiler='C:/msys64/mingw64/bin/g++.exe';env=dict(os.environ);env['PATH']=str(Path(compiler).parent)+os.pathsep+env.get('PATH','')
    cmd=[compiler,'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++','-shared',str(HERE/'draw.cpp'),str(HERE/'bridge.cpp'),str(HERE.parent/'text_layout_native/text.cpp'),str(HERE.parent/'font_native/font.cpp'),'-o',str(out/'draw.dll')]
    r=subprocess.run(cmd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/'compile.log').write_text(r.stdout);r.check_returncode()
    d=C.CDLL(str(out/'draw.dll'));P=C.c_void_p;N=C.c_size_t
    d.native_prepare.argtypes=[P,P,N,P,P];d.native_measure.argtypes=[P,P,N,P,N,C.c_uint32,C.c_int32,P]
    return d
def words(values):return(C.c_uint32*len(values))(*[v&0xffffffff for v in values])
def seed(m,scale=0,effective=0x3f800000,spacing=0,pixel=0,x=0,y=0):
    m.setup();m.store(0x50288c,4,scale);m.store(0x502890,4,spacing);m.store(STATE+0x58,4,effective);m.store(STATE+0x3c,4,pixel);m.store(STATE+0x60,4,bits(float(x)));m.store(STATE+0x64,4,bits(float(y)))
    return words([scale,effective,spacing,pixel,x,y])
def actual_state(m):return[m.load(0x50288c,4),m.load(STATE+0x58,4),m.load(0x502890,4),m.load(STATE+0x3c,4),int(flt(m.load(STATE+0x60,4)))&0xffffffff,int(flt(m.load(STATE+0x64,4)))&0xffffffff]
def main():
    d=compile();font=(HERE.parent/'font_recovery/assets/JAPANESE.PF').read_bytes();fb=C.create_string_buffer(font);m=Machine(font);rng=random.Random(0x1005a0);cases=steps=values=boundaries=0
    inputs=(b'ABCDEF\0',b'A\xc3\xa9BC\0',b'A\0XYZ\0',b'\0'+bytes(12))
    for i in range(360):
        raw=rng.choice(inputs);tb=C.create_string_buffer(raw)
        spacing=rng.choice((-65536,-33,-17,-1,0,15,16,33,65536));scale=rng.choice((0,0x80000000,0x3f1930bd,0x3f2e147a,0x40800000));begin=rng.randrange(0,3);count=rng.choice((0,1,2,3,0x7ffffffe,0x7fffffff))
        x=rng.randrange(-512,513);y=rng.randrange(-256,513)
        s=seed(m);before=list(s);request=words([scale,x,y,spacing,begin,count]);out=words([0xa5a5a5a5]*6)
        _,events,n=m.invoke_draw(raw,scale,x,y,spacing,begin,count)
        status=d.native_prepare(s,tb,len(raw),request,out)
        if not raw[0]:assert status==1 and list(out)==[0xa5a5a5a5]*6 and list(s)==before
        else:
            draw=next(e for e in events if e[0]=='draw');wanted=[draw[1]-TEXT,len(bytes.fromhex(draw[2])),draw[5],draw[6],int(flt(draw[7]))&0xffffffff,int(flt(draw[8]))&0xffffffff]
            assert status==0 and list(out)==wanted,(raw,scale,spacing,begin,count,status,list(out),wanted)
            assert list(s)==actual_state(m),(list(s),actual_state(m))
        cases+=1;steps+=n;values+=13
    # Repeated cross-callback histories preserve the shared cached raw values.
    s=seed(m);raw=b'A B\0';tb=C.create_string_buffer(raw)
    for i in range(250):
        scale=rng.choice((0,0x80000000,0x3f2e147a,0x3f1930bd,0x3f800000));spacing=rng.choice((-65536,-33,-17,-1,0,15,16,33,65536))
        if i%3==0:
            request=words([scale,-17,47,spacing,0,0]);out=words([0xa5a5a5a5]*6);m.words=m.draw_words
            _,_,n=m.invoke_draw(raw,scale,-17,47,spacing,0,0);status=d.native_prepare(s,tb,len(raw),request,out);assert status==0
        else:
            m.words=base.SOURCE[1];expected,n=m.measure(raw[:-1],scale,spacing);out=words([0xa5a5a5a5]*2)
            status=d.native_measure(s,fb,len(font),tb,len(raw),scale,spacing,out)
            assert status==0 and list(out)==[int(flt(expected[j]))&0xffffffff for j in(3,1)],(scale,spacing,status,list(out),expected)
        assert list(s)==actual_state(m),(i,list(s),actual_state(m));cases+=1;steps+=n;values+=9
    # Ownership/domain failures cannot partially publish a plan or cache change.
    for raw,begin,count,scale,x,expected in((b'ABC',0,0,0x3f800000,0,2),(b'ABC\0',4,0,0x3f800000,0,2),(b'ABC\0',0,4,0x3f800000,0,2),(b'ABC\0',0,0x80000000,0x3f800000,0,4),(b'ABC\0',0,0,0x7fc00000,0,4),(b'ABC\0',0,0,0x3f800000,1048577,4)):
        s=seed(m);before=list(s);tb=C.create_string_buffer(raw);out=words([0xa5a5a5a5]*6);request=words([scale,x,0,0,begin,count]);status=d.native_prepare(s,tb,len(raw),request,out)
        assert status==expected and list(s)==before and list(out)==[0xa5a5a5a5]*6,(status,expected);boundaries+=1
    report=dict(status='passed',cases=cases,compared_values=values,original_instructions=steps,boundary_cases=boundaries,scope='Native pre-draw immutable slices and shared measure/draw cache against original words with explicit packet/glyph-draw services. Full packet allocation/rendering/final fractional cursor advancement excluded.')
    inputs=[HERE/name for name in('draw.hpp','draw.cpp','bridge.cpp','test_native.py')]+[SOURCE/'original_draw.py',SOURCE/'source.py',HERE.parent/'text_layout_native/text.hpp',HERE.parent/'text_layout_native/text.cpp',HERE.parent/'font_native/font.hpp',HERE.parent/'font_native/font.cpp']
    report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in inputs}
    (HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
