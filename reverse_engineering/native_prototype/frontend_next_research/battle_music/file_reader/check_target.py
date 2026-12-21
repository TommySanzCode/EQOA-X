"""Compile this isolated adapter for Xbox; never link or modify a game target."""
from pathlib import Path
import hashlib,json,os,subprocess,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix,REVISION
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    sdk=ROOT/'vendor/nxdk'
    revision=subprocess.check_output(['git','-C',str(sdk),'rev-parse','HEAD'],text=True).strip()
    assert revision==REVISION
    out=HERE/'tests';out.mkdir(exist_ok=True)
    env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(sdk),EQOA_READER_DIR=short_posix(HERE))
    cmd=['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'check_target.sh')]
    run=subprocess.run(cmd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
    (out/'target_compile.log').write_text(run.stdout);print(run.stdout,end='');run.check_returncode()
    objects={}
    for name in ['reader','native_platform']:
        p=out/'target'/f'{name}.obj';text=(out/'target'/f'{name}.readobj.txt').read_text()
        assert 'IMAGE_FILE_MACHINE_I386' in text
        objects[name]=dict(bytes=p.stat().st_size,sha256=sha(p))
    report=dict(sdk_revision=revision,inputs={p.name:sha(p) for p in [HERE/'reader.hpp',HERE/'reader.cpp',HERE/'native_platform.cpp',HERE/'check_target.sh',Path(__file__)]},objects=objects,
                scope='Xbox COFF compilation only. No linked XBE, emulator execution or audio output validation.')
    (out/'target_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
