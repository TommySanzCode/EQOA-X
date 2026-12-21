"""Verify completed reports and the borrowed frozen closure, then pin this unit."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NETWORK=HERE.parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def main():
 reports={name:read(HERE/name)for name in('verification.json','boundaries_verification.json','native/target/verification.json')}
 for name,report in reports.items():
  assert report['status']in('passed','compiled'),name
  for path,pin in report['source_pins'].items():assert sha(Path(path))==pin,(name,path)
  assert report['emulator_executed']is False
 target=reports['native/target/verification.json']
 assert sha(HERE/'native/target/button.obj')==target['object_sha256']
 assert target['object_sha256']=='4b851832515fd360503e521f3da6bc96862519ba230f9cbb09403f9e62da912d'
 external={}
 def keep(path,pin):
  assert path.is_file()and sha(path)==pin,path
  key=str(path.relative_to(NETWORK))if path.is_relative_to(NETWORK)else str(path)
  assert key not in external or external[key]==pin
  external[key]=pin
 composition=NETWORK/'initial_composition_contract'
 old=read(composition/'verification.json')
 for name,pin in old['frozen_input_pins'].items():keep(NETWORK/name,pin)
 for name,pin in old['inputs'].items():keep(composition/name,pin)
 for row in old['suites']:keep(composition/row['report'],row['sha256'])
 for name,pin in read(composition/'handoff.json')['files'].items():keep(composition/name,pin)
 keep(composition/'handoff.json',sha(composition/'handoff.json'))
 source=read(HERE/'source_evidence.json')
 for path,pin in source['source_pins'].items():
  actual=(HERE/path).resolve()
  if not actual.is_relative_to(HERE):keep(actual,pin)
  else:assert sha(actual)==pin
 from source import original
 assert hashlib.sha256(original()).hexdigest()==source['original_elf_sha256']
 selected={}
 for path in sorted(HERE.rglob('*')):
  if not path.is_file():continue
  rel=path.relative_to(HERE)
  if any(part in('__pycache__','cache','settings')for part in rel.parts)or rel.name=='handoff.json':continue
  selected[str(rel)]=sha(path)
 result=dict(status='frozen',component='Original NTGUI active button visual controller',
  source_cases=reports['verification.json']['cases'],source_states=reports['verification.json']['states'],
  source_compared_words=reports['verification.json']['compared_words'],
  original_instructions=reports['verification.json']['original_instructions'],
  original_words=source['original_words'],original_elf_sha256=source['original_elf_sha256'],
  native_boundary_cases=reports['boundaries_verification.json']['cases'],native_boundary_checks=reports['boundaries_verification.json']['checks'],
  object_sha256=target['object_sha256'],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],
  files=selected,external_frozen_files=external,
  limitations='No full factory/property dispatcher, scheduler, pixel renderer, XBE or emulator execution; native typed ownership failures are separate from original source results.')
 (HERE/'handoff.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(dict(status='frozen',files=len(selected),external_frozen_files=len(external),handoff_sha256=sha(HERE/'handoff.json'))))
if __name__=='__main__':main()
