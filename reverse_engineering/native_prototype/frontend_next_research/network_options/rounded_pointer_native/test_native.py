"""Native all-group geometry versus original-instruction records."""
from pathlib import Path
import hashlib,json,os,subprocess,sys
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'rounded_pointer_contract'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
provenance=json.loads((HERE/'sample_provenance.json').read_text())
for n,h in provenance['inputs'].items():assert sha(SOURCE/n)==h,n
assert sha(HERE/'sample_words.hpp')==provenance['output_sha256']
source=json.loads((SOURCE/'geometry_verification.json').read_text());assert source['status']=='passed'
rows=source['rows'];cases=[];expected=[]
for r in rows:
    cases.append([r[n]for n in('x','y','width','height','bias','origin_x','origin_y','bank')])
    row=[0]
    for group in r['groups']:
        row.extend((group['offset'],group['primitive'],len(group['xy'])))
        row.extend(v for xy in group['xy']for v in xy);row.extend([0]*(36-2*len(group['xy'])))
    expected.append(row)
compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic','-fno-fast-math','-ffp-contract=off','pointer.cpp','host_test.cpp','-o','host_test.exe']
subprocess.run(cmd,cwd=HERE,env=env,check=True)
payload=str(len(cases))+'\n'+'\n'.join(' '.join(map(str,c))for c in cases)+'\n';(HERE/'host_input.txt').write_text(payload)
r=subprocess.run([str(HERE/'host_test.exe'),'generate'],input=payload,capture_output=True,text=True,cwd=HERE,env=env,check=True)
(HERE/'host_output.txt').write_text(r.stdout);actual=[list(map(int,s.split()))for s in r.stdout.splitlines()]
assert actual==expected
boundary=json.loads(subprocess.check_output([str(HERE/'host_test.exe')],cwd=HERE,env=env,text=True))
report=dict(status='passed',original_cases=len(rows),compared_fields=sum(map(len,expected)),original_instructions=source['original_instructions'],
    boundary_checks=boundary['checks'],compiler_command=cmd,source_geometry_sha256=sha(SOURCE/'geometry_verification.json'),
    inputs={n:sha(HERE/n)for n in('pointer.hpp','pointer.cpp','sample_words.hpp','sample_provenance.json','generate_samples.py','host_test.cpp','test_native.py')},
    limits='Geometry only: 21 groups/310 original packed positions, no source color substitution, raster, framebuffer or target run.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','original_cases','compared_fields','original_instructions','boundary_checks')}))
