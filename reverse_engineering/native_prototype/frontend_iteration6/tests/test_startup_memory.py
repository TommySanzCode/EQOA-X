from pathlib import Path
import hashlib
import json
import os
import subprocess

HERE=Path(__file__).resolve().parent
OUT=HERE/'startup_memory_host'
OUT.mkdir(exist_ok=True)
NATIVE=HERE.parent.parent
RE=NATIVE.parent
source=HERE/'startup_memory_test.cpp'
header=HERE.parent/'native/startup_memory.hpp'
contract=NATIVE/'frontend_next_research/NODE30_CONTRACT.json'
evidence=json.loads(contract.read_text())
assert evidence['node_count']==12 and evidence['all_outgoing_edges_accounted_for']
original=RE/'module_research/recovered_AUT/MCERR.REL'
assert hashlib.sha256(original.read_bytes()).hexdigest()==evidence['original_mc_rel_sha256']
for item in evidence['nodes']:
    offset=int(item['rel_offset'],16)
    assert hashlib.sha256(original.read_bytes()[offset:offset+item['bytes']]).hexdigest()==item['original_sha256']
frozen=NATIVE/'frontend_iteration5'
# Preserve every live FRT5 native source while the sibling draft is tested.
def pins():
    return {str(p.relative_to(frozen)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (frozen/'native').rglob('*') if p.is_file() and p.suffix in ('.hpp','.cpp','.c','.h')}
before=pins()
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off',
    '-Wall','-Wextra','-Werror',str(source),'-o',str(OUT/'test.exe')]
build=subprocess.run(cmd,env=env,capture_output=True,text=True)
(OUT/'compile.log').write_text(build.stdout+build.stderr);build.check_returncode()
run=subprocess.run([str(OUT/'test.exe')],env=env,capture_output=True,text=True)
(OUT/'run.log').write_text(run.stdout+run.stderr);run.check_returncode()
assert before==pins()
report=json.loads(run.stdout)
support=RE/'module_research/recovered_AUT/SUPPORT.REL'
assert support.read_bytes()[0x105e78:0x105e7b]==b'%s\0'
report['source_words_pinned']=evidence['source_words']
report['frt5_native_files_preserved']=len(before)
report['inputs']={str(p.relative_to(RE)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
    for p in (source,header,contract,original,support)}
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
