"""Compile only the isolated hit adapter; preserve all SDK libraries."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[4];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('hit_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
    revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()
    if revision!=paths.REVISION:raise ValueError('Unreviewed SDK')
    pins={str(p):sha(p)for p in(HERE/'hit.hpp',HERE/'hit.cpp',HERE/'compile_target.sh',Path(__file__))};libraries={str(p):sha(p)for p in SDK.rglob('*.lib')}
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',HIT_SDK=paths.short_posix(SDK),HIT_ROOT=paths.short_posix(HERE));env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,text=True,capture_output=True,timeout=60);(HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    obj=HERE/'target/hit.obj'
    if struct.unpack_from('<H',obj.read_bytes())[0]!=0x14c:raise ValueError('Not I386')
    read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--symbols',str(obj)],env=env,text=True);(HERE/'target/readobj.txt').write_text(read)
    undefined=[part.split('Name: ',1)[1].splitlines()[0].strip() for part in read.split('Symbol {')[1:] if 'IMAGE_SYM_UNDEFINED' in part]
    if undefined not in ([],['_memcpy']):raise ValueError('Unexpected external symbol: '+repr(undefined))
    dis=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','-C',str(obj)],env=env,text=True);(HERE/'target/disassembly.txt').write_text(dis)
    stack=[]
    for line in(HERE/'target/hit.su').read_text().splitlines():
        name,size,kind=line.split('\t');stack.append(dict(function=name,bytes=int(size),kind=kind))
    if not stack or max(r['bytes']for r in stack)>256 or any(r['kind']!='static'for r in stack):raise ValueError('Unbounded static frame')
    if any(sha(p)!=h for p,h in {**pins,**libraries}.items()):raise ValueError('Source or SDK library changed')
    output=dict(status='compiled',sdk_revision=revision,object_sha256=sha(obj),object_bytes=obj.stat().st_size,maximum_static_frame_bytes=max(r['bytes']for r in stack),stack=stack,source_pins=pins,sdk_libraries=libraries,undefined_symbols=undefined,target_executed=False,xbe_created=False)
    (HERE/'target/verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps({k:output[k]for k in('status','object_sha256','object_bytes','maximum_static_frame_bytes')}))
if __name__=='__main__':main()
