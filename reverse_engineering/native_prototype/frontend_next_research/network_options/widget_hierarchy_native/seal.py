"""Freeze only the new hierarchy and verified immutable dependencies."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 destination=HERE/'handoff.json'
 if destination.exists():raise FileExistsError('Preserve existing hierarchy handoff')
 source=json.loads((HERE/'source_context.json').read_text());proof=json.loads((HERE/'verification.json').read_text());boundary=json.loads((HERE/'boundaries_verification.json').read_text());target=json.loads((HERE/'target/verification.json').read_text())
 if proof['status']!='passed' or boundary['status']!='passed' or target['status']!='compiled':raise ValueError('Required verification did not pass')
 files={}
 def pin(path,digest):
  path=str(Path(path).resolve())
  if sha(path)!=digest:raise ValueError('Verified input changed: '+path)
  if path in files and files[path]!=digest:raise ValueError('Conflicting pin: '+path)
  files[path]=digest
 frozen_path=Path(source['frozen_source_handoff']);pin(frozen_path,source['frozen_source_handoff_sha256'])
 frozen=json.loads(frozen_path.read_text())
 for group in (frozen['files'],proof['source_pins'],boundary['source_pins'],target['source_pins'],target['sdk_libraries']):
  for path,digest in group.items():pin(path,digest)
 pin(source['elf'],source['elf_sha256']);pin(HERE/'source_context.py',source['generator_sha256'])
 for obj in target['objects']:
  pin(obj['object'],obj['object_sha256'])
  if Path(obj['object']).stat().st_size!=obj['object_bytes']:raise ValueError('Wrong target object size')
 for dep in (HERE/'target').glob('*.d'):
  text=dep.read_text().replace('\\\n',' ');words=text.split(': ',1)[1].split()
  for word in words:
   path=Path(word);path=path if path.is_absolute() else HERE/path
   if not path.is_file():raise ValueError('Missing compiler dependency: '+str(path))
   pin(path,sha(path))
 for path in HERE.rglob('*'):
  if path.is_file() and path.name!='handoff.json' and '__pycache__' not in path.parts:pin(path,sha(path))
 output=dict(status='frozen',files=dict(sorted(files.items())),source_tests=proof['tests'],source_cases=proof['cases'],source_states=proof['states'],source_compared_values=proof['words'],original_calls=proof['original_calls'],original_instructions=proof['original_instructions'],native_boundary_cases=boundary['cases'],native_boundary_checks=boundary['checks'],xbox_objects=[{k:v for k,v in obj.items() if k!='stack'} for obj in target['objects']],xbox_maximum_static_frame_bytes=target['maximum_static_frame_bytes'],external_symbols=target['external_symbols'],emulator_executed=False,scope='Original composite traversal, root cache, capture and100-record FIFO with borrowed ownership. Generic class lifecycle, actual leaf/core event handlers, timer and queue consumption/frame/input services remain explicit integration boundaries.')
 with destination.open('x',encoding='utf-8',newline='\n') as file:json.dump(output,file,indent=2);file.write('\n')
 print(json.dumps({k:v for k,v in output.items() if k!='files'},indent=2));print('file_count='+str(len(files)));print('handoff_sha256='+sha(destination))
if __name__=='__main__':main()
