from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 if(HERE/'handoff.json').exists():raise FileExistsError('Already frozen')
 pins={};dependencies={}
 generation=json.loads((HERE/'helper_derivation.json').read_text());assert sha(generation['source'])==generation['source_sha256']and sha(HERE/'shared_helpers.inc')==generation['output_sha256']
 review=json.loads((HERE/'review.json').read_text())
 for p,h in review['production_sha256'].items():
  if sha(HERE/p)!=h:raise ValueError('Reviewed production changed: '+p)
 for name in('widget_packets_native',):
  path=BASE/name/'handoff.json';v=json.loads(path.read_text());found=v.get('files',v.get('pins'));assert isinstance(found,dict)
  for p,h in found.items():
   q=Path(p);q=q if q.is_absolute()else BASE/q
   if sha(q)!=h:raise ValueError('Frozen dependency changed: '+str(q))
   pins[str(q)]=h
  pins[str(path)]=sha(path);dependencies[name]=sha(path)
 reports=[HERE/'host_verification.json',HERE/'boundary_verification.json',HERE/'target/verification.json',BASE/'extended_widget_packets_contract/instruction_verification.json']
 for path in reports:
  v=json.loads(path.read_text());assert v['status']in('passed','compiled')
  for key in('inputs','sdk_libraries'):
   for p,h in v.get(key,{}).items():
    if sha(p)!=h:raise ValueError('Stale proof '+p)
 # Preserve the actual target compiler's resolved transitive header inventory.
 # These are read-only current dependency pins, separate from before/after
 # source and SDK-library hashes in the compile report.
 deptext=(HERE/'target/packets.d').read_text().replace('\\\n',' ')
 compile_dependencies={}
 for token in deptext.split(': ',1)[1].split():
  p=Path(token);p=(p if p.is_absolute()else HERE/p).resolve()
  compile_dependencies[str(p)]=sha(p);pins[str(p)]=sha(p)
 (HERE/'target/compile_dependencies.json').write_text(json.dumps(dict(schema=1,kind='compiler_emitted_dependency_inventory',files=compile_dependencies),indent=2)+'\n')
 for folder in(HERE,BASE/'extended_widget_packets_contract'):
  for p in folder.rglob('*'):
   if p.is_file()and not any(x in p.parts for x in('__pycache__','cache','settings'))and p.name!='handoff.json':pins[str(p)]=sha(p)
 report=dict(schema=1,status='frozen',files=pins,dependencies=dependencies,source_proof='host_verification.json',boundary_proof='boundary_verification.json',target_proof='target/verification.json',emulator_executed=False,scope='Original Composite/Pane packet preparation and Pane middle zero; allocation service remains caller-owned. No graphics submission or complete factory integration.')
 (HERE/'handoff.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(HERE/'handoff.json'))))
if __name__=='__main__':main()
