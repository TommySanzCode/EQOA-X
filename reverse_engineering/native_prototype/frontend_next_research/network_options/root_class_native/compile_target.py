"""Compile and inspect three isolated Xbox objects; never launch xemu."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk';TARGET=HERE/'target';TARGET.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('rootclass_sdk_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
script=HERE/'compile_target.sh';units=('root','factory','root_properties')
script.write_text('#!/usr/bin/env bash\nset -euo pipefail\nexport NXDK_DIR="${EQOA_ROOTCLASS_SDK:?}"\nexport PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"\ncd "${EQOA_ROOTCLASS_ROOT:?}"\nmkdir -p target\n'+''.join(f'nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=1024 -fstack-usage -MD -MF target/{u}.d -c {u}.cpp -o target/{u}.obj\n'for u in units))
pins={str(p):sha(p)for p in(script,Path(__file__),*(HERE/f'{u}.{ext}'for u in units for ext in('hpp','cpp')),HERE/'metadata.inc',HERE/'packet_template.inc')}
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_ROOTCLASS_SDK=paths.short_posix(SDK),EQOA_ROOTCLASS_ROOT=paths.short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(script)],env=env,cwd=HERE,text=True,capture_output=True,timeout=60);(TARGET/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');objects=[]
for unit in units:
 obj=TARGET/f'{unit}.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
 read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True);(TARGET/f'{unit}.readobj.txt').write_text(read)
 assembly=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d','--no-show-raw-insn',str(obj)],env=env,text=True);(TARGET/f'{unit}.disassembly.txt').write_text(assembly)
 imports=[]
 for block in read.split('  Symbol {')[1:]:
  if 'Section: IMAGE_SYM_UNDEFINED'in block:imports.append(next(line.strip()[6:]for line in block.splitlines()if line.strip().startswith('Name: ')))
 assert all(v in('_memcpy','_memset','_memcmp')or 'ntgui_live_geometry'in v or 'ntgui_root_properties'in v or 'ntgui_properties'in v for v in imports),imports
 usage=[]
 for line in(TARGET/f'{unit}.su').read_text().splitlines():
  name,size,kind=line.split('\t');assert kind=='static';usage.append(dict(function=name,bytes=int(size),kind=kind))
 assert usage and max(v['bytes']for v in usage)<=1024
 for name in(TARGET/f'{unit}.d').read_text().replace('\\\n',' ').split(': ',1)[1].split():
  if name.startswith('/')and len(name)>2 and name[2]=='/':name=name[1]+':'+name[2:]
  p=Path(name);p=(p if p.is_absolute()else HERE/p).resolve(strict=True);pins[str(p)]=sha(p)
 objects.append(dict(unit=unit,object_bytes=obj.stat().st_size,object_sha256=sha(obj),undefined_symbols=imports,per_function_stack=usage,maximum_static_frame_bytes=max(v['bytes']for v in usage)))
assert all(sha(Path(p))==h for p,h in pins.items())
report=dict(status='compiled',machine='I386',sdk_revision=revision,source_pins=pins,objects=objects,xbe_created=False,emulator_executed=False,scope='Separate Xbox COFF compilation, source dependencies and individual frame inspection; no complete root rendering or target execution claimed.')
(TARGET/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='compiled',objects=[{k:v for k,v in r.items()if k not in('undefined_symbols','per_function_stack')}for r in objects]),indent=2))
