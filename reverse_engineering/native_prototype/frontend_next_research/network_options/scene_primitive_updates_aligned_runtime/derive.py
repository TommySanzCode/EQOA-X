"""Aligned BUP successor; preserve failed A and all diagnostic inputs."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'scene_primitive_updates_runtime';verify='--verify'in sys.argv;pins={}
def read(n):p=PRIOR/n;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return p.read_text()
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
for name in('fixture.cpp','fixture.hpp','test_fixture.cpp','probe_original.py'):
 t=read(name)
 if name=='fixture.cpp':
  t=t.replace('#include "owner.hpp"','#include "../scene_primitive_updates_runtime/owner.hpp"')
  t=t.replace('auto*raw=std::malloc(sizeof(Work));if(!raw)return 11;auto*w=::new(raw)Work{};', 'constexpr std::size_t alignment=alignof(Work);auto*raw=std::malloc(sizeof(Work)+alignment-1);if(!raw)return 11;const auto address=reinterpret_cast<std::uintptr_t>(raw);if(address>UINTPTR_MAX-(alignment-1)){std::free(raw);return 14;}auto*aligned=reinterpret_cast<void*>((address+alignment-1)&~std::uintptr_t(alignment-1));auto*w=::new(aligned)Work{};')
  t=t.replace('p.depth,Word(p.busy),0,0,0','p.depth,Word(p.busy),Word(alignof(Work)),Word(reinterpret_cast<std::uintptr_t>(&w)&(alignof(Work)-1)),Word(alignof(Work)-1)')
 write(name,t)
report=dict(source_pins=pins,scope=__doc__)
p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==report
else:p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('aligned derivation verified'if verify else 'aligned source derived')
