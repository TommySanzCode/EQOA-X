"""Execute the authored shared bridge on Windows; compare every float32 result."""
from pathlib import Path
import hashlib
import json
import os
import struct
import subprocess

HERE=Path(__file__).resolve().parent
ORIGINAL=HERE.parent/'collision_query'


def h(data):return hashlib.sha256(data).hexdigest()


def main():
    output=HERE/'collision_checks';output.mkdir(exist_ok=True)
    old=ORIGINAL/'bin/collision_query.exe'
    assert h(old.read_bytes())=='031407cc9a20944ce4c08c3a96d6c80c73ef55710886c413d9ee70d8bd9bf7d6'
    assert (HERE/'collision_segment.hpp').read_bytes()==(ORIGINAL/'segment.hpp').read_bytes()
    assert (HERE/'collision_data/room206.eqc').read_bytes()==(ORIGINAL/'inputs/room206.eqc').read_bytes()
    env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    def run(exe,*args):
        p=subprocess.run([str(exe),*map(str,args)],capture_output=True,text=True,env=env,timeout=30)
        assert p.returncode==0,p.stderr
        return json.loads(p.stdout)
    reference={n:run(old,'--probe',ORIGINAL/'inputs/room206.eqc',n) for n in (21,13)}
    report={'status':'pass','original_executable_sha256':h(old.read_bytes()),
            'source_helper_sha256':h((HERE/'collision_segment.hpp').read_bytes()),
            'source_triangle_input_sha256':h((HERE/'collision_data/room206.eqc').read_bytes()),
            'bridge_sha256':h((HERE/'collision_bridge.cpp').read_bytes()),'compilers':[],
            'scope':'Windows execution of exact bridge/helper source; not Xbox or PS2 execution'}
    for compiler_name in ('g++','clang++'):
        compiler=Path(f'C:/msys64/mingw64/bin/{compiler_name}.exe')
        exe=output/('collision_host_'+('gcc' if compiler_name=='g++' else 'clang')+'.exe')
        command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-fast-math',
                 '-ffp-contract=off','-msse','-mfpmath=sse','-fno-exceptions','-fno-rtti','-fno-builtin',
                 '-static','-Wl,--no-insert-timestamp',str(HERE/'collision_host.cpp'),str(HERE/'collision_bridge.cpp'),'-o',str(exe)]
        p=subprocess.run(command,env=env,text=True,capture_output=True)
        assert p.returncode==0,p.stdout+p.stderr
        checks=run(exe,'--api-checks');assert checks['checks']==8 and checks['status']=='pass'
        float_components=0;query_count=0
        def compare(a,b):
            nonlocal float_components,query_count
            for key in ('valid_input','hit','tag','triangle','strip'):assert a[key]==b[key],(key,a,b)
            for x,y in [(a['t'],b['t']),(a['distance'],b['distance']),*zip(a['point'],b['point']),*zip(a['normal'],b['normal'])]:
                assert struct.pack('<f',x)==struct.pack('<f',y),(a,b,x,y)
                float_components+=1
            query_count+=1
        summaries=[]
        for n in (21,13):
            actual=run(exe,'--grid',n);expected=reference[n]
            assert len(actual['probes'])==len(expected['probes'])==n*n
            for a,b in zip(actual['probes'],expected['probes']):
                assert (a['ix'],a['iz'])==(b['ix'],b['iz'])
                assert struct.pack('<2f',a['x'],a['z'])==struct.pack('<2f',b['x'],b['z'])
                compare(a['down'],b['down']);compare(a['up'],b['up'])
            assert actual['down_hits']==expected['down_hits'] and actual['up_hits']==expected['up_hits']
            summaries.append({'grid':n,'queries':2*n*n,'down_hits':actual['down_hits'],'up_hits':actual['up_hits']})
            (output/f'{exe.stem}_grid{n}.json').write_text(json.dumps(actual,indent=2)+'\n',encoding='utf-8')
        fixed=run(exe,'--fixed')
        assert len(fixed)==8
        for probe in fixed:
            expected=run(old,'--query',ORIGINAL/'inputs/room206.eqc',*probe['start'],*probe['end'])['result']
            compare(probe['result'],expected)
        (output/f'{exe.stem}_fixed.json').write_text(json.dumps(fixed,indent=2)+'\n',encoding='utf-8')
        report['compilers'].append({'compiler':str(compiler),'compiler_sha256':h(compiler.read_bytes()),
            'command':command,'version':subprocess.check_output([str(compiler),'--version'],env=env,text=True).splitlines()[0],
            'executable':str(exe),'executable_bytes':exe.stat().st_size,'executable_sha256':h(exe.read_bytes()),
            'queries':query_count,'float32_components_exact':float_components,'classification_mismatches':0,
            'float32_bit_mismatches':0,'api_checks':checks,'grids':summaries,'fixed_probe_results':fixed})
    report['total_queries']=sum(c['queries'] for c in report['compilers'])
    report['limits']='Host float32 reproduction does not establish Xbox sqrtf/runtime behavior or original PS2 numerical equivalence.'
    (output/'host_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':'pass','compilers':len(report['compilers']),'queries_per_compiler':report['compilers'][0]['queries'],
        'float_components_per_compiler':report['compilers'][0]['float32_components_exact'],'bit_mismatches':0}))


if __name__=='__main__':main()
