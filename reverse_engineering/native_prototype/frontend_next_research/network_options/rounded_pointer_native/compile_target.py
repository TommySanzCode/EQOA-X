"""Compile/inspect isolated native pointer object; no XBE, media or target run."""
from pathlib import Path
import hashlib,importlib.util,json,os,re,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('pointer_sdk_paths',ROOT/'native_prototype/nxdk_build/build_sample.py')
paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
inputs=[HERE/n for n in('pointer.hpp','pointer.cpp','sample_words.hpp','paint.hpp','paint.cpp','compile_target.sh')]+[Path(__file__),HERE.parent/'pane_raster_native/pane.hpp',HERE.parent/'pane_raster_native/pane.cpp']
pins={str(p.relative_to(ROOT)):sha(p)for p in inputs}
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_PANESDK=paths.short_posix(SDK),EQOA_PANE=paths.short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,cwd=HERE,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
(HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(r.stdout);print(r.stdout);r.check_returncode()
assert all(sha(ROOT/p)==digest for p,digest in pins.items())
obj=HERE/'target/pointer.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True)
(HERE/'target/pointer.readobj.txt').write_text(read)
dis=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d','--no-show-raw-insn',str(obj)],env=env,text=True)
(HERE/'target/pointer.disassembly.txt').write_text(dis)
usage=[]
for p in(HERE/'target').glob('*.su'):
    for line in p.read_text().splitlines():
        f=line.split('\t');assert len(f)==3;usage.append(dict(function=f[0],bytes=int(f[1]),kind=f[2]))
assert usage and max(r['bytes']for r in usage)<=512 and all(r['kind']=='static'for r in usage)
undefined=[]
for block in read.split('  Symbol {')[1:]:
    if 'Section: IMAGE_SYM_UNDEFINED' in block:undefined.append(next(line.strip()[6:]for line in block.splitlines()if line.strip().startswith('Name: ')))
assert not any(s in('_malloc','_calloc','_realloc','_free')or 'operator new' in s for s in undefined)
objects=[]
for name in('pointer','paint','pane'):
    unit=HERE/f'target/{name}.obj';assert struct.unpack_from('<H',unit.read_bytes())[0]==0x14c
    symbols=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(unit)],env=env,text=True)
    (HERE/f'target/{name}.readobj.txt').write_text(symbols)
    listing=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d','--no-show-raw-insn',str(unit)],env=env,text=True)
    (HERE/f'target/{name}.disassembly.txt').write_text(listing)
    imports=[]
    for block in symbols.split('  Symbol {')[1:]:
        if 'Section: IMAGE_SYM_UNDEFINED' in block:imports.append(next(line.strip()[6:]for line in block.splitlines()if line.strip().startswith('Name: ')))
    assert not any(s in('_malloc','_calloc','_realloc','_free')or 'operator new' in s for s in imports)
    objects.append(dict(name=name,bytes=unit.stat().st_size,sha256=sha(unit),undefined_symbols=imports))
report=dict(status='compiled',machine='I386',sdk_revision=revision,source_pins=pins,object_bytes=obj.stat().st_size,object_sha256=sha(obj),
    objects=objects,undefined_symbols=undefined,per_function_stack=usage,maximum_static_frame_bytes=max(r['bytes']for r in usage),disassembly_sha256=sha(HERE/'target/pointer.disassembly.txt'),
    linked=False,xbe_created=False,target_executed=False,limits='Actual Xbox-target object and individual static frames only. Compiler integer runtime call-chain frames are not included. No target-run or frame-rate/pixel-parity claim.')
(HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
