"""Pre-freeze compiler probe authorized by the shared-code owner; no link."""
import os,sys,time
sys.dont_write_bytecode=True
from build import HERE,PROJECT,SDK,short_posix,run,sha,write,preserved
UNITS={'main':'main.cpp','xbox_pad':'xbox_pad.cpp','options':'../native/options.cpp',
       'ui_geometry':'../native/ui_geometry.cpp','renderer':'../native/renderer.cpp',
       'runtime':'../native/runtime.cpp','assets':'../assets/assets.cpp',
       'title_animation':'../../front_end_fidelity/native/title_animation.cpp'}
def main():
    (HERE/'translation_units.tsv').write_text(''.join(name+'\t'+relative+'\n' for name,relative in UNITS.items()),encoding='utf-8',newline='\n')
    sources={relative:sha(HERE/relative) for relative in UNITS.values()}
    before=preserved()
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(SDK),
                                    EQOA_LINK_DIR=short_posix(HERE),EQOA_COMPILE_ONLY='1')
    command=['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'build.sh')];start=time.monotonic()
    built=run(command,cwd=HERE,env=env,text=True,capture_output=True,timeout=180)
    (HERE/'probe_compile.log').write_text(built.stdout+built.stderr,encoding='utf-8')
    after={relative:sha(HERE/relative) for relative in UNITS.values()}
    assert before==preserved(),'Prior frozen files changed'
    report={'status':'compiled_objects' if built.returncode==0 else 'compile_failed','exit_code':built.returncode,
            'seconds':round(time.monotonic()-start,3),'command':command,'translation_units':UNITS,
            'source_sha256_before':sources,'source_sha256_after':after,'sources_changed_during_probe':sources!=after,
            'prior_files_preserved':len(before),'linked':False,'target_executed':False}
    write('probe_compile.json',report)
    print((HERE/'probe_compile.log').read_text(encoding='utf-8')[-14000:])
    raise SystemExit(built.returncode)
if __name__=='__main__':main()
