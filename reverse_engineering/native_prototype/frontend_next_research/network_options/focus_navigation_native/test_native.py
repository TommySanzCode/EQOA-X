"""Actual native C++ focus results versus the frozen original-word executor."""
from pathlib import Path
import dataclasses, hashlib, importlib.util, json, os, struct, subprocess, sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'focus_navigation_contract'
sys.path.insert(0,str(SOURCE))
from source_pin import program
from navigation_model import Widget,Entry
import original as original_module

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
frozen={p:sha(p)for p in SOURCE.rglob('*')if p.is_file()and not any(x in p.parts for x in ('cache','settings','__pycache__'))}
dependencies={p:sha(p)for p in (HERE.parent/'initial_input_contract/original_integer.py',
                               HERE.parent/'initial_input_contract/export_03/instructions.tsv')}
data,words=program();observed=[]
class Observed(original_module.Machine):
    # These are the original winning-point stores, not inferred score logic.
    # Record the most recently queried widget identity without altering any
    # original register, memory, instruction or property return value.
    stores={0x106e00,0x106ea0,0x106f40,0x106fe0,0x107160,0x1072c0,0x107420,0x107580,0x10766c}
    def __init__(self,*args):super().__init__(*args);self.winner=0;observed.append(self)
    def plain(self,word):
        if self.pc in self.stores:
            self.winner=next(handle for kind,handle in reversed(self.trace)if kind=='position')
        super().plain(word)
original_module.Machine=Observed

seed_cases=json.loads((SOURCE/'cases.json').read_text())
cases=[];expected=[];instructions=0;visited=set();original_count=0
def case(name,primary,secondary,widgets,current=0,x=0,y=0,direction=3,guard=True,null_flags=0,boundary=None):
    global instructions,original_count
    row=dict(name=name,primary=primary,secondary=secondary,widgets=widgets,current=current,
             x=x,y=y,direction=direction,guard=guard,null_flags=null_flags)
    cases.append(row)
    if boundary is not None:
        expected.append(dict(status=2,boundary=boundary,id=0xabcdef01,x=0x13572468,y=0x24681357,trace=None))
        return
    properties={w[0]:Widget(*w[1:])for w in widgets}
    result,point,trace,ratios,count,pcs=original_module.execute(data,words,
        [Entry(*e)for e in primary],[Entry(*e)for e in secondary],properties,current,x,y,direction,guard)
    machine=observed.pop();assert bool(machine.winner)==bool(result),(name,'winner observation')
    instructions+=count;visited.update(pcs);original_count+=1
    expected.append(dict(status=0 if result else 1,boundary=0,
        id=machine.winner if result else 0xabcdef01,x=point[0],y=point[1],trace=[]if null_flags&8 else trace))

def entries(items):return [tuple(e[k]for k in ('widget','flags','left','right','up','down','gate'))for e in items]
for c in seed_cases:
    ws=[(int(h,16),*(w[k]for k in ('x','y','width','height','opacity')))for h,w in c['widgets'].items()]
    case(c['name'],entries(c['entries']),entries(c['secondary']),ws,c['current'],*c['query'][:3],bool(c['query'][3]))

# Distinct native-module cases beyond the old corpus: full bounded capacity,
# several equal-position identities, passive observer absence, and unused
# missing references whose original control path never requests properties.
H=0x2000000
E=lambda h,flags=0,left=0,right=0,up=0,down=0,gate=0:(h,flags,left,right,up,down,gate)
W=lambda h,x=0,y=44,width=0,height=0,opacity=255:(h,x,y,width,height,opacity)
case('native/max_capacity',[E(H+i*0x1000)for i in range(128)],[],[W(H+i*0x1000,y=(i+1)*44)for i in range(128)])
case('native/equal_position_ids',[E(H+0x2000),E(H+0x1000),E(H)],[],[W(H),W(H+0x1000),W(H+0x2000)])
case('native/explicit_same_position_different_id',[E(H,down=H+0x2000),E(H+0x1000)],[],[W(H,y=0),W(H+0x1000),W(H+0x2000)],current=H)
case('native/no_observer',[E(H)],[],[W(H)],null_flags=8)
case('native/unused_missing_primary',[E(H+0x9000)],[E(H)],[W(H)])
case('native/invalid_direction_ignores_missing_geometry',[E(H)],[],[],direction=5)
case('native/unqueried_explicit_neighbor',[E(H,flags=1,down=H+0x9000)],[],[W(H,y=0)],current=H,guard=False)
case('native/zero_count_null_spans',[],[],[],null_flags=7)

# Invalid owned-state boundaries are native admission rules. They intentionally
# do not execute invalid-pointer/exceptional arithmetic on the source oracle.
case('boundary/null_primary',[E(H)],[],[W(H)],null_flags=1,boundary=1)
case('boundary/null_secondary',[],[E(H)],[W(H)],null_flags=2,boundary=1)
case('boundary/null_widgets',[E(H)],[],[W(H)],null_flags=4,boundary=1)
case('boundary/primary_capacity',[E(H)]*129,[],[W(H)],boundary=2)
case('boundary/secondary_capacity',[],[E(H)]*129,[W(H)],boundary=2)
case('boundary/widget_capacity',[],[],[W(H+i*0x1000)for i in range(129)],boundary=2)
case('boundary/zero_widget_id',[],[],[W(0)],boundary=3)
case('boundary/duplicate_widget_id',[],[],[W(H),W(H)],boundary=4)
case('boundary/unknown_entry',[E(H)],[],[],boundary=5)
case('boundary/unknown_after_candidate',[E(H),E(H+0x1000)],[],[W(H)],boundary=5)
case('boundary/unknown_explicit',[E(H,down=H+0x1000)],[],[W(H,y=0)],current=H,boundary=5)
case('boundary/unknown_explicit_without_opacity',[E(H,down=H+0x1000)],[],[W(H,y=0)],current=H,guard=False,boundary=5)
for direction in range(4):
    xy=[0,0];xy[0 if direction<2 else 1]=-2147483643 if direction in(0,2)else 2147483642
    case(f'boundary/zero_divisor/{direction}',[E(H)],[],[W(H,x=xy[0],y=xy[1])],x=xy[0],y=xy[1],direction=direction,boundary=6)

HERE.joinpath('host').mkdir(exist_ok=True)
raw=[len(cases)]
for c in cases:
    raw.extend((len(c['primary']),len(c['secondary']),len(c['widgets']),c['current'],c['x'],c['y'],c['direction'],int(c['guard']),c['null_flags']))
    for key in('primary','secondary','widgets'):
        for row in c[key]:raw.extend(row)
input_path=HERE/'host/input.bin';input_path.write_bytes(struct.pack('<'+'I'*len(raw),*(n&0xffffffff for n in raw)))
compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
exe=HERE/'host/focus_test.exe';cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off','-msse2','-mfpmath=sse',str(HERE/'navigation.cpp'),str(HERE/'host_bridge.cpp'),'-o',str(exe)]
result=subprocess.run(cmd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
(HERE/'host/compile.log').write_text(result.stdout);result.check_returncode()
output_path=HERE/'host/output.bin';subprocess.run([str(exe),str(input_path),str(output_path)],env=env,check=True,timeout=60)
raw=output_path.read_bytes();pos=0;checks=0;results=[]
for c,e in zip(cases,expected):
    status,boundary,identity,x,y,length=struct.unpack_from('<6I',raw,pos);pos+=24
    trace=[]
    for _ in range(length):
        kind,handle=struct.unpack_from('<2I',raw,pos);pos+=8;assert kind<3
        trace.append((('position','size','opacity')[kind],handle))
    actual=dict(status=status,boundary=boundary,id=identity,x=x,y=y,trace=trace)
    for k in('status','boundary','id','x','y'):
        assert actual[k]==e[k]&0xffffffff,(c['name'],k,actual[k],e[k]);checks+=1
    if e['trace']is not None:
        assert trace==e['trace'],(c['name'],'property order',trace,e['trace']);checks+=1+2*len(trace)
    results.append(dict(name=c['name'],**actual))
assert pos==len(raw)
assert all(p.exists()and sha(p)==digest for p,digest in frozen.items()),'Frozen source modification'
assert all(p.exists()and sha(p)==digest for p,digest in dependencies.items()),'Original dependency modification'
report=dict(status='passed',native_cases=len(cases),original_comparison_cases=original_count,
    native_boundary_cases=len(cases)-original_count,compared_checks=checks,
    original_instructions=instructions,unique_original_instruction_addresses=len(visited),
    exact_settled_row_cases=sum(c['name'].startswith('initial_rows/')for c in cases),
    inherited_source_model_cases=len(seed_cases),new_native_cases=len(cases)-len(seed_cases),
    input_sha256=sha(input_path),output_sha256=sha(output_path),executable_sha256=sha(exe),
    command=cmd,compiler_version=subprocess.check_output([str(compiler),'--version'],text=True,env=env).splitlines()[0],
    source_pins={p.name:sha(p)for p in(HERE/'navigation.hpp',HERE/'navigation.cpp',HERE/'host_bridge.cpp',Path(__file__))},
    preserved_source_files=len(frozen),frozen_pins={str(p.relative_to(SOURCE)):digest for p,digest in frozen.items()},
    direct_dependency_pins={str(p.relative_to(HERE.parent)):digest for p,digest in dependencies.items()},
    observations=results,
    scope='Actual native C++ compared to frozen original words with immutable widget property callbacks. Chosen native identity observed at original winning-point stores. General off-axis arithmetic shares the declared finite host-binary32 domain; only settled four-row exact arithmetic is claimed independent of nonzero division rounding. Invalid owned-input boundaries are native tests, not original invalid-memory execution.')
(HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','native_cases','original_comparison_cases','native_boundary_cases','compared_checks','original_instructions','exact_settled_row_cases','preserved_source_files')}))
