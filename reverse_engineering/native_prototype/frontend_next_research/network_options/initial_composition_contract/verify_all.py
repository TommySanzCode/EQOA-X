"""Reproduce bounded composition source comparisons and preserve frozen inputs."""
from pathlib import Path
import hashlib,json,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
FROZEN=('initial_screen','initial_input_contract','focus_navigation_contract','focus_navigation_native','font_recovery','font_geometry','font_native','font_render_contract','font_raster_native','background_widget_contract','background_raster_native')
SKIP={'cache','settings','__pycache__','ghidra_project'}
before={str(p.relative_to(HERE.parent)):sha(p)for directory in FROZEN for p in(HERE.parent/directory).rglob('*')if p.is_file()and not any(x in SKIP for x in p.parts)}
subprocess.run([sys.executable,'source_tools.py'],cwd=HERE,check=True)
tests=('theme','typography','construction','initial_tree','button_children','order','alignment','pane_packets','pane_colors')
names={'pane_packets':'pane_packet','pane_colors':'pane_color'}
reports=[]
for name in tests:
    subprocess.run([sys.executable,f'test_{name}.py'],cwd=HERE,check=True)
    path=HERE/f'{names.get(name,name)}_verification.json';report=json.loads(path.read_text());assert report['status']=='passed'
    reports.append(dict(name=name,cases=report['cases'],original_instructions=report['original_instructions'],report=path.name,sha256=sha(path)))
assert all((HERE.parent/path).is_file()and sha(HERE.parent/path)==digest for path,digest in before.items()),'Frozen input changed'
inputs={str(p.relative_to(HERE)):sha(p)for p in HERE.glob('*.py')}
inputs.update({name:sha(HERE/name)for name in('source_evidence.json','source_words.json')})
report=dict(status='passed',cases=sum(r['cases']for r in reports),original_instructions=sum(r['original_instructions']for r in reports),suites=reports,
    frozen_files_unchanged=len(before),frozen_input_pins=before,inputs=inputs,
    scope='Bounded original-instruction composition contracts. Supplied services, finite/integral FPU limits and unproven pane/text/GS raster gaps are listed in each report and CONTRACT.md. No frontend source, XBE, media or emulator changes.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','original_instructions','frozen_files_unchanged')}))
