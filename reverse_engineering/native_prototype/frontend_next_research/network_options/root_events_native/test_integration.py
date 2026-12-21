from pathlib import Path
import importlib.util,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('root_integrated_words',BASE/'root_events_contract/integrated.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
def fixtures():
 yield ['P 0 0 0','P 1 0 0','P 0 704 0','P 0 0 1','P 4900 3750 0','P 0 0 0']
 for result in (0,1,-1,1<<32):yield [f'R {result} 1 1','P 1 0 0','P 0 704 0','P 0 0 1','P 0 0 0','P 6000 4000 0']
 for enabled in (0,1):yield [f'W {original.IDS[4]} 4 {enabled}','P 1 0 0','P 0 704 0']
 yield [f'M 2 {original.IDS[5]} 4 0','P 1 0 0','P 0 704 0']
 yield [f'N 2 2 1 0 {original.IDS[5]}','P 1 0 0','P 0 704 0']
def main():
 host=HERE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 files=[HERE/'integration.cpp',HERE/'events.cpp',HERE/'callback_bridge.cpp',BASE/'root_pointer_native/pointer.cpp',BASE/'widget_hierarchy_native/hierarchy.cpp',BASE/'hit_dispatch_contract/native/hit.cpp',BASE/'callback_lists_native/callbacks.cpp']
 r=subprocess.run([str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror',*[str(p)for p in files],'-o',str(host/'integration.exe')],env=env,capture_output=True,text=True);(host/'integration_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 cases=states=values=instructions=0
 for lines in fixtures():
  o=original.Oracle();expected=[]
  for line in lines:
   result=o.command(line)
   if result is not None:expected.extend(result);states+=1
  r=subprocess.run([str(host/'integration.exe')],input='\n'.join(lines)+'\n',env=env,capture_output=True,text=True);r.check_returncode();actual=[list(map(int,line.split()))for line in r.stdout.splitlines()]
  if actual!=expected:
   for i,(a,b)in enumerate(zip(actual,expected)):
    if a!=b:raise AssertionError(dict(lines=lines,row=i,lengths=(len(a),len(b)),differences=[(j,x,y)for j,(x,y)in enumerate(zip(a,b))if x!=y][:30]))
   raise AssertionError((len(actual),len(expected)))
  cases+=1;values+=sum(map(len,expected));instructions+=o.instructions
 report=dict(status='passed',cases=cases,pump_passes=states,compared_words=values,original_instructions=instructions,source_pins={str(p):original.tree.sha(p)for p in files+[Path(__file__),BASE/'root_events_contract/integrated.py']},emulator_executed=False,scope='Real original root pump, pointer/FIFO, nested hierarchy/hit/capture and callback-list traversal; actual leaf, timer, redraw callbacks are controlled services.')
 (HERE/'integration_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
if __name__=='__main__':main()
