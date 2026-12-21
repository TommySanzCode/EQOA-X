"""Check source-pinned original MCERR draw arguments and compiled layout output."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    subprocess.run([sys.executable,str(HERE/'recover_startup_view.py')],check=True)
    evidence=json.loads((HERE/'startup_view_source.json').read_text())
    source=PROJECT.parent/'frontend_iteration4/storage_source'
    # Independent original draw-call argument checks. These are evidence checks,
    # not a claim that Ghidra output or this harness executes the original game.
    addresses=[0xa01378,0xa01550,0xa016e8,0xa019e0,0xa01ba0,0xa01dd8,0xa01f08,0xa02088,0xa022d8,0xa025d0,0xa028e8,0xa02b68]
    widths=[470,470,470,500,350,580,350,550,550,550,550,490]
    for va,width in zip(addresses,widths):
        text=(source/f'{va:08x}.c').read_text()
        assert 'VIUIWindow::CountLines' in text and hex(width-40) in text
        assert hex(width) in text or f'{width},' in text
        assert 'VIUIWindow::TextBox' in text and '0x14,0,' in text
    assert b'%S\n\n%S\0'.decode('ascii')==evidence['literals']['0x8860']
    out=HERE/'startup_memory_view_host';out.mkdir(exist_ok=True)
    sources=[HERE/'startup_memory_view_test.cpp',PROJECT/'native/startup_memory_view.cpp']
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    r=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',*[str(p)for p in sources],'-o',str(out/'test.exe')],env=env,capture_output=True,text=True)
    (out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    r=subprocess.run([str(out/'test.exe')],env=env,capture_output=True,text=True)
    (out/'run.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr,end='');r.check_returncode()
    report=json.loads(r.stdout);report['source_functions_pinned']=len(evidence['functions']);report['source_evidence_sha256']=sha(HERE/'startup_view_source.json')
    report['inputs']={str(p.relative_to(PROJECT)):sha(p)for p in [*sources,PROJECT/'native/startup_memory.hpp',PROJECT/'native/startup_memory_view.hpp',PROJECT/'native/generated/startup_memory_words.hpp',HERE/'recover_startup_view.py',Path(__file__)]}
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
