"""Validate timer reports, exact external source pins and object, then freeze."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NETWORK=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def main():
 reports={name:read(HERE/name)for name in('verification.json','routes_verification.json','boundaries_verification.json','native/target/verification.json')}
 for name,report in reports.items():
  assert report['status']in('passed','compiled'),name
  assert report['emulator_executed']is False
  for path,pin in report['source_pins'].items():assert sha(path)==pin,(name,path)
 obj=HERE/'native/target/timers.obj';target=reports['native/target/verification.json'];assert sha(obj)==target['object_sha256']
 assert target['undefined_symbols']==[] and target['maximum_static_frame_bytes']==84
 external={}
 # The prior sealed button component independently pins these frozen original
 # instruction executors and source loader; validate rather than repin changes.
 previous=read(NETWORK/'button_visual_contract/handoff.json')['external_frozen_files']
 for name in('initial_input_contract/original_integer.py','focus_navigation_contract/source_pin.py'):
  normalized={str(Path(k)):v for k,v in previous.items()};pin=normalized[str(Path(name))];assert sha(NETWORK/name)==pin;external[name]=pin
 from source import listing
 data,words,pins,_=listing();source=read(HERE/'source_evidence.json')
 assert hashlib.sha256(data).hexdigest()==source['original_elf_sha256']and len(words)==source['words']
 for name,pin in source['source_pins'].items():assert sha(HERE/name)==pin
 selected={}
 for p in sorted(HERE.rglob('*')):
  if not p.is_file():continue
  rel=p.relative_to(HERE)
  if any(part in('__pycache__','cache','settings')for part in rel.parts)or rel.name=='handoff.json':continue
  selected[str(rel)]=sha(p)
 v=reports['verification.json'];r=reports['routes_verification.json'];b=reports['boundaries_verification.json']
 result=dict(status='frozen',component='Original NTGUI owned event timers',files=selected,external_frozen_files=external,
  original_elf_sha256=source['original_elf_sha256'],source_cases=v['cases'],source_states=v['states'],source_compared_words=v['compared_words'],
  original_instructions=v['original_instructions']+r['original_instructions'],original_words=source['words'],
  source_only_route_cases=r['cases'],source_only_route_checks=r['checks'],native_boundary_cases=b['cases'],native_boundary_checks=b['checks'],
  object_sha256=target['object_sha256'],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],
  limitations='Exact bounded timer node/state/service-order comparisons. Class-gate routes are original-only contract. Resource services and original clock domain remain real integration boundaries. No XBE, emulator, or complete-screen parity claim.')
 (HERE/'handoff.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(selected),external_frozen_files=len(external),handoff_sha256=sha(HERE/'handoff.json'))))
if __name__=='__main__':main()
