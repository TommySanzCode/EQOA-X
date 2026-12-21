"""Xbox COFF and per-function static frame audit; no emulator execution."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 spec=importlib.util.spec_from_file_location('event_build_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
 revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()
 if revision!=paths.REVISION:raise ValueError('Unreviewed SDK')
 files=[HERE/'events.hpp',HERE/'events.cpp',HERE/'callback_bridge.hpp',HERE/'callback_bridge.cpp',HERE/'compile_target.sh',Path(__file__),ROOT/'native_prototype/nxdk_build/build_sample.py']
 files.extend(HERE.parent/p for p in ('root_pointer_native/pointer.hpp','widget_hierarchy_native/hierarchy.hpp','hit_dispatch_contract/native/hit.hpp','callback_lists_native/callbacks.hpp'))
 pins={str(p):sha(p)for p in files};libraries={str(p):sha(p)for p in SDK.rglob('*.lib')}
 env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_EVENTSDK=paths.short_posix(SDK),EQOA_EVENTSROOT=paths.short_posix(HERE));env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
 target=HERE/'target';target.mkdir(exist_ok=True)
 r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,capture_output=True,text=True,timeout=60);(target/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode();units=[]
 for name in ('events','callback_bridge'):
  obj=target/(name+'.obj')
  if struct.unpack_from('<H',obj.read_bytes())[0]!=0x14c:raise ValueError('Not Xbox I386 COFF')
  read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--symbols',str(obj)],env=env,text=True);(target/(name+'_readobj.txt')).write_text(read)
  dis=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','-C',str(obj)],env=env,text=True);(target/(name+'_disassembly.txt')).write_text(dis)
  undefined=[]
  for part in read.split('Symbol {')[1:]:
   if 'IMAGE_SYM_UNDEFINED' in part:undefined.append(part.split('Name: ',1)[1].splitlines()[0].strip())
  allowed=('?produce@ntgui_pointer@eqoa@@','?pop@ntgui_hierarchy@eqoa@@','?dispatch@ntgui_hierarchy@eqoa@@','?invoke@ntgui_callbacks@eqoa@@','_memcpy')
  if any(not any(s.startswith(a)for a in allowed)for s in undefined):raise ValueError(('Unexpected import',undefined))
  frames=[]
  for row in (target/(name+'.su')).read_text().splitlines():
   function,bytes_,kind=row.split('\t');frames.append(dict(function=function,bytes=int(bytes_),kind=kind))
  if not frames or max(f['bytes']for f in frames)>512 or any(f['kind']!='static'for f in frames):raise ValueError('Unbounded static frame')
  units.append(dict(name=name,bytes=obj.stat().st_size,sha256=sha(obj),maximum_static_frame_bytes=max(f['bytes']for f in frames),frames=frames,imports=undefined))
 if any(sha(p)!=h for p,h in {**pins,**libraries}.items()):raise ValueError('Input changed')
 report=dict(status='compiled',units=units,inputs=pins,sdk_libraries=libraries,sdk_revision=revision,maximum_static_frame_bytes=max(u['maximum_static_frame_bytes']for u in units),target_executed=False)
 (target/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in ('inputs','sdk_libraries','units')}))
if __name__=='__main__':main()
