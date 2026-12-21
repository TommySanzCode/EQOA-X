from pathlib import Path
import ctypes as C,hashlib,json,os,random,struct,subprocess,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(BASE/'scene_construction_contract'))
from original import Machine,ROOT
OPERATIONS={'create':0,'dictionary':1,'tail':2,'hide':3,'properties':4,'event':5,'help':6,'common_helpers_hidden':7}
def serialize(result):
    words=[];node=0
    for event in result['events']:
        kind=event['kind'];id=a=b=c=ret=0;props=[]
        if kind=='create':
            n=result['nodes'][node];node+=1;a=n['factory'];b=n['parent'];c=n['name'];props=n['properties'];ret=n['id']
        elif kind=='dictionary':a=event['key'];ret=0x3000000+a*256
        elif kind in('tail','hide'):id=event['id']
        elif kind=='properties':id=event['id'];props=event['properties']
        elif kind=='event':id=event['id'];a=event['event'];b=event['callback'];c=event['value']
        elif kind=='help':id=event['id'];a=event['text']
        words +=[OPERATIONS[kind],id,a,b,c,len(props)]
        for p in props:
            val=p.get('value',0);color=bytes.fromhex(p.get('color','00'*16))
            words +=[p['key'],int('color'in p),val&0xffffffff,val>>32,*struct.unpack('<4I',color)]
        words.append(ret)
    return words
def main():
    host=HERE/'host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++','-shared',str(HERE/'scene.cpp'),str(HERE/'bridge.cpp'),'-o',str(host/'scene.dll')]
    r=subprocess.run(cmd,env=env,text=True,capture_output=True);(host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    d=C.CDLL(str(host/'scene.dll'));d.native_scene.argtypes=[C.c_void_p,C.c_void_p,C.c_uint32,C.c_uint32]
    m=Machine();rng=random.Random(0x136458);cases=steps=checks=0
    for i in range(72):
        flags=rng.getrandbits(32);body=rng.choice((0,0x3f2e147a,0x3f1eb851,0x80000000));title=rng.choice((0,0x3f1930bd,0x3f0bac70,0x80000000))
        custom=bytes(rng.getrandbits(8)for _ in range(96))if i%3 else None
        result=m.build(flags,body,title,custom);expected=serialize(result)
        colors=m.bytes(0x1b6bc0,16)+m.bytes(0x1b6bb0,16)+m.bytes(0x1b6d10,64)
        raw=struct.pack('<4I',ROOT,flags,body,title)+colors;a=C.create_string_buffer(raw);out=(C.c_uint32*65536)()
        status=d.native_scene(a,out,len(out),0)
        actual=list(out)[32:32+out[1]]
        assert status==0 and actual==expected,(i,status,next(((k,hex(x),hex(y))for k,(x,y)in enumerate(zip(actual,expected))if x!=y),None),len(actual),len(expected))
        assert list(out[:8])==[0,len(expected),120,44,0,1,6,0]
        h=result['handles'];wanted=[h[0],result['nodes'][1]['id'],*h[2:18],h[18],result['nodes'][39]['id']]
        assert list(out[8:28])==wanted
        cases+=1;steps+=result['original_instructions'];checks+=len(expected)+28
    # Every possible failing service leaves a non-replayed observed prefix.
    for fail in range(1,121):
        out=(C.c_uint32*65536)();assert d.native_scene(a,out,len(out),fail)==3
        assert out[2]==fail and out[4]==0 and out[5]==1 and out[6]==3 and out[7]==0
        actual=list(out)[32:32+out[1]];assert actual==expected[:len(actual)],fail
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    inputs=[HERE/'scene.hpp',HERE/'scene.cpp',HERE/'bridge.cpp',Path(__file__),BASE/'scene_construction_contract/original.py']
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_values=checks,failure_prefix_cases=120,source_pins={str(p):sha(p)for p in inputs},scope='Complete original initial constructor plus nested wrappers, at explicit synchronous factory/dictionary/property/callback services. Native emits exact ordered44factory/120service sequence and source handles, with sticky failure boundaries.')
    (host/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_values','failure_prefix_cases')}))
if __name__=='__main__':main()
