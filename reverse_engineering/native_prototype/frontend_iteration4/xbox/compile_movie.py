from pathlib import Path
import hashlib,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent.parent
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(ROOT/'vendor/nxdk'),EQOA_LINK_DIR=short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'compile_movie.sh')],env=env,capture_output=True,text=True)
(HERE/'movie_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
objects={}
for name in ['movie_player','movie_xbox']:
 p=HERE/'movie_compile'/f'{name}.obj';data=p.read_bytes();assert struct.unpack_from('<H',data)[0]==0x14c
 objects[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'machine':'I386'}
report={'objects':objects,'target_execution':False,'linked':False}
(HERE/'movie_compile.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
