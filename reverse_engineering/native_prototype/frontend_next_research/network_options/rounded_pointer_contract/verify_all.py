"""Reproduce rounded source contracts without modifying frozen dependencies."""
from pathlib import Path
import hashlib,json,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
FROZEN=('initial_screen','initial_input_contract','focus_navigation_contract','initial_composition_contract','pane_geometry_contract','pane_raster_native')
SKIP={'cache','settings','__pycache__','ghidra_project'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
before={str(p.relative_to(HERE.parent)):sha(p)for name in FROZEN for p in(HERE.parent/name).rglob('*')if p.is_file()and not any(part in SKIP for part in p.parts)}
subprocess.run([sys.executable,'source_tools.py'],cwd=HERE,check=True)
suites=[]
for test,name in(('initializer','initializer'),('samples','sample'),('rounding','rounding'),('geometry','geometry'),('palette_boundary','palette_boundary'),('packets','packet'),('colors','color')):
    subprocess.run([sys.executable,f'test_{test}.py'],cwd=HERE,check=True)
    p=HERE/f'{name}_verification.json';report=json.loads(p.read_text());assert report['status']=='passed'
    suites.append(dict(name=test,report=p.name,sha256=sha(p),original_instructions=report.get('original_instructions',0),
        cases=report.get('cases',report.get('samples',report.get('products',0)))))
assert all(sha(HERE.parent/n)==h for n,h in before.items())
out=dict(status='passed',original_instructions=sum(s['original_instructions']for s in suites),suites=suites,
    frozen_files_unchanged=len(before),frozen_input_pins=before,inputs={p.name:sha(p)for p in HERE.glob('*.py')},
    source_pins={n:sha(HERE/n)for n in('source_words.json','source_evidence.json','references/FPU.cpp','references/provenance.json')},
    scope='Exact bounded source geometry/color/packet words and original software trig initializer samples. Product rounding comparison is arithmetic proof; pixel coverage, hardware timing and widget scheduling are outside this source verification.')
(HERE/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:out[k]for k in('status','original_instructions','frozen_files_unchanged')}))
