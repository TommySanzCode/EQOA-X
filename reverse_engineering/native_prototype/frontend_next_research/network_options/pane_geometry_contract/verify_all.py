"""Reproduce pane source comparisons and verify frozen dependencies unchanged."""
from pathlib import Path
import hashlib,json,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
FROZEN=('initial_screen','initial_input_contract','focus_navigation_contract',
        'focus_navigation_native','font_recovery','font_geometry','font_native',
        'font_render_contract','font_raster_native','background_widget_contract',
        'background_raster_native','initial_composition_contract')
SKIP={'cache','settings','__pycache__','ghidra_project'}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
before={str(p.relative_to(HERE.parent)):sha(p)for name in FROZEN
        for p in(HERE.parent/name).rglob('*')if p.is_file()
        and not any(part in SKIP for part in p.parts)}
subprocess.run([sys.executable,'source_tools.py'],cwd=HERE,check=True)
suites=[]
for test,report_name in (('center','center'),('center_colors','center_color'),
                         ('draw','draw'),('zero_border','zero_border')):
    subprocess.run([sys.executable,f'test_{test}.py'],cwd=HERE,check=True)
    path=HERE/f'{report_name}_verification.json'
    report=json.loads(path.read_text());assert report['status']=='passed'
    suites.append(dict(name=test,cases=report['cases'],
        original_instructions=report['original_instructions'],report=path.name,sha256=sha(path)))
assert all((HERE.parent/name).is_file()and sha(HERE.parent/name)==digest
           for name,digest in before.items()),'Frozen dependency changed'
result=dict(status='passed',cases=sum(s['cases']for s in suites),
    original_instructions=sum(s['original_instructions']for s in suites),suites=suites,
    frozen_files_unchanged=len(before),frozen_input_pins=before,
    inputs={p.name:sha(p)for p in HERE.glob('*.py')},
    source_pins={name:sha(HERE/name)for name in('source_evidence.json','source_words.json')},
    scope='Original geometry, vertex colors and enabled packet routes. Source callbacks and all rounding/raster limitations remain explicit. No frontend, XBE, media or emulator changes.')
(HERE/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result[k]for k in('status','cases','original_instructions','frozen_files_unchanged')}))
