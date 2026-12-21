"""Isolated Xbox compilation of Driver/Player; no game target or live emulator."""
from pathlib import Path
import hashlib,json,os,subprocess,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix,REVISION
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    sdk=ROOT/'vendor/nxdk';revision=subprocess.check_output(['git','-C',str(sdk),'rev-parse','HEAD'],text=True).strip();assert revision==REVISION
    env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(sdk),EQOA_BATTLE_DIR=short_posix(HERE))
    command=['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'check_driver_target.sh')]
    run=subprocess.run(command,env=env,text=True,capture_output=True,timeout=90)
    out=HERE/'tests/driver_target';out.mkdir(parents=True,exist_ok=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stderr
    objects={}
    for name in ['driver','stream_voice']:
        p=out/(name+'.obj');assert 'IMAGE_FILE_MACHINE_I386'in(out/(name+'.readobj.txt')).read_text();objects[name]=dict(bytes=p.stat().st_size,sha256=sha(p))
    inputs=[HERE/n for n in ['driver.hpp','driver.cpp','stream_voice.hpp','stream_voice.cpp','stream_ring.hpp','file_reader/reader.hpp','check_driver_target.sh']]+[Path(__file__),HERE.parents[1]/'frontend_iteration6/native/ui_audio_gaussian.hpp']
    report=dict(sdk_revision=revision,objects=objects,inputs={str(p):sha(p)for p in inputs},scope='Xbox COFF compilation only; no linked XBE or target execution.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='passed',objects=objects)))
if __name__=='__main__':main()
