from pathlib import Path
import hashlib,json,os,struct,subprocess,sys
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent.parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(NATIVE/'nxdk_build'))
from build_sample import short_posix
env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(NATIVE.parent/'vendor/nxdk'),EQOA_LINK_DIR=short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'compile_decoder_target.sh')],env=env,capture_output=True,text=True,timeout=120)
(HERE/'decoder_target_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
objects=[]
for p in sorted((HERE/'decoder_target').glob('*.obj')):
    data=p.read_bytes();assert struct.unpack_from('<H',data)[0]==0x14c
    objects.append({'name':p.name,'bytes':len(data),'machine':'I386','sha256':hashlib.sha256(data).hexdigest()})
assert len(objects)==9
report={'objects':objects,'linked':False,'xbox_execution':False,'upstream_source_modified':False}
(HERE/'decoder_target/verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
