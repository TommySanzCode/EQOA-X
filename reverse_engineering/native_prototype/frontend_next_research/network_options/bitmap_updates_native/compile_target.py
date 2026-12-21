"""Compile the isolated real Xbox update object; no XBE or emulator."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('update_sdk_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
script=HERE/'compile_target.sh'
script.write_text('#!/usr/bin/env bash\nset -euo pipefail\nexport NXDK_DIR="${EQOA_BITMAP_UPDATES_SDK:?}"\nexport PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"\ncd "${EQOA_BITMAP_UPDATES_ROOT:?}"\nmkdir -p target\nnxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=512 -fstack-usage -MD -MF target/update.d -c update.cpp -o target/update.obj\n',encoding='utf-8',newline='\n')
pins={str(p):sha(p)for p in (HERE/'update.hpp',HERE/'update.cpp',script,Path(__file__),ROOT/'native_prototype/nxdk_build/build_sample.py')}
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_BITMAP_UPDATES_SDK=paths.short_posix(SDK),EQOA_BITMAP_UPDATES_ROOT=paths.short_posix(HERE))
result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(script)],env=env,cwd=HERE,text=True,capture_output=True,timeout=60)
(HERE/'target').mkdir(exist_ok=True);(HERE/'target/compile.log').write_text(result.stdout+result.stderr,encoding='utf-8',newline='\n');result.check_returncode()
obj=HERE/'target/update.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True);(HERE/'target/readobj.txt').write_text(read,encoding='utf-8',newline='\n')
listing=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d','--no-show-raw-insn',str(obj)],env=env,text=True);(HERE/'target/disassembly.txt').write_text(listing,encoding='utf-8',newline='\n')
imports=[]
for block in read.split('  Symbol {')[1:]:
 if 'Section: IMAGE_SYM_UNDEFINED'in block:imports.append(next(line.strip()[6:]for line in block.splitlines()if line.strip().startswith('Name: ')))
assert all(s in ('_memcpy','_memset','__alldiv')for s in imports),imports
usage=[]
for line in (HERE/'target/update.su').read_text().splitlines():
 name,size,kind=line.split('\t');assert kind=='static';usage.append(dict(function=name,bytes=int(size),kind=kind))
assert usage and max(row['bytes']for row in usage)<=512
for name in(HERE/'target/update.d').read_text().replace('\\\n',' ').split(': ',1)[1].split():
 if name.startswith('/')and len(name)>2 and name[2]=='/':name=name[1]+':'+name[2:]
 p=Path(name);p=(p if p.is_absolute()else HERE/p).resolve(strict=True);pins[str(p)]=sha(p)
assert all(sha(Path(p))==h for p,h in pins.items())
report=dict(status='compiled',machine='I386',sdk_revision=revision,source_pins=pins,object_bytes=obj.stat().st_size,object_sha256=sha(obj),undefined_symbols=imports,per_function_stack=usage,maximum_static_frame_bytes=max(row['bytes']for row in usage),xbe_created=False,emulator_executed=False,scope='Xbox COFF object and individual stack-frame inspection; imported actual update/text services and actual target execution remain separate.')
(HERE/'target/verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','per_function_stack')},indent=2))
