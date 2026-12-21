"""Actual Xbox-target object only; no link, XBE or execution."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('raster_sample_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
    revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
    inputs=[HERE/'tasks.hpp',HERE/'tasks.cpp',HERE/'compile_target.sh',Path(__file__),HERE.parent/'animation_native/animation.hpp']
    pins={str(p.relative_to(ROOT)):sha(p)for p in inputs}
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_RASTERSDK=paths.short_posix(SDK),EQOA_RASTER=paths.short_posix(HERE))
    result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,cwd=HERE,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
    (HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(result.stdout);print(result.stdout);result.check_returncode()
    assert all(sha(ROOT/p)==s for p,s in pins.items())
    obj=HERE/'target/tasks.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
    env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    read=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True);(HERE/'target/tasks.readobj.txt').write_text(read.stdout)
    usage=[]
    for p in(HERE/'target').glob('*.su'):
        for line in p.read_text().splitlines():
            fields=line.split('\t');assert len(fields)==3;usage.append(dict(function=fields[0],bytes=int(fields[1]),kind=fields[2]))
    assert usage and max(r['bytes']for r in usage)<=512 and all(r['kind']=='static'for r in usage)
    symbols=[]
    for symbol in read.stdout.split('  Symbol {')[1:]:
        if 'Section: IMAGE_SYM_UNDEFINED' in symbol:symbols.append(next(line.strip()[6:]for line in symbol.splitlines()if line.strip().startswith('Name: ')))
    assert not any(s in('_malloc','_calloc','_realloc','_free')or 'operator new' in s for s in symbols),symbols
    report=dict(status='compiled',sdk_revision=revision,machine='I386',object_bytes=obj.stat().st_size,object_sha256=sha(obj),source_pins=pins,undefined_symbols=symbols,per_function_stack=usage,maximum_static_frame_bytes=max(r['bytes']for r in usage),linked=False,xbe_created=False,target_executed=False,limits='Actual Xbox-target COFF and static individual stack frames only. This object has no unresolved symbols. No linked call-chain stack bound, target execution or performance claim; test bridge excluded.')
    (HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
