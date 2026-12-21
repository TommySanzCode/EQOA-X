"""Build/run only the new portable C skin routine; never execute the XBE."""
from pathlib import Path
import hashlib
import json
import os
import subprocess

HERE=Path(__file__).resolve().parent


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    folder=HERE/'host_checks';folder.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/gcc.exe')
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    exe=folder/'skin_host.exe'
    command=[str(compiler),'-std=c11','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off','-static',
             '-Wl,--no-insert-timestamp',str(HERE/'host_skin.c'),'-o',str(exe)]
    compiled=subprocess.run(command,env=env,text=True,capture_output=True)
    assert compiled.returncode==0,compiled.stdout+compiled.stderr
    result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=30)
    assert result.returncode==0,result.stderr
    (folder/'vertices.json').write_text(result.stdout,encoding='utf-8')
    actual=json.loads(result.stdout)
    reference_path=HERE.parent/'viewer/captures/native_skin_vertices.json'
    reference=json.loads(reference_path.read_text())
    verified=json.loads((HERE.parent/'viewer/skin_verification.json').read_text())
    assert sha(reference_path)==verified['native_dump_sha256']
    assert actual['source']==actual['source_after']==reference['source']
    count=0;maximum=0
    for a,b in [(actual['bind'],reference['bind'])]+list(zip(actual['frames'],reference['frames'])):
        assert len(a)==len(b)==332
        for v,w in zip(a,b):
            for x,y in zip(v,w):maximum=max(maximum,abs(x-y));count+=1
    assert count==25896 and maximum<=2e-6
    assert actual['uv_unchanged']
    report={'status':'pass','scope':'New shared C header executed on Windows x86_64; Xbox XBE not executed',
        'compiler_version':subprocess.check_output([str(compiler),'--version'],env=env,text=True),
        'command':command,'host_executable_sha256':sha(exe),'shared_c_header_sha256':sha(HERE/'skin_math.h'),
        'generated_skin_header_sha256':sha(HERE/'skin_data.h'),'mesh_header_sha256':sha(HERE/'meshes.h'),
        'native_cpp_reference_sha256':sha(reference_path),'reference_verified_against_js':True,
        'position_normal_components':count,'maximum_difference_vs_verified_native_cpp':maximum,
        'absolute_tolerance':2e-6,'source_unchanged':True,'uv_unchanged':True,
        'animation_center':actual['animation_center'],'animation_span':actual['animation_span'],
        'dump_sha256':sha(folder/'vertices.json')}
    (folder/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('command','compiler_version')},indent=2))


if __name__=='__main__':main()
