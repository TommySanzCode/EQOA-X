from pathlib import Path
import ctypes as C,hashlib,json,os,random,struct,subprocess,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(BASE/'widget_factory_contract'))
from original_properties import Machine,CLASSES,DATA
class Property(C.Structure):_fields_=[('key',C.c_uint32),('bits',C.c_uint64),('indirect',C.c_void_p),('indirect_bytes',C.c_size_t)]
def main():
    host=HERE/'host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++','-shared',str(HERE/'properties.cpp'),str(HERE/'bridge.cpp'),'-o',str(host/'properties.dll')]
    r=subprocess.run(cmd,env=env,text=True,capture_output=True);(host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    d=C.CDLL(str(host/'properties.dll'));P=C.c_void_p;N=C.c_size_t;U=C.c_uint32
    d.native_defaults.argtypes=[P,N,U,U];d.native_apply.argtypes=[P,N,U,P,N,U]
    rng=random.Random(0x1524a4);m=Machine();cases=steps=compared=0
    def run(cls,values,defaults,chain=True):
        nonlocal cases,steps,compared
        result=m.apply(cls,values,defaults,chain);assert not result['allocations']
        size=CLASSES[cls]['object_bytes'];seed=bytes((i*29+0xa5)&255 for i in range(size));buf=C.create_string_buffer(seed)
        inputs=(Property*len(values))();owned=[]
        for i,(key,value)in enumerate(values):
            if isinstance(value,bytes):
                data=C.create_string_buffer(value);owned.append(data);inputs[i]=Property(key,DATA+i*32,C.addressof(data),len(value))
            else:inputs[i]=Property(key,value,None,0)
        if defaults:assert d.native_defaults(buf,size,cls,int(chain))==0
        assert d.native_apply(buf,size,cls,inputs,len(values),int(chain))==0
        wanted=bytes.fromhex(result['object_hex']);assert buf.raw[:size]==wanted,(hex(cls),values,next(((i,a,b)for i,(a,b)in enumerate(zip(buf.raw,wanted))if a!=b),None))
        assert buf.raw[size:]==b'\0';cases+=1;steps+=result['instructions'];compared+=size
    for cls in CLASSES:
        entries=[p for c in m.chain(cls)for p in c['properties']]
        run(cls,[],True)
        run(cls,[],True,False)
        # Full defaults followed by every real class property, then duplicated,
        # conflicting fixed/raw coordinate keys and unknown signed keys.
        for trial in range(12):
            values=[]
            for p in rng.sample(entries,min(len(entries),24)):
                if p['setter']in(0x1525c0,0x1525d0):value=bytes(rng.getrandbits(8)for _ in range(16))
                elif p['setter']==0x15260c:value=rng.getrandbits(32)<<32
                else:value=rng.getrandbits(64)
                values.append((p['key'],value))
            values +=[(8,17),(9,35),(8,0x80000001),(0xffffffff,0x1234),(0x80000000,0)]
            run(cls,values,bool(trial%2))
            if trial<3:run(cls,values,True,False)
    scene=json.loads((BASE/'scene_construction_contract/probe.json').read_text())
    mapping={0x1513b4:0x1c2d08,0x161d24:0x1c6400,0x166958:0x1c7478}
    for n in scene['nodes']:
        values=[(p['key'],bytes.fromhex(p['color'])if 'color'in p else p['value'])for p in n['properties']]
        run(mapping[n['factory']],values,True)
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();inputs=[HERE/'properties.hpp',HERE/'properties.cpp',HERE/'metadata.inc',HERE/'bridge.cpp',Path(__file__),BASE/'widget_factory_contract/original_properties.py',BASE/'widget_factory_contract/metadata.json',BASE/'scene_construction_contract/probe.json']
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_object_bytes=compared,source_pins={str(p):sha(p)for p in inputs},scope='Complete original table sorting/default setter/ancestor property dispatch against native raw object images. Includes44 actual initial-scene factory property lists. Allocation-dependent nonzero callback values are a separate explicit boundary; full class lifecycle is not executed.')
    (host/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_object_bytes')}))
if __name__=='__main__':main()
