"""Compile packets producer for Xbox with a finite frame and symbol audit."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 spec=importlib.util.spec_from_file_location('packets_build_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
 revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()
 if revision!=paths.REVISION:raise ValueError('Unreviewed SDK')
 pins={str(p):sha(p) for p in (HERE/'packets.hpp',HERE/'packets.cpp',HERE/'shared_helpers.inc',HERE.parent/'widget_packets_native/metadata.hpp',HERE.parent/'widget_packets_native/packets.hpp',HERE/'compile_target.sh',Path(__file__),ROOT/'native_prototype/nxdk_build/build_sample.py')}
 libraries={str(p):sha(p) for p in SDK.rglob('*.lib')}
 env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_PACKETSSDK=paths.short_posix(SDK),EQOA_PACKETSROOT=paths.short_posix(HERE));env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
 target=HERE/'target';target.mkdir(exist_ok=True)
 p=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,text=True,capture_output=True,timeout=60);(target/'compile.log').write_text(p.stdout+p.stderr);p.check_returncode()
 obj=target/'packets.obj'
 if struct.unpack_from('<H',obj.read_bytes())[0]!=0x14c:raise ValueError('Not I386 COFF')
 read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--symbols',str(obj)],env=env,text=True);(target/'packets_readobj.txt').write_text(read)
 dis=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','-C',str(obj)],env=env,text=True);(target/'packets_disassembly.txt').write_text(dis)
 undefined=[]
 for part in read.split('Symbol {')[1:]:
  if 'IMAGE_SYM_UNDEFINED' in part:undefined.append(part.split('Name: ',1)[1].splitlines()[0].strip())
 if undefined:raise ValueError('Unexpected external symbols: '+repr(undefined))
 stack=[]
 for line in (target/'packets.su').read_text().splitlines():
  function,size,kind=line.split('\t');stack.append(dict(function=function,bytes=int(size),kind=kind))
 if not stack or max(r['bytes'] for r in stack)>256 or any(r['kind']!='static' for r in stack):raise ValueError('Unbounded frame')
 if any(sha(p)!=h for p,h in {**pins,**libraries}.items()):raise ValueError('Input changed')
 report=dict(status='compiled',sdk_revision=revision,object_sha256=sha(obj),object_bytes=obj.stat().st_size,maximum_static_frame_bytes=max(r['bytes'] for r in stack),stack=stack,inputs=pins,sdk_libraries=libraries,undefined_symbols=undefined,target_executed=False)
 (target/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('inputs','sdk_libraries','stack')}))
if __name__=='__main__':main()

