"""Attribute actual linked nxdk objects/stack reports to the new components."""
from pathlib import Path
import hashlib,json,struct,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];TARGET=NATIVE/'scene_update_target';host=json.loads((HERE/'verification.json').read_text());build=json.loads((TARGET/'build_report.json').read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert build['status']=='linked_inspected'and host['status']=='passed'
units=[Path(p)for p in host['source_pins']if p.endswith('.cpp')and not Path(p).name.startswith('test_')];assert len(units)==41
for path,h in build['source_pins'].items():assert sha(path)==h,path
groups={}
for index,source in enumerate([TARGET/'main.cpp',*units]):
 folder=source.parent.name
 if folder not in('widget_updates_native','core_transition_native','scene_update_runtime_native'):continue
 obj=TARGET/'objects'/f'u{index:02}.obj';stack=obj.with_suffix('.su');assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c;frames=[]
 for line in stack.read_text().splitlines():name,size,kind=line.split('\t');assert kind=='static';frames.append(dict(function=name,bytes=int(size)))
 groups.setdefault(folder,[]).append(dict(source=str(source),source_sha256=sha(source),object=str(obj),object_sha256=sha(obj),bytes=obj.stat().st_size,maximum_static_frame_bytes=max((r['bytes']for r in frames),default=0),stack=str(stack),stack_sha256=sha(stack)))
for folder,objects in groups.items():
 report=dict(status='compiled_and_linked',sdk_revision=build['sdk_revision'],machine='I386',objects=objects,build_report=str(TARGET/'build_report.json'),build_report_sha256=sha(TARGET/'build_report.json'),verifier_sha256=sha(Path(__file__)),scope='Objects actually linked into SUP1; emulator execution qualifies the integrated first-frame update prefix and seeded Core transition paths, not every component branch.')
 (HERE/'core_transition_linked_qualification.json' if folder=='core_transition_native' else HERE.parent/folder/'xbox_qualification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({folder:dict(objects=len(objects),maximum_static_frame_bytes=max(r['maximum_static_frame_bytes']for r in objects))for folder,objects in groups.items()}))
