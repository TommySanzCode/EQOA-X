"""Source-only root-gate/queue-init proof; core native API takes an owned queue."""
from pathlib import Path
import json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
from original import Machine,QUEUE,FIRST
from source import sha
ROOT=QUEUE-0x9d0
def main():
 rows=[];steps=checks=0
 m=Machine();before=bytes((i*37+11)&255 for i in range(0x1000))
 for i,v in enumerate(before):m.store(QUEUE+i,1,v)
 _,n=m.invoke(0x151584,QUEUE);steps+=n;expected=bytearray(before)
 for off,size in((0xfe4,4),(0xfd0,4),(0xfcc,4),(0xfc8,4),(0xfbc,4),(0xfc0,8),(0xfd4,4),(0xfd8,4),(0xfdc,4),(0xfe0,4)):expected[off:off+size]=bytes(size)
 actual=bytes(m.load(QUEUE+i,1)for i in range(0x1000));assert actual==expected;checks+=len(expected);rows.append(dict(name='full original queue initializer',instructions=n,bytes=len(expected)))
 for cls in(0,0x1c28b0,0x1c2bb0,0x1c2a20,0x1c2d08):
  m=Machine();m.zero(ROOT,0x9d0);m.store(ROOT+0x4c,4,cls);root=ROOT if cls else 0
  walk=cls;allowed=False
  while walk:
   if walk==0x1c2a20:allowed=True;break
   walk=m.load(walk,4)
  result,n=m.invoke(0x14ef48,root,20,0xfedcba9876543210,0x31000010);steps+=n
  assert result==(FIRST if allowed else 0);assert m.load(QUEUE+0xfbc,4)==result;checks+=2
  if allowed:
   assert [m.load(FIRST+i*4,4)for i in range(8)]==[20,0,0,ROOT,0x76543210,0xfedcba98,0x31000010,0];checks+=8
  else:assert m.trace==[];checks+=1
  rows.append(dict(name='root registration gate',class_id=cls,allowed=allowed,instructions=n))
  m.trace=[];_,n=m.invoke(0x14efd0,root,result);steps+=n
  assert m.load(QUEUE+0xfbc,4)==0;checks+=1
  assert m.trace==([3,FIRST]if allowed else[]);checks+=1;rows.append(dict(name='root cancel gate',class_id=cls,allowed=allowed,instructions=n))
 files=[Path(__file__),HERE/'original.py',HERE/'source.py',HERE/'source_evidence.json',HERE/'source_words.json']
 report=dict(status='passed',cases=len(rows),checks=checks,original_instructions=steps,rows=rows,source_pins={str(p):sha(p)for p in files},
  scope='Executes actual queue initialization and root register/cancel class-chain gates. These root wrappers are an integration contract; native schedule/cancel operate on an already owned queue and do not implement a generic class registry.',emulator_executed=False)
 (HERE/'routes_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','rows')}))
if __name__=='__main__':main()
