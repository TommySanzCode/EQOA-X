from pathlib import Path
import ctypes as C,hashlib,json,os,random,subprocess,sys
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(HERE.parent/'text_draw_contract'))
from label_calls import Machine
def main():
    out=HERE/'label_host';out.mkdir(exist_ok=True);compiler='C:/msys64/mingw64/bin/g++.exe';env=dict(os.environ);env['PATH']=str(Path(compiler).parent)+os.pathsep+env.get('PATH','')
    cmd=[compiler,'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++','-shared',str(HERE/'label.cpp'),str(HERE/'label_bridge.cpp'),'-o',str(out/'labels.dll')]
    r=subprocess.run(cmd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/'compile.log').write_text(r.stdout);r.check_returncode()
    d=C.CDLL(str(out/'labels.dll'));d.native_labels.argtypes=[C.c_void_p,C.c_uint32,C.c_void_p]
    font=(HERE.parent/'font_recovery/assets/JAPANESE.PF').read_bytes();m=Machine(font);m.setup();rng=random.Random(0x1546b4);cases=steps=checks=0;rows=[]
    for i in range(600):
        vals=[rng.choice((0,0x80000000,0x3f1930bd,0x3f2e147a,0x7fc00001))]+[rng.getrandbits(32)for _ in range(10)]+[rng.choice((0,1,0xffffffff)),rng.choice((0,1,2,6,0x7fffffff,0x80000000,0xffffffff)),rng.randrange(2),rng.randrange(2)]
        limited=i%2;expected,n=m.label(vals,limited);source_expected=[]
        if vals[13]:
            if not limited or vals[12]:source_expected.append([vals[0],vals[1],vals[2],vals[3],0,(vals[12]-1)&0xffffffff if limited else 0x7fffffff,0])
            if limited and vals[11] and vals[14]:source_expected.append([vals[0],(sum(vals[4:7])-sum(vals[7:11]))&0xffffffff,vals[2],vals[3],0,0x7fffffff,1])
        assert expected==source_expected,(vals,limited,expected,source_expected)
        a=(C.c_uint32*15)(*vals);b=(C.c_uint32*15)(*[0xa5a5a5a5]*15)
        assert d.native_labels(a,limited,b)==0
        flat=[len(expected)]+[word for row in expected for word in row]
        assert list(b)[:len(flat)]==flat and list(b)[len(flat):]==[0xa5a5a5a5]*(15-len(flat))
        assert list(a)==vals;cases+=1;steps+=n;checks+=len(flat)+15
        if i<12:rows.append(dict(input=vals,limited=limited,requests=expected))
    assert d.label_alias_boundary()==1
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_values=checks,boundary_cases=1,scope='Original1546b4/154768 ordered draw arguments with152a54 as explicit service. All32-bit integer fields including wrap; no text rendering, allocator or cache substitution.',sample_rows=rows)
    inputs=[HERE/name for name in('label.hpp','label.cpp','label_bridge.cpp','test_labels.py')]+[HERE.parent/'text_draw_contract/label_calls.py']
    report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in inputs}
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_values','boundary_cases')}))
if __name__=='__main__':main()
