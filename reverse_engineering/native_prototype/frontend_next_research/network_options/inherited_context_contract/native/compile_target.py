"""Compile only the inherited-context value adapter; SDK libraries stay intact."""
from pathlib import Path
import hashlib,importlib.util,json,os,re,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[4];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 spec=importlib.util.spec_from_file_location('context_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
 revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()
 if revision!=paths.REVISION:raise ValueError('Unreviewed SDK')
 pins={str(p):sha(p)for p in(HERE/'context.hpp',HERE/'context.cpp',HERE/'compile_target.sh',Path(__file__))};libraries={str(p):sha(p)for p in SDK.rglob('*.lib')}
 env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',INHERITED_SDK=paths.short_posix(SDK),INHERITED_ROOT=paths.short_posix(HERE));env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
 r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,text=True,capture_output=True,timeout=60)
 (HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 obj=HERE/'target/context.obj'
 if struct.unpack_from('<H',obj.read_bytes())[0]!=0x14c:raise ValueError('Not I386')
 read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--symbols',str(obj)],env=env,text=True);(HERE/'target/readobj.txt').write_text(read)
 undefined=[]
 for block in read.split('Symbol {')[1:]:
  if 'IMAGE_SYM_UNDEFINED' in block:undefined.append(re.search(r'Name: (.+)',block).group(1).strip())
 if any(s!='_memcpy'for s in undefined):raise ValueError(('Unexpected external symbol',undefined))
 dis=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','-C',str(obj)],env=env,text=True);(HERE/'target/disassembly.txt').write_text(dis)
 stack=[]
 for line in(HERE/'target/context.su').read_text().splitlines():
  name,size,kind=line.split('\t');stack.append(dict(function=name,bytes=int(size),kind=kind))
 if not stack or max(r['bytes']for r in stack)>128 or any(r['kind']!='static'for r in stack):raise ValueError('Unbounded static frame')
 if any(sha(p)!=h for p,h in {**pins,**libraries}.items()):raise ValueError('Source or SDK library changed')
 report=dict(status='compiled',sdk_revision=revision,object_sha256=sha(obj),object_bytes=obj.stat().st_size,maximum_static_frame_bytes=max(r['bytes']for r in stack),stack=stack,source_pins=pins,sdk_libraries=libraries,undefined_symbols=undefined,target_executed=False,xbe_created=False)
 (HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','object_sha256','object_bytes','maximum_static_frame_bytes')}))
if __name__=='__main__':main()
