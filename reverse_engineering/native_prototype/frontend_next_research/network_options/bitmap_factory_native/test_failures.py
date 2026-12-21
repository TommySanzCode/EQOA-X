"""Compare failed prefixes and legitimate nested factories with original words."""
from pathlib import Path
import ctypes as C,hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));import test_factory as base
class Stop(Exception):pass
def oracle(stop=0,nest=0):
    m=base.source.Machine();ordinary=m.service
    def service(address):
        ordinary(address);event=len(m.events)
        if event==stop:raise Stop()
        if event==nest and address==0x14d3a4:
            # Original nested constructor words use a separate owned stack
            # below the current frame. We preserve the caller CPU registers,
            # exactly as an external service returning after a nested call.
            saved_r=m.r[:];saved_f=m.f[:];saved_pc=m.pc
            try:
                m.r[29]-=0x1000;m.r[31]=0xfffffffc
                m.r[4:9]=[0x1c28b0,0,base.source.NAME,base.source.PROPS,0]
                m.run(0x14b32c)
            finally:m.r=saved_r;m.f=saved_f;m.pc=saved_pc
    m.api=service
    return m
def main():
    d=base.build();cases=steps=compared=0
    def run(stop=0,reenter=0,nest=0):
        nonlocal cases,steps,compared
        assert d.reset()==0;d.inject(stop,reenter,nest,0)
        # Reentry must stop at the same completed hook prefix, even if the
        # outer hook returns true after the nested call was rejected.
        m=oracle(stop or reenter,nest);failed=False
        try:m.construct(0x1c59f0,[])
        except Stop:failed=True
        name=C.create_string_buffer(b'name\0');result=C.c_uint32(0xaabbccdd)
        status=d.construct(0x1c59f0,0,name,5,None,0,C.byref(result),0)
        assert status==(8 if reenter else 4 if stop else 0),(status,stop,reenter,nest)
        assert failed==bool(stop or reenter)
        if failed:assert result.value==0xaabbccdd
        assert d.current_depth()==0
        assert base.events(d)==m.events,(base.events(d),m.events)
        for (address,blob),(want,n)in zip(base.objects(d),m.owned):
            expected=m.bytes(want,n);assert address==want and blob==expected
            compared+=n
        assert len(base.objects(d))==len(m.owned)
        buf=C.create_string_buffer(9*0x150);d.class_data(buf,len(buf));expected=b''.join(m.bytes(c['id'],0x150)for c in base.source.CLASSES)
        assert buf.raw==expected;compared+=len(buf);steps+=m.steps;cases+=1
        if failed:
            before=base.objects(d);result.value=0x99aabbcc
            assert d.construct(0x1c59f0,0,name,5,None,0,C.byref(result),0)==status
            assert result.value==0x99aabbcc and not base.events(d) and base.objects(d)==before
        return m.events
    normal=run()
    for position in range(1,len(normal)+1):run(stop=position)
    for position,event in enumerate(normal,1):
        if event[0]=='hook':run(reenter=position)
    core_middle=next(i for i,e in enumerate(normal,1)if e[:2]==['hook',0x14d3a4])
    nested=run(nest=core_middle)
    for position in range(core_middle+1,len(nested)+1):run(stop=position,nest=core_middle)
    # Explicit borrowed-frame capacity: seven nested children succeed, the
    # next creation is rejected before allocation; every prior image retained.
    assert d.reset()==0;d.inject(0,0,0,100);result=C.c_uint32(0x12345678);name=C.create_string_buffer(b'name\0')
    assert d.construct(0x1c28b0,0,name,5,None,0,C.byref(result),0)==7
    assert result.value==0x12345678 and d.object_count()==8 and d.current_depth()==0
    cases+=1
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_prefix_bytes=compared,scope=__doc__,source_pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in(Path(__file__),HERE/'test_factory.py',HERE/'factory.hpp',HERE/'factory.cpp',HERE/'factory_bridge.cpp')})
    (HERE/'host/failure_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_prefix_bytes')}))
if __name__=='__main__':main()
