"""Build the real Xbox property object; no target execution is implied."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 spec=importlib.util.spec_from_file_location('property_build_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
 revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
 pins={str(p):sha(p)for p in(HERE/'property.hpp',HERE/'property.cpp',HERE/'compile_target.sh',Path(__file__))}
 env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_PROPERTY_SDK=paths.short_posix(SDK),EQOA_PROPERTY_ROOT=paths.short_posix(HERE))
 r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,cwd=HERE,text=True,capture_output=True,timeout=60);(HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');obj=HERE/'target/property.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
 read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True);(HERE/'target/readobj.txt').write_text(read)
 imports=[]
 for block in read.split('  Symbol {')[1:]:
  if 'Section: IMAGE_SYM_UNDEFINED'in block:imports.append(next(line.strip()[6:]for line in block.splitlines()if line.strip().startswith('Name: ')))
 assert all(s in('_memcpy','_memcmp')or('run'in s and'ntgui_label'in s)for s in imports),imports
 listing=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d','--no-show-raw-insn',str(obj)],env=env,text=True);(HERE/'target/disassembly.txt').write_text(listing)
 usage=[]
 for line in(HERE/'target/property.su').read_text().splitlines():
  fn,size,kind=line.split('\t');assert kind=='static';usage.append(dict(function=fn,bytes=int(size),kind=kind))
 for word in(HERE/'target/property.d').read_text().replace('\\\n',' ').split(': ',1)[1].split():
  if word.startswith('/')and len(word)>2 and word[2]=='/':word=word[1]+':'+word[2:]
  p=Path(word);p=(p if p.is_absolute()else HERE/p).resolve(strict=True);pins[str(p)]=sha(p)
 assert usage and max(row['bytes']for row in usage)<=512
 assert all(sha(p)==v for p,v in pins.items())
 report=dict(status='compiled',machine='I386',sdk_revision=revision,object_bytes=obj.stat().st_size,object_sha256=sha(obj),undefined_symbols=imports,maximum_static_frame_bytes=max(row['bytes']for row in usage),per_function_stack=usage,source_pins=pins,xbe_created=False,target_executed=False,scope='Original property adapter target object; frozen Label ellipsis refresh and runtime memory functions remain linked dependencies. Individual frame sizes are not a complete call-chain stack proof.')
 (HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','per_function_stack')},indent=2))
if __name__=='__main__':main()
