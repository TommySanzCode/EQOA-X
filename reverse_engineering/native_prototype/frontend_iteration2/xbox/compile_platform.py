"""Compile transport adapters only, using the existing immutable Xbox SDK."""
import hashlib,json,os,struct,subprocess,sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent.parent
ROOT=NATIVE.parent
SDK=ROOT/'vendor/nxdk'
sys.path.insert(0,str(NATIVE/'nxdk_build'))
from build_sample import short_posix,REVISION
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
libs={str(p.relative_to(SDK)):sha(p) for p in (SDK/'lib').glob('*.lib')}
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(SDK),EQOA_LINK_DIR=short_posix(HERE))
result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'compile_platform.sh')],env=env,cwd=HERE,capture_output=True,text=True,timeout=90)
(HERE/'compile_platform.log').write_text(result.stdout+result.stderr,encoding='utf-8')
if result.returncode:print(result.stdout+result.stderr);result.check_returncode()
assert libs=={str(p.relative_to(SDK)):sha(p) for p in (SDK/'lib').glob('*.lib')}
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
objects={}
for name in ('audio_output','presentation'):
    obj=HERE/f'objects/{name}.obj';data=obj.read_bytes();assert struct.unpack_from('<H',data)[0]==0x14c
    info=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols','--relocations',str(obj)],env=env,capture_output=True,text=True,check=True)
    (HERE/f'objects/{name}.readobj.txt').write_text(info.stdout,encoding='utf-8')
    objects[name]={'bytes':len(data),'sha256':sha(obj),'machine':'I386','source_sha256':sha(HERE/f'{name}.cpp')}
report={'status':'compiled only','sdk_revision':REVISION,'target_execution':False,'sdk_archives_unchanged':libs,'objects':objects}
(HERE/'platform_compile.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'status':report['status'],'objects':objects}))
