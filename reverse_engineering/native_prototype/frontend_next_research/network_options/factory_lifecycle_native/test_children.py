"""Concrete middle-hook state and private-child requests against original words."""
from pathlib import Path
import ctypes as C,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('original_private_children',BASE/'factory_lifecycle_contract/original_children.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
def main():
    host=HERE/'host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-static','-shared',str(HERE/'children.cpp'),str(HERE/'children_bridge.cpp'),'-o',str(host/'children.dll')]
    result=subprocess.run(command,env=env,text=True,capture_output=True);(host/'children_compile.log').write_text(result.stdout+result.stderr);result.check_returncode()
    d=C.CDLL(str(host/'children.dll'));U=C.c_uint32;P=C.c_void_p;N=C.c_size_t
    d.execute.argtypes=[U,U,P,N,U,U,U,U];d.event_records.argtypes=[P,N];d.event_records.restype=N;d.event_color.argtypes=[N,N,P]
    cases=steps=compared=0;m=source.Machine();rng=random.Random(0x161dbc)
    def run(entry,blob,ident=0x2500000,width=640,height=448,fail=0,mutate=False):
        nonlocal cases,steps,compared
        expected=m.execute(entry,blob,ident,width,height,fail,mutate)
        buf=C.create_string_buffer(bytes(blob));assert d.execute(entry,ident,buf,len(blob),width,height,fail,mutate)==0
        wanted=bytes.fromhex(expected['object_hex']);assert buf.raw[:len(blob)]==wanted,(hex(entry),next((i,a,b)for i,(a,b)in enumerate(zip(buf.raw,wanted))if a!=b))
        assert buf.raw[len(blob):]==b'\0'
        raw=(C.c_uint64*(4*128))();n=d.event_records(raw,C.sizeof(raw));events=[]
        for k in range(n):
            r=list(raw[k*128:(k+1)*128])
            if r[0]==1:events.append(dict(kind='packet',entry=r[1],object=r[2]));continue
            props=[]
            for i in range(r[4]):
                row=dict(key=r[5+i*3],bits=r[6+i*3])
                if r[7+i*3]:
                    color=C.create_string_buffer(16);d.event_color(k,i,color);row['indirect']=color.raw.hex();compared+=16
                props.append(row)
            events.append(dict(kind='create',entry=r[1],parent=r[2],name=r[3],properties=props))
        assert events==expected['events'],(hex(entry),events,expected['events'])
        cases+=1;steps+=expected['instructions'];compared+=len(blob)
    def image():
        blob=bytearray(rng.getrandbits(8)for _ in range(2608));blob[0x58:0x98]=b'name\0'+bytes(59);return blob
    for entry in(0x14d3a4,0x161dbc):
        for trial in range(120):
            blob=image();struct.pack_into('<I',blob,8,trial%2);struct.pack_into('<I',blob,0x91c,trial%3)
            if trial%3==0:struct.pack_into('<I',blob,0x9f8,0)
            run(entry,blob,ident=0xf1000000 if trial%7==0 else 0x2500000,
                width=rng.getrandbits(32)if trial%3 else 640,height=rng.getrandbits(32)if trial%3 else 448,
                fail=trial%4,mutate=bool(trial%2))
    # Actual scene button properties select its source fields; execute original
    # defaults/property setters first, then compare the real middle hook.
    scene=json.loads((BASE/'scene_construction_contract/probe.json').read_text())
    property_machine=source.base.parent.Machine()
    for row in scene['nodes']:
        if row['factory']!=0x161d24:continue
        values=[(p['key'],bytes.fromhex(p['color'])if 'color'in p else p['value'])for p in row['properties']]
        result=property_machine.apply(0x1c6400,values,True)
        blob=bytearray.fromhex(result['object_hex']);blob[0x58:0x98]=b'original scene button\0'+bytes(42)
        assert len(blob)==2608
        run(0x161dbc,blob)
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_bytes=compared,scope=__doc__+' Packet and child factories are controlled observable services, not simulated successful native packet/font owners.',source_pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in(Path(__file__),HERE/'children.hpp',HERE/'children.cpp',HERE/'children_bridge.cpp',BASE/'factory_lifecycle_contract/original_children.py')})
    (host/'children_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_bytes')}))
if __name__=='__main__':main()
