"""Native generic factory differential against actual original instructions.

Concrete hook bodies and allocation are deliberately controlled services in
BOTH executions. This proves ordering/ownership, not unimplemented GS/font IO.
"""
from pathlib import Path
import ctypes as C,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('factory_original',BASE/'factory_lifecycle_contract/original_factory.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)

# Extend only this loaded oracle module with the original ApplicationShell data.
raw=source.source.elf.original();blob=source.source.elf.raw(raw,0x1c2a20,0x150);w=struct.unpack('<84I',blob)
root=dict(id=0x1c2a20,object_bytes=w[0x44//4],pre_hook=w[0x54//4],middle_hook=w[0x5c//4],post_hook=w[0x58//4],raw_hex=blob.hex())
bmp_blob=source.source.elf.raw(raw,0x1c59f0,0x150);bw=struct.unpack('<84I',bmp_blob)
bitmap=dict(id=0x1c59f0,object_bytes=bw[0x44//4],pre_hook=bw[0x54//4],middle_hook=bw[0x5c//4],post_hook=bw[0x58//4],raw_hex=bmp_blob.hex())
source.CLASSES=[*source.CLASSES,root,bitmap];source.CAT={r['id']:r for r in source.CLASSES}
old_machine=source.Machine
class RootMachine(old_machine):
    def __init__(self):
        super().__init__()
        for c in source.CLASSES:self.write(c['id'],source.source.elf.raw(raw,c['id'],0x150))
        for a,n in ((0x14f2f0,8),(0x14f2f8,28),(0x15da18,8),(0x15da20,28)):
            payload=source.source.elf.raw(raw,a,n);self.words.update(zip(range(a,a+n,4),struct.unpack('<%dI'%(n//4),payload)))
source.Machine=RootMachine

class Property(C.Structure):_fields_=[('key',C.c_uint32),('bits',C.c_uint64),('indirect',C.c_void_p),('indirect_bytes',C.c_size_t)]
def build():
    host=HERE/'host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static','-static-libgcc','-static-libstdc++','-shared',str(HERE/'factory.cpp'),str(HERE/'factory_bridge.cpp'),str(HERE/'root_properties.cpp'),str(HERE/'bitmap_properties.cpp'),'-o',str(host/'factory.dll')]
    def short(p):
        b=C.create_unicode_buffer(32768);n=C.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
    command=[short(Path(p))if p.endswith('.cpp')else p for p in command]
    r=subprocess.run(command,env=env,text=True,capture_output=True);(host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    d=C.CDLL(str(host/'factory.dll'));P=C.c_void_p;N=C.c_size_t;U=C.c_uint32
    d.construct.argtypes=[U,U,P,N,P,N,P,U];d.construct.restype=U
    d.object_data.argtypes=[N,P,N,P];d.object_data.restype=N
    d.class_data.argtypes=[P,N];d.class_data.restype=N
    d.event_data.argtypes=[P,N];d.event_data.restype=N
    d.object_count.restype=N;d.current_depth.restype=N
    d.inject.argtypes=[U,U,U,U]
    d.set_old_parent.argtypes=[U]
    return d
def events(d):
    buf=(C.c_uint64*(4096*9))();n=d.event_data(buf,C.sizeof(buf));out=[]
    for i in range(n):
        r=list(buf[i*9:(i+1)*9]);kind=r[0];length={1:1,2:1,3:6,4:4,5:1}[kind]
        out.append([{1:'resource',2:'allocate',3:'hook',4:'attach',5:'allocation_error'}[kind],*r[1:1+length]])
    return out
def objects(d):
    out=[]
    for i in range(d.object_count()):
        buf=C.create_string_buffer(0x10000);ident=C.c_uint32();n=d.object_data(i,buf,len(buf),C.byref(ident));assert n
        out.append((ident.value,buf.raw[:n]))
    return out
def main():
    d=build();cases=steps=bytes_compared=0;rng=random.Random(0x14b32c)
    m=None
    def reset():
        nonlocal m
        assert d.reset()==0;m=source.Machine()
    def run(cls,values=(),name=b'name\0',parent=0,alloc_failure=False):
        nonlocal cases,steps,bytes_compared
        result=m.construct(cls,values,name=name,parent_id=parent,fail_allocate=alloc_failure)
        inp=(Property*len(values))();owned=[]
        for i,(key,value)in enumerate(values):
            if isinstance(value,bytes):
                data=C.create_string_buffer(value);owned.append(data);inp[i]=Property(key,source.INDIRECT+i*32,C.addressof(data),len(value))
            else:inp[i]=Property(key,value,None,0)
        nbuf=C.create_string_buffer(name)if name is not None else None
        actual=C.c_uint32(0xfedcba98)
        status=d.construct(cls,parent,nbuf,len(name)if name is not None else 0,inp,len(values),C.byref(actual),alloc_failure)
        assert status==0,(hex(cls),status,events(d))
        assert actual.value==result['result']
        assert events(d)==result['events'],(hex(cls),events(d),result['events'])
        for (address,blob),(want_addr,n)in zip(objects(d),m.owned):
            expected=m.bytes(want_addr,n);assert address==want_addr
            assert blob==expected,(hex(cls),hex(address),next((i,a,b)for i,(a,b)in enumerate(zip(blob,expected))if a!=b))
            bytes_compared+=n
        assert d.object_count()==len(m.owned)
        classbuf=C.create_string_buffer(9*0x150);assert d.class_data(classbuf,len(classbuf))==len(classbuf)
        wanted=b''.join(m.bytes(row['id'],0x150)for row in source.CLASSES);assert classbuf.raw==wanted,(hex(cls),next((i,a,b)for i,(a,b)in enumerate(zip(classbuf.raw,wanted))if a!=b))
        assert d.current_depth()==0
        cases+=1;steps+=result['instructions'];bytes_compared+=len(classbuf)
    # Preserve initialized classes across real repeated calls; deliberate bytes
    # survive wherever the original factory does not write them.
    reset()
    for cls in source.CAT:
        run(cls,[(8,17),(9,35),(13,92),(0x12,bytes(range(16)))])
    for cls in source.CAT:
        for name in (b'\0',None,b'x'*62+b'\0',b'x'*63,b'abc\0nonzero'):
            reset();run(cls,[(8,0),(0x12,bytes(range(16)))],name)
        reset();run(cls,[],alloc_failure=True);run(cls,[])
    # First initialize actual stShell, then attach children through its live
    # inherited method, including duplicate/mixed raw scalar property requests.
    reset();run(0x1c2d08)
    for cls in source.CAT:
        for k in range(5):
            values=[(8,rng.getrandbits(32)),(9,rng.getrandbits(64)),(0xd,rng.getrandbits(32)),(8,k),(0xffffffff,19)]
            run(cls,values,parent=source.PARENT)
    # Exact detach/store/attach order, including same-parent attachment. The
    # service records observe +50 at both calls so an early store is detected.
    for cls in source.CAT:
        reset();run(0x1c2d08);m.old_parent=source.PARENT;d.set_old_parent(source.PARENT)
        run(cls,[],parent=source.PARENT)
        run(cls,[],parent=0)
    reset()
    for i in range(32):run(0x1c2a20,[(0x183,rng.getrandbits(64)),(0x184,rng.getrandbits(64)),(0x180,0),(0x181,0),(8,i)])
    # Every class request from actual original initial scene construction.
    scene=json.loads((BASE/'scene_construction_contract/probe.json').read_text());mapping={0x1513b4:0x1c2d08,0x161d24:0x1c6400,0x166958:0x1c7478}
    for n in scene['nodes']:
        reset();values=[(p['key'],bytes.fromhex(p['color'])if 'color'in p else p['value'])for p in n['properties']]
        run(mapping[n['factory']],values)
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_bytes=bytes_compared,scope=__doc__,source_pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in (Path(__file__),HERE/'factory.hpp',HERE/'factory.cpp',HERE/'metadata.inc',HERE/'factory_bridge.cpp',HERE/'root_properties.hpp',HERE/'root_properties.cpp',HERE/'derivation.json',HERE/'generate.py',BASE/'factory_lifecycle_native/test_native.py',BASE/'factory_lifecycle_contract/original_factory.py',BASE/'bitmap_properties_native/handoff.json')})
    (HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in ('status','cases','original_instructions','compared_bytes')}))
if __name__=='__main__':main()
