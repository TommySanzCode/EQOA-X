"""Actual async Windows reads of all original BGM files plus ownership failures."""
from pathlib import Path
import hashlib,json,os,subprocess,time
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'tests';out.mkdir(exist_ok=True)
    assets=ROOT/'assets';inventory=json.loads((assets/'inventory.json').read_text())['files']
    original={name:sha(assets/name) for name in inventory}
    assert len(original)==8 and all(original[n]==v['sha256'] for n,v in inventory.items())
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    sources=[HERE/n for n in ['reader.cpp','native_platform.cpp','reader_test.cpp']]
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',*[str(p) for p in sources],'-o',str(out/'test.exe')]
    build=subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
    (out/'compile.log').write_text(build.stdout);print(build.stdout,end='');build.check_returncode()
    fixture=out/f'actual_reads_{os.getpid()}_{time.time_ns()}'
    run=subprocess.run([str(out/'test.exe'),str(assets),str(fixture)],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=90)
    (out/'run.log').write_text(run.stdout);print(run.stdout,end='');run.check_returncode()
    report=json.loads(run.stdout.splitlines()[-1])
    copied={name:sha(fixture/name) for name in inventory}
    assert copied==original and all(sha(assets/n)==v for n,v in original.items())
    report.update(actual_readback_sha256=copied,original_assets_preserved=True,fixture=str(fixture),
                  inputs={p.name:sha(p) for p in sources+[HERE/'reader.hpp',Path(__file__)]},
                  source_contract_pins={str(p.relative_to(ROOT)):sha(p) for p in [ROOT/'source/iop_00001134.original.bin',ROOT/'source/iop_00000bb0.original.bin',assets/'inventory.json']},
                  compiler_sha256=sha(compiler),claim='Actual Windows file/thread adapter verified. Error injection is explicit. No Xbox execution, decoder, ring transport, mixer or PS2 equivalence claimed.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
