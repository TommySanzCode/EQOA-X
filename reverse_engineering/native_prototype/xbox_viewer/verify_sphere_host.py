"""Run exact target sphere/segment adapters on Windows against the verified CLI."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import os
import struct
import subprocess

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'sphere_query'


def h(data):return hashlib.sha256(data).hexdigest()


def main():
    folder=HERE/'sphere_checks';folder.mkdir(exist_ok=True)
    old=SOURCE/'bin/sphere_query.exe'
    assert h(old.read_bytes())=='adc4418b1579de4857224f37fd50eb73249063ad2b17bd20a842274ef33fbf64'
    assert (HERE/'sphere_helper.hpp').read_bytes()==(SOURCE/'sphere.hpp').read_bytes()
    assert (HERE/'collision_data/room206.eqc').read_bytes()==(SOURCE/'inputs/room206.eqc').read_bytes()
    env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    def run(exe,*args):
        p=subprocess.run([str(exe),*map(str,args)],env=env,text=True,capture_output=True,timeout=30)
        assert p.returncode==0,p.stderr
        return json.loads(p.stdout)
    reference=run(old,'--probe',SOURCE/'inputs/room206.eqc',11,1)
    report={'status':'pass','reference_executable_sha256':h(old.read_bytes()),'radius':1,
        'source_helper_sha256':h((HERE/'sphere_helper.hpp').read_bytes()),
        'input_sha256':h((SOURCE/'inputs/room206.eqc').read_bytes()),
        'source_hashes':{n:h((HERE/n).read_bytes()) for n in ('sphere_bridge.cpp','sphere_bridge.h','sphere_helper.hpp',
            'sphere_data.h','sphere_host.cpp','collision_bridge.cpp','collision_bridge.h','collision_segment.hpp','collision_data.h','verify_sphere_host.py')},
        'compilers':[],'scope':'Hosted Windows execution of exact target bridge source, no Xbox/PS2 execution'}
    for compiler_name in ('g++','clang++'):
        compiler=Path(f'C:/msys64/mingw64/bin/{compiler_name}.exe')
        exe=folder/('sphere_host_'+('gcc' if compiler_name=='g++' else 'clang')+'.exe')
        command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off',
                 '-msse','-mfpmath=sse','-fno-exceptions','-fno-rtti','-fno-builtin','-static','-Wl,--no-insert-timestamp',
                 *[str(HERE/n) for n in ('sphere_host.cpp','sphere_bridge.cpp','collision_bridge.cpp')],'-o',str(exe)]
        p=subprocess.run(command,env=env,text=True,capture_output=True);assert p.returncode==0,p.stdout+p.stderr
        checks=run(exe,'--api-checks');assert checks['status']=='pass' and checks['checks']==12
        floats=0;queries=0;features=Counter()
        def compare(a,b):
            nonlocal floats,queries
            for key in ('valid_input','accepted_this_call','seeded_hit','has_hit','retained_tag','owner_tag','feature','triangle','strip','feature_index'):
                assert a[key]==b[key],(key,a,b)
            for x,y in [(a['t'],b['t']),(a['distance'],b['distance']),*zip(a['center'],b['center']),*zip(a['normal'],b['normal'])]:
                assert struct.pack('<f',x)==struct.pack('<f',y),(a,b,x,y)
                floats+=1
            features[a['feature']]+=1;queries+=1
        actual=run(exe,'--grid',11);assert len(actual['probes'])==len(reference['probes'])==121
        for a,b in zip(actual['probes'],reference['probes']):
            assert (a['ix'],a['iz'])==(b['ix'],b['iz'])
            assert struct.pack('<2f',a['x'],a['z'])==struct.pack('<2f',b['x'],b['z'])
            compare(a['down'],b['down']);compare(a['up'],b['up'])
        fixed=run(exe,'--fixed');assert len(fixed)==8
        for probe in fixed:
            expected=run(old,'--query',SOURCE/'inputs/room206.eqc',*probe['start'],*probe['end'],probe['radius'])['result']
            compare(probe['result'],expected)
        assert [p['result']['feature'] for p in fixed]==['face','edge','vertex','none']*2
        assert all(p['result']['retained_tag']==-1 and p['result']['owner_tag']==0 for p in fixed if p['result']['feature'] in ('edge','vertex'))
        (folder/f'{exe.stem}_grid11.json').write_text(json.dumps(actual,indent=2)+'\n',encoding='utf-8')
        (folder/f'{exe.stem}_fixed.json').write_text(json.dumps(fixed,indent=2)+'\n',encoding='utf-8')
        report['compilers'].append({'compiler':str(compiler),'compiler_sha256':h(compiler.read_bytes()),'command':command,
            'version':subprocess.check_output([str(compiler),'--version'],env=env,text=True).splitlines()[0],
            'executable':str(exe),'executable_sha256':h(exe.read_bytes()),'executable_bytes':exe.stat().st_size,
            'queries':queries,'exact_float32_components':floats,'metadata_mismatches':0,'float32_bit_mismatches':0,
            'api_checks':checks,'features':dict(features),'source_array_unchanged_after_fixed':True,
            'fixed_retained_tag_and_owner_tag_distinct':True,'fixed_results':fixed})
    report['limits']='Host library/ABI differs from nxdk and PS2; target arithmetic, HUD, copies and runtime remain unexecuted.'
    (folder/'host_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':'pass','compilers':2,'queries_per_compiler':250,'exact_float32_components_per_compiler':2000,'mismatches':0}))


if __name__=='__main__':main()
