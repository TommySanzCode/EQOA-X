"""Compile only the isolated native background object; no frontend/link/XBE mutation."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('eqoa_sample_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
    revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
    pins={p.name:sha(p)for p in(HERE/'background.hpp',HERE/'background.cpp',HERE/'compile_target.sh',Path(__file__))}
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_PFSDK=paths.short_posix(SDK),EQOA_PFNATIVE=paths.short_posix(HERE))
    result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,cwd=HERE,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
    (HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(result.stdout);print(result.stdout);result.check_returncode()
    assert all(sha(HERE/p)==s for p,s in pins.items())
    obj=HERE/'target/background.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
    env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    read=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True);(HERE/'target/background.readobj.txt').write_text(read.stdout)
    usage=[]
    for p in(HERE/'target').glob('*.su'):
        for line in p.read_text().splitlines():
            fields=line.split('\t');assert len(fields)==3;usage.append(dict(function=fields[0],bytes=int(fields[1]),kind=fields[2]))
    assert usage and max(r['bytes']for r in usage)<=512 and all(r['kind']=='static'for r in usage)
    report=dict(status='compiled',sdk_revision=revision,machine='I386',object_bytes=obj.stat().st_size,object_sha256=sha(obj),source_pins=pins,per_function_stack=usage,maximum_static_frame_bytes=max(r['bytes']for r in usage),linked=False,xbe_created=False,target_executed=False,limits='Actual Xbox-target COFF compilation and static per-function stack frames, not a linked runtime call-chain stack bound or target execution. No test bridge included.')
    (HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
