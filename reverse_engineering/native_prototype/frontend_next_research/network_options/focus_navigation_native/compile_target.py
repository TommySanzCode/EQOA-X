"""Compile and inspect the real Xbox object, without linking or execution."""
from pathlib import Path
import hashlib, importlib.util, json, os, re, struct, subprocess, sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('focus_sdk_paths',ROOT/'native_prototype/nxdk_build/build_sample.py')
    paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
    revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
    inputs=[HERE/'navigation.hpp',HERE/'navigation.cpp',HERE/'compile_target.sh',Path(__file__)]
    pins={str(p.relative_to(ROOT)):sha(p)for p in inputs}
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_FOCUSSDK=paths.short_posix(SDK),EQOA_FOCUS=paths.short_posix(HERE))
    result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,cwd=HERE,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
    (HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(result.stdout);print(result.stdout);result.check_returncode()
    assert all(sha(ROOT/p)==s for p,s in pins.items())
    obj=HERE/'target/navigation.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
    env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True)
    (HERE/'target/navigation.readobj.txt').write_text(read)
    dis=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d','--no-show-raw-insn',str(obj)],env=env,text=True)
    (HERE/'target/navigation.disassembly.txt').write_text(dis)
    opcodes=[]
    for line in dis.splitlines():
        m=re.match(r'^\s*[0-9a-f]+:\s+(\S+)',line)
        if m:opcodes.append(m[1])
    # Finite score computation should use scalar SSE, never x87 extended
    # intermediates or fused arithmetic. Presence is not a target-run claim.
    required=('addss','mulss','divss','cvtsi2ss')
    assert all(x in opcodes for x in required),(required,sorted(set(opcodes)))
    assert not any(x.startswith(('vfm','fld','fst','fadd','fmul','fdiv'))for x in opcodes)
    usage=[]
    for p in(HERE/'target').glob('*.su'):
        for line in p.read_text().splitlines():
            fields=line.split('\t');assert len(fields)==3;usage.append(dict(function=fields[0],bytes=int(fields[1]),kind=fields[2]))
    assert usage and max(r['bytes']for r in usage)<=512 and all(r['kind']=='static'for r in usage)
    symbols=[]
    for symbol in read.split('  Symbol {')[1:]:
        if 'Section: IMAGE_SYM_UNDEFINED' in symbol:symbols.append(next(line.strip()[6:]for line in symbol.splitlines()if line.strip().startswith('Name: ')))
    assert not any(s in('_malloc','_calloc','_realloc','_free')or 'operator new' in s for s in symbols),symbols
    report=dict(status='compiled',sdk_revision=revision,machine='I386',object_bytes=obj.stat().st_size,object_sha256=sha(obj),
        source_pins=pins,undefined_symbols=symbols,per_function_stack=usage,
        maximum_static_frame_bytes=max(r['bytes']for r in usage),scalar_float_instructions={x:opcodes.count(x)for x in required},
        disassembly_sha256=sha(HERE/'target/navigation.disassembly.txt'),linked=False,xbe_created=False,target_executed=False,
        limits='Actual Xbox-target COFF and static individual stack frames only. Caller observers are external, so this does not bound their call chain. No target execution, controller integration or performance claim; host test bridge excluded.')
    (HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
