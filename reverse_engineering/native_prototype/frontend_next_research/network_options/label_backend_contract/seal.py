"""Verify source, actual collections, host reports and target object before sealing."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NETWORK=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def main():
 reports={n:read(HERE/n)for n in('verification.json','boundaries_verification.json','native/target/verification.json')}
 for name,report in reports.items():
  assert report['status']in('passed','compiled'),name
  assert report['emulator_executed']is False
  for path,pin in report['source_pins'].items():assert sha(path)==pin,(name,path)
 external={};previous=read(NETWORK/'button_visual_contract/handoff.json')['external_frozen_files'];previous={str(Path(k)):v for k,v in previous.items()}
 for name in('initial_input_contract/original_integer.py','focus_navigation_contract/source_pin.py'):
  pin=previous[str(Path(name))];assert sha(NETWORK/name)==pin;external[name]=pin
 for path,pin in reports['verification.json']['font_pins'].items():
  path=Path(path);assert sha(path)==pin;external[str(path.relative_to(NETWORK))]=pin
 from source import listing
 data,words,pins=listing();source=read(HERE/'source_evidence.json')
 assert hashlib.sha256(data).hexdigest()==source['original_elf_sha256'] and len(words)==source['words']
 assert pins==source['source_pins']
 target=reports['native/target/verification.json'];assert sha(HERE/'native/target/backend.obj')==target['object_sha256']
 assert target['undefined_symbols']==[] and target['maximum_static_frame_bytes']==20
 selected={}
 for p in sorted(HERE.rglob('*')):
  if not p.is_file():continue
  rel=p.relative_to(HERE)
  if any(x in('__pycache__','cache','settings')for x in rel.parts)or rel.name=='handoff.json':continue
  selected[str(rel)]=sha(p)
 v=reports['verification.json'];b=reports['boundaries_verification.json']
 result=dict(status='frozen',component='Original NTGUI label backend context queries',files=selected,external_frozen_files=external,
  original_elf_sha256=source['original_elf_sha256'],original_words=source['words'],source_cases=v['cases'],source_compared_bytes=v['bytes_compared'],original_instructions=v['original_instructions'],
  native_boundary_cases=b['cases'],native_boundary_checks=b['checks'],object_sha256=target['object_sha256'],object_bytes=target['object_bytes'],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],
  limitations='Exact installed callback query and output-byte comparisons using actual PF headers. Existing PFont runtime/manager ownership is an explicit caller boundary. No font allocation/loading implementation, XBE, emulator, or complete-screen parity claim.')
 (HERE/'handoff.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(dict(status='frozen',files=len(selected),external_frozen_files=len(external),handoff_sha256=sha(HERE/'handoff.json'))))
if __name__=='__main__':main()
