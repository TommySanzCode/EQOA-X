from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 if(HERE/'handoff.json').exists():raise FileExistsError('Already frozen')
 pins={};dependencies={}
 generation=json.loads((HERE/'metadata_generation.json').read_text());assert sha(generation['source'])==generation['source_sha256']and sha(HERE/'metadata.hpp')==generation['output_sha256']
 for name in('scene_construction_native','factory_lifecycle_native'):
  path=BASE/name/'handoff.json';v=json.loads(path.read_text());found=v.get('files',v.get('pins'));assert isinstance(found,dict)
  for p,h in found.items():
   q=Path(p);q=q if q.is_absolute()else BASE/q
   if sha(q)!=h:raise ValueError('Frozen dependency changed: '+str(q))
   pins[str(q)]=h
  pins[str(path)]=sha(path);dependencies[name]=sha(path)
 for name in('host_verification.json','boundary_verification.json','target/verification.json'):
  v=json.loads((HERE/name).read_text());assert v['status']in('passed','compiled')
  for p,h in v.get('inputs',{}).items():
   if sha(p)!=h:raise ValueError('Stale proof '+p)
 for folder in(HERE,BASE/'widget_packets_contract'):
  for p in folder.rglob('*'):
   if p.is_file()and not any(x in p.parts for x in('__pycache__','cache','settings'))and p.name!='handoff.json':pins[str(p)]=sha(p)
 report=dict(schema=1,status='frozen',files=pins,dependencies=dependencies,source_proof='host_verification.json',boundary_proof='boundary_verification.json',target_proof='target/verification.json',emulator_executed=False,scope='Original Core/Primitive packet preparation and Primitive middle fields; actual allocation service remains caller-owned, no GPU submission.')
 (HERE/'handoff.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(HERE/'handoff.json'))))
if __name__=='__main__':main()
