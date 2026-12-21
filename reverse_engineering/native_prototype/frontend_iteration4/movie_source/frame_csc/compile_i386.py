"""Compile-only actual original-Xbox codegen inspection; no link or execution."""
from pathlib import Path
import hashlib,json,os,re,struct,subprocess,sys
HERE=Path(__file__).resolve().parent;M=HERE.parents[1];ROOT=M.parents[1]
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix
out=HERE/'i386';out.mkdir(exist_ok=True)
sources=[M/'native/movie_color_frame.cpp',M/'native/movie_color_frame.hpp']
pins={str(p.relative_to(M)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_CSC_SDK=short_posix(ROOT/'vendor/nxdk'),EQOA_CSC_DIR=short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'compile_i386.sh')],cwd=HERE,env=env,capture_output=True,text=True)
(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
assert pins=={str(p.relative_to(M)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
obj=out/'movie_color_frame.obj';data=obj.read_bytes();assert struct.unpack_from('<H',data)[0]==0x14c
section_count=struct.unpack_from('<H',data,2)[0];optional_size=struct.unpack_from('<H',data,16)[0]
sections={}
for i in range(section_count):
    at=20+optional_size+40*i;name=data[at:at+8].rstrip(b'\0').decode('ascii')
    size,offset=struct.unpack_from('<II',data,at+16);flags=struct.unpack_from('<I',data,at+36)[0]
    sections[name]=dict(size=size,offset=offset,flags=flags)
assert sections['.rdata']['size']==4144 and not sections['.rdata']['flags']&0x80000000
assert sections['.data']['size']==0 and sections['.bss']['size']==0
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
def inspect(tool,args):
    r=subprocess.run(['C:/msys64/mingw64/bin/'+tool,*args,str(obj)],env=env,capture_output=True,text=True);r.check_returncode();return r.stdout
disasm=inspect('llvm-objdump.exe',['-dr','--demangle']);(out/'disassembly.txt').write_text(disasm)
symbols=inspect('llvm-nm.exe',['--demangle']);(out/'symbols.txt').write_text(symbols)
readobj=inspect('llvm-readobj.exe',['--sections','--symbols','--relocations']);(out/'readobj.txt').write_text(readobj)
instructions=[]
for line in disasm.splitlines():
    match=re.match(r'\s*[0-9a-f]+:\s+(?:[0-9a-f]{2}\s+)+\s*([a-z][a-z0-9]*)\s*(.*)',line)
    if match:instructions.append((match[1],match[2]))
assert instructions
assert not any(m.startswith(('call','div','idiv')) for m,a in instructions),'Unexpected per-pixel call/division'
assert not any('xmm' in a or 'ymm' in a or 'zmm' in a or re.search(r'\bmm[0-7]\b',a) for m,a in instructions),'Unexpected SIMD'
assert not re.search(r'^\s+U\s',symbols,re.M),'Unexpected external runtime dependency'
assert '.CRT' not in readobj,'Unexpected dynamic initialization'
frames=[]
for line in (out/'movie_color_frame.su').read_text().splitlines():
    name,size,kind=line.rsplit('\t',2);frames.append(dict(name=name,bytes=int(size),kind=kind))
report=dict(compiled_only=True,xbox_executed=False,machine='IMAGE_FILE_MACHINE_I386',source_pins=pins,object_sha256=hashlib.sha256(data).hexdigest(),read_only_table_bytes=4144,mutable_static_bytes=0,instruction_count=len(instructions),calls=0,integer_divisions=0,simd_instructions=0,external_runtime_dependencies=0,stack_frames=frames)
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
