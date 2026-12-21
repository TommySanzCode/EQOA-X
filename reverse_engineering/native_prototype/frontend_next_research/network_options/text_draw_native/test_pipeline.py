"""Compose native label requests and pre-draw cache against original callers."""
from pathlib import Path
import ctypes as C,hashlib,json,random,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(BASE/'text_draw_contract'))
from label_calls import Machine,OBJ,TEXT,ELLIPSIS
from original_draw import STATE
from navigation_model import bits,flt
from test_native import seed,words,actual_state
def main():
    # test_native.py and test_labels.py build these exact current native inputs.
    native=C.CDLL(str(HERE/'host/draw.dll'));native.native_prepare.argtypes=[C.c_void_p,C.c_void_p,C.c_size_t,C.c_void_p,C.c_void_p]
    labels=C.CDLL(str(HERE/'label_host/labels.dll'));labels.native_labels.argtypes=[C.c_void_p,C.c_uint32,C.c_void_p]
    font=(BASE/'font_recovery/assets/JAPANESE.PF').read_bytes();m=Machine(font);rng=random.Random(0x154768);cases=steps=checks=0
    for i in range(320):
        body=rng.choice((b'ABCDEF\0',b'A\xc3\xa9BC\0',b'\0'+bytes(10)));ellipsis=rng.choice((b'...\0',b'\0'))
        values=[rng.choice((0,0x80000000,0x3f1930bd,0x3f2e147a)),rng.randrange(-100,500),rng.randrange(-100,500),rng.choice((-33,-17,-1,0,15,16,33)),160,8,200,4,16,12,48,rng.randrange(2),rng.choice((0,1,2,3,0x7fffffff)),rng.randrange(2),rng.randrange(2)]
        limited=i%2
        m.words={a:w for a,w in m.draw_words.items()if 0x1546b4<=a<0x1547b4}
        m.label(values,limited)
        s=seed(m);m.write(TEXT,body);m.write(ELLIPSIS,ellipsis)
        m.words=m.draw_words;m.events=[];m.draw_return=1
        # Restore the real pre-draw service boundary instead of intercepting the
        # high-level152a54 call as the standalone label request test does.
        from original_draw import Machine as DrawMachine
        m.api=lambda a:DrawMachine.service(m,a)
        _,n=m.invoke(0x1546b4 if limited else 0x154768,OBJ)
        expected=[]
        for e in m.events:
            if e[0]=='draw':
                assert e[1]in(TEXT,ELLIPSIS)
                expected.append([0 if e[1]==TEXT else 1,len(bytes.fromhex(e[2])),e[5],e[6],int(flt(e[7]))&0xffffffff,int(flt(e[8]))&0xffffffff])
        assert m.bytes(TEXT,len(body))==body and m.bytes(ELLIPSIS,len(ellipsis))==ellipsis
        a=words(values);batch=words([0xa5a5a5a5]*15);assert labels.native_labels(a,limited,batch)==0
        buffers=[C.create_string_buffer(body),C.create_string_buffer(ellipsis)];actual=[]
        for k in range(batch[0]):
            req=words(batch[1+7*k:7+7*k]);role=batch[7+7*k];out=words([0xa5a5a5a5]*6)
            status=native.native_prepare(s,buffers[role],len((body,ellipsis)[role]),req,out)
            if status==1:continue
            assert status==0,(i,status,values,list(req))
            assert out[0]==0
            actual.append([role,out[1],out[2],out[3],out[4],out[5]])
        assert actual==expected,(i,actual,expected)
        assert list(s)==actual_state(m),(i,list(s),actual_state(m))
        assert buffers[0].raw[:len(body)]==body and buffers[1].raw[:len(ellipsis)]==ellipsis
        cases+=1;steps+=n;checks+=6+6*len(expected)
        m.api=m.service
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    inputs=[HERE/name for name in('draw.cpp','draw.hpp','label.cpp','label.hpp','test_pipeline.py','host/draw.dll','label_host/labels.dll')]
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_values=checks,source_pins={str(p):sha(p)for p in inputs},scope='Composed original label->draw wrapper->pre-draw source calls against native label requests->prepare; explicit whole-text packet/glyph service. Original writes and restores real temporary terminators; native source remains immutable.')
    (HERE/'pipeline_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_values')}))
if __name__=='__main__':main()
