"""Compile both owned Label objects for Xbox and record actual dependencies."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 spec=importlib.util.spec_from_file_location('label_build_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
 revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
 pins={str(p):sha(p)for p in [HERE/n for n in('label.hpp','label.cpp','font_measure.hpp','font_measure.cpp','compile_target.sh','compile_target.py')]}
 env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_LABEL_SDK=paths.short_posix(SDK),EQOA_LABEL_ROOT=paths.short_posix(HERE))
 r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,cwd=HERE,text=True,capture_output=True,timeout=60);(HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');objects=[];usage=[]
 for name in('label','font_measure'):
  p=HERE/f'target/{name}.obj';assert struct.unpack_from('<H',p.read_bytes())[0]==0x14c
  read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(p)],env=env,text=True);(HERE/f'target/{name}.readobj.txt').write_text(read)
  imports=[]
  for block in read.split('  Symbol {')[1:]:
   if 'Section: IMAGE_SYM_UNDEFINED'in block:imports.append(next(line.strip()[6:]for line in block.splitlines()if line.strip().startswith('Name: ')))
  assert all(s in('_memcpy','__fltused')or('destroy' in s and 'ntgui_callbacks'in s)or('measure'in s and'ntgui_text_draw'in s)for s in imports),imports
  objects.append(dict(name=name,bytes=p.stat().st_size,sha256=sha(p),undefined_symbols=imports))
  listing=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d','--no-show-raw-insn',str(p)],env=env,text=True);(HERE/f'target/{name}.disassembly.txt').write_text(listing)
  for line in(HERE/f'target/{name}.su').read_text().splitlines():
   fn,size,kind=line.split('\t');assert kind=='static';usage.append(dict(function=fn,bytes=int(size),kind=kind))
  for word in(HERE/f'target/{name}.d').read_text().replace('\\\n',' ').split(': ',1)[1].split():
   if word.startswith('/')and len(word)>2 and word[2]=='/':word=word[1]+':'+word[2:]
   dep=Path(word);dep=(dep if dep.is_absolute()else HERE/dep).resolve(strict=True);pins[str(dep)]=sha(dep)
 assert usage and max(row['bytes']for row in usage)<=512
 assert all(sha(p)==v for p,v in pins.items())
 report=dict(status='compiled',machine='I386',sdk_revision=revision,objects=objects,maximum_static_frame_bytes=max(row['bytes']for row in usage),per_function_stack=usage,source_pins=pins,xbe_created=False,target_executed=False,scope='Production Label lifecycle and font adapter objects; callback owner, shared measurement owner and runtime memcpy/float marker are explicit linked dependencies. Individual frames do not establish total call-chain stack or target execution.')
 (HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('per_function_stack','source_pins')},indent=2))
if __name__=='__main__':main()
