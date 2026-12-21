"""Compile generic lifecycle plus its frozen property dependency without changing SDK files."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk';PROPERTIES=HERE.parent/'widget_properties_native'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 spec=importlib.util.spec_from_file_location('factory_build_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
 revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()
 if revision!=paths.REVISION:raise ValueError('Unreviewed SDK')
 pins={str(p):sha(p) for p in (HERE/'factory.hpp',HERE/'factory.cpp',HERE/'metadata.inc',HERE/'children.hpp',HERE/'children.cpp',PROPERTIES/'properties.hpp',PROPERTIES/'properties.cpp',PROPERTIES/'metadata.inc',HERE/'compile_target.sh',Path(__file__),ROOT/'native_prototype/nxdk_build/build_sample.py')};libraries={str(p):sha(p) for p in SDK.rglob('*.lib')}
 env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',FACTORY_SDK=paths.short_posix(SDK),FACTORY_ROOT=paths.short_posix(HERE));env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
 target=HERE/'target';target.mkdir(exist_ok=True)
 built=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,text=True,capture_output=True,timeout=60);(target/'compile.log').write_text(built.stdout+built.stderr);built.check_returncode()
 reports=[];undefined=set();defined=set()
 for name in ('factory','properties','children'):
  obj=target/(name+'.obj')
  if struct.unpack_from('<H',obj.read_bytes())[0]!=0x14c:raise ValueError('Not I386 COFF')
  read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--symbols',str(obj)],env=env,text=True);(target/(name+'_readobj.txt')).write_text(read)
  for part in read.split('Symbol {')[1:]:
   symbol=part.split('Name: ',1)[1].splitlines()[0].strip()
   if 'IMAGE_SYM_UNDEFINED' in part:undefined.add(symbol)
   elif 'StorageClass: External ' in part:defined.add(symbol)
  dis=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','-C',str(obj)],env=env,text=True);(target/(name+'_disassembly.txt')).write_text(dis)
  stack=[]
  for line in (target/(name+'.su')).read_text().splitlines():
   function,size,kind=line.split('\t');stack.append(dict(function=function,bytes=int(size),kind=kind))
  if not stack or max(row['bytes'] for row in stack)>256 or any(row['kind']!='static' for row in stack):raise ValueError('Unbounded frame')
  reports.append(dict(name=name,object=str(obj),object_sha256=sha(obj),object_bytes=obj.stat().st_size,maximum_static_frame_bytes=max(row['bytes'] for row in stack),stack=stack))
 remaining=undefined-defined
 if not remaining<={'_memcpy','_memset'}:raise ValueError('Unexpected external symbols: '+repr(sorted(remaining)))
 if any(sha(path)!=digest for path,digest in {**pins,**libraries}.items()):raise ValueError('Input or SDK library changed')
 report=dict(status='compiled',sdk_revision=revision,objects=reports,source_pins=pins,sdk_libraries=libraries,external_symbols=sorted(remaining),maximum_static_frame_bytes=max(row['maximum_static_frame_bytes'] for row in reports),target_executed=False,xbe_created=False)
 (target/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status=report['status'],objects=[{k:v for k,v in row.items() if k!='stack'} for row in reports],external_symbols=report['external_symbols'])))
if __name__=='__main__':main()
