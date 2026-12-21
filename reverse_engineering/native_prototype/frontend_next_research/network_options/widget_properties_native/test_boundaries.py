from pathlib import Path
import ctypes as C,hashlib,json,sys
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(HERE))
from test_native import Property
def main():
    d=C.CDLL(str(HERE/'host/properties.dll'));P=C.c_void_p;N=C.c_size_t;U=C.c_uint32
    d.native_defaults.argtypes=[P,N,U,U];d.native_apply.argtypes=[P,N,U,P,N,U]
    cls=0x1c6400;rows=[]
    def check(name,status,call,arena,props,payload):
        before=arena.raw;pb=bytes(props);cb=payload.raw
        actual=call();assert actual==status,(name,actual,status)
        assert arena.raw==before and bytes(props)==pb and payload.raw==cb,name
        rows.append(dict(name=name,status=status,all_owned_inputs_and_object_unchanged=True))
    for case in range(14):
        arena=C.create_string_buffer(bytes([0xa5])*2700);b=C.addressof(arena);payload=C.create_string_buffer(bytes(range(16)));props=(Property*2)(Property(8,5,None,0),Property(0x61,0,C.addressof(payload),16))
        fn=lambda:d.native_apply(arena,2608,cls,props,2,1);name='';status=1
        if case==0:name='short_object';fn=lambda:d.native_apply(arena,2607,cls,props,2,1)
        elif case==1:name='unknown_class';status=2;fn=lambda:d.native_apply(arena,2608,0xdeadbeef,props,2,1)
        elif case==2:name='null_object';fn=lambda:d.native_apply(None,2608,cls,props,2,1)
        elif case==3:name='oversized_object';fn=lambda:d.native_apply(arena,65537,cls,props,2,1)
        elif case==4:name='missing_property_array';fn=lambda:d.native_apply(arena,2608,cls,None,2,1)
        elif case==5:name='excess_property_count';fn=lambda:d.native_apply(arena,2608,cls,props,1025,1)
        elif case==6:name='property_array_alias';fn=lambda:d.native_apply(arena,2608,cls,b+256,2,1)
        elif case==7:name='color_alias';props[1].indirect=b+32
        elif case==8:name='short_color';props[1].indirect_bytes=15
        elif case==9:name='missing_color';props[1].indirect=None
        elif case==10:name='callback_requires_owner';status=3;props[1]=Property(2,0x12345678,None,0)
        elif case==11:name='color_span_wrap';props[1].indirect=C.c_void_p(-4).value;props[1].indirect_bytes=16
        elif case==12:name='defaults_short_object';fn=lambda:d.native_defaults(arena,2607,cls,1)
        else:name='defaults_unknown_class';status=2;fn=lambda:d.native_defaults(arena,2608,0xdeadbeef,1)
        check(name,status,fn,arena,props,payload)
    # Empty property sequence is a valid no-op, including a null array pointer.
    arena=C.create_string_buffer(bytes([0xa5])*2608);before=arena.raw
    assert d.native_apply(arena,2608,cls,None,0,1)==0 and arena.raw==before
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();inputs=[HERE/'properties.hpp',HERE/'properties.cpp',HERE/'metadata.inc',HERE/'host/properties.dll',Path(__file__)]
    report=dict(status='passed',rejections=len(rows),positive_controls=1,rows=rows,source_pins={str(p):sha(p)for p in inputs},scope='Authored direct owned-span boundaries; valid first property plus invalid second must leave the complete object untouched. No original/emulator execution.')
    (HERE/'boundary_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='passed',rejections=len(rows),positive_controls=1)))
if __name__=='__main__':main()
