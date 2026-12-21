"""Build/run only the newly authored Windows Options source-port tests."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
OLD=BASE.parent/'front_end_fidelity'
COMPILER=Path('C:/msys64/mingw64/bin/g++.exe')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def old_pins():
    return {str(p.relative_to(OLD)):sha(p) for p in OLD.rglob('*') if p.is_file()}
def main():
    before=old_pins()
    out=HERE/'options_host';out.mkdir(exist_ok=True)
    exe=out/'options_test.exe'
    command=[str(COMPILER),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-fno-exceptions','-fno-rtti',
             '-fno-fast-math','-ffp-contract=off','-static','-Wl,--no-insert-timestamp',
             str(HERE/'options_test.cpp'),str(BASE/'native/options.cpp'),'-o',str(exe)]
    env=dict(os.environ);env['PATH']=str(COMPILER.parent)+os.pathsep+env.get('PATH','')
    built=subprocess.run(command,env=env,text=True,capture_output=True,timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
    (out/'build.log').write_text(built.stdout+built.stderr,encoding='utf-8')
    if built.returncode:raise RuntimeError(built.stderr)
    ran=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
    (out/'run.log').write_text(ran.stdout+ran.stderr,encoding='utf-8')
    if ran.returncode:raise RuntimeError(ran.stderr)
    assert before==old_pins(),'Earlier fidelity files changed during Options test'
    files=['native/options.hpp','native/options.cpp','native/options_words.hpp','tests/options_test.cpp','tests/build_options.py',
           'options_source/recover_options.py','options_source/source_evidence.json',
           'options_source/recover_defaults.py','options_source/defaults_evidence.json',
           'options_source/draw_contract.json','OPTIONS_PORT.md']
    report={'scope':'Original Options state/effect/draw-command translation, newly authored Windows execution only',
            'result':json.loads(ran.stdout),'command':command,'compiler_sha256':sha(COMPILER),'executable_sha256':sha(exe),
            'inputs':{name:sha(BASE/name) for name in files},'preserved_fidelity_file_count':len(before),
            'preserved_fidelity_files_before_after':before,'target_or_original_execution':False}
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'result':report['result'],'preserved_fidelity_files':len(before),'executable_sha256':sha(exe)}))
if __name__=='__main__':main()
