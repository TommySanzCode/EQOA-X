"""Apply the actual original44 public scene create/tail events to real lists.

Original constructor/dictionary/factory services remain their frozen boundary;
list insertion and Tail routines execute actual words afterward. Private Button
objects are parentless and deliberately not invented as composite list children.
"""
from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def module(name,p):
 spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
scene=module('links_scene_source',BASE/'scene_construction_contract/original.py')
links=module('links_scene_list_source',BASE/'hierarchy_links_contract/original.py')
def main():
 s=scene.Machine();source=s.build();objects=source['nodes'];parents=sorted([scene.ROOT,*[r['id']for r in objects if r['factory']==0x1513b4]])
 assert len(objects)==44 and len(parents)==11
 byid={r['id']:r for r in objects};ops=[]
 for event in source['events']:
  if event['kind']=='create':r=objects[event['node']];ops.append((1,r['parent'],r['id']))
  elif event['kind']=='tail':r=byid[event['id']];ops.append((3,r['parent'],r['id']))
 m=links.Oracle(parent_ids=parents,pool_base=0x4000000)
 for i in range(len(parents)):m.operation(0,i,0,0);m.operation(7,i,0,0)
 expected=[m.operation(op,parents.index(p),id,0)for op,p,id in ops]
 order={}
 for p in parents:
  found=[];node=m.load(p+0x848,4)
  while node!=p+0x840:found.append(m.load(node+16,4));node=m.load(node+8,4);assert len(found)<=44
  assert found==[r['id']for r in objects if r['parent']==p]
  assert m.load(p+0x854,4)==len(found);order[hex(p)]=[hex(v)for v in found]
 env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');out=HERE/'host';out.mkdir(exist_ok=True)
 cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'scene_driver.cpp'),str(HERE/'links.cpp'),'-o',str(out/'scene_driver.exe')]
 r=subprocess.run(cmd,env=env,text=True,capture_output=True,timeout=60);(out/'scene_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 request=' '.join(map(str,[len(parents),*parents,len(ops),*[v for row in ops for v in row]]))+'\n'
 r=subprocess.run([str(out/'scene_driver.exe')],env=env,input=request,text=True,capture_output=True,timeout=10);r.check_returncode();actual=[[int(v)for v in row.split()]for row in r.stdout.splitlines()]
 assert actual==expected,next(((i,len(a),len(b))for i,(a,b)in enumerate(zip(actual,expected))if a!=b),None)
 paths=[Path(__file__),HERE/'scene_driver.cpp',HERE/'links.cpp',HERE/'links.hpp',BASE/'hierarchy_links_contract/original.py',BASE/'scene_construction_contract/original.py']
 report=dict(status='passed',public_objects=len(objects),composite_owners=len(parents),states=len(expected),compared_words=sum(map(len,expected)),list_original_instructions=m.instructions,constructor_original_instructions=source['original_instructions'],final_child_order=order,inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},scope=__doc__)
 (HERE/'scene_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('inputs','final_child_order','scope')}))
if __name__=='__main__':main()
