"""Compile allocation-free animation object for the actual nxdk Xbox target only."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[3]; SDK=ROOT/'vendor/nxdk'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('animation_sample_paths',ROOT/'native_prototype/nxdk_build/build_sample.py')
    paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
    revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()
    if revision!=paths.REVISION: raise RuntimeError('Unexpected nxdk revision')
    animations=[HERE/'animation.hpp',HERE/'animation.cpp',HERE/'compile_target.sh',Path(__file__)]
    pins={str(p.relative_to(ROOT)):sha(p)for p in animations}
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_ANIMATIONSDK=paths.short_posix(SDK),EQOA_ANIMATIONNATIVE=paths.short_posix(HERE))
    result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,cwd=HERE,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
    (HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(result.stdout);print(result.stdout);result.check_returncode()
    if not all(sha(ROOT/p)==s for p,s in pins.items()):raise RuntimeError('Input changed during compilation')
    obj=HERE/'target/animation.obj'
    if struct.unpack_from('<H',obj.read_bytes())[0]!=0x14c:raise RuntimeError('Not an I386 COFF object')
    env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    read=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True)
    (HERE/'target/animation.readobj.txt').write_text(read.stdout)
    dis=subprocess.run(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','-C',str(obj)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True)
    (HERE/'target/animation.disassembly.txt').write_text(dis.stdout)
    usage=[]
    for line in (HERE/'target/animation.su').read_text().splitlines():
        fields=line.split('\t')
        if len(fields)!=3:raise RuntimeError('Unrecognized compiler stack record')
        usage.append(dict(function=fields[0],bytes=int(fields[1]),kind=fields[2]))
    if not usage or max(r['bytes']for r in usage)>512 or any(r['kind']!='static'for r in usage):
        raise RuntimeError('Static individual frame guard failed')
    undefined=[]
    for symbol in read.stdout.split('  Symbol {')[1:]:
        if 'Section: IMAGE_SYM_UNDEFINED' in symbol:
            undefined.append(next(line.strip()[6:]for line in symbol.splitlines()if line.strip().startswith('Name: ')))
    # Stronger than searching for a handful of known allocators: this object
    # may call memcpy only; no allocator is accepted.
    if any(name != '_memcpy' for name in undefined):raise RuntimeError('Unexpected external symbol: '+repr(undefined))
    report=dict(status='compiled',sdk_revision=revision,machine='I386',object_bytes=obj.stat().st_size,
                object_sha256=sha(obj),source_pins=pins,undefined_symbols=undefined,
                per_function_stack=usage,maximum_static_frame_bytes=max(r['bytes']for r in usage),
                stack_guard_bytes=512,allocation_free_static_basis='Only memcpy is allowed externally; fixed borrowed storage and integer operations.',
                linked=False,xbe_created=False,target_executed=False,
                limits='Actual Xbox COFF compilation and individual static frame sizes only; not full call-chain, execution, timing or hardware equivalence proof.')
    (HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()

