"""Execute original method inheritance before interpreting Label class slots."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
from oracle import Oracle,extra
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 raw=(HERE.parent/'font_recovery/assets/JAPANESE.PF').read_bytes();m=Oracle(raw);steps=checks=0;rows=[]
 for address in(0x1c28b0,0x1c4208,0x1c37d8):
  at=extra.offset(m.data,address,0x120);m.write(address,m.data[at:at+0x120])
 for address in(0x1c4208,0x1c37d8):
  before=[m.load(address+0x74+4*i,4)for i in range(42)];parent=m.load(address,4);inherited=[m.load(parent+0x74+4*i,4)for i in range(42)]
  _,n=m.invoke(0x14b2a0,address,address+0x74,43);steps+=n
  after=[m.load(address+0x74+4*i,4)for i in range(42)]
  assert after==[p if b==0x14b6c8 else b for b,p in zip(before,inherited)];checks+=42
  rows.append(dict(class_id=hex(address),layout=hex(m.load(address+0x80,4)),resize=hex(m.load(address+0x8c,4)),property=hex(m.load(address+0xc8,4))))
 assert rows[0]['layout']=='0x1565f4'and rows[1]['layout']=='0x154684'and all(row['resize']=='0x14e218'for row in rows);checks+=4
 assert m.load(0x1c37d8+0x58,4)==0;checks+=1
 report=dict(status='passed',cases=2,checks=checks,original_instructions=steps,source_pins={str(p):sha(p)for p in(HERE/'test_dispatch.py',HERE/'oracle.py',HERE/'source.py',HERE/'source_evidence.json')},routes=rows,emulator_executed=False,scope='Original14b2a0 method inheritance for source Label/Primitive Core method range. Full generic factory initialization remains frozen factory owner; literal no-op slots are not mistaken for initialized size dispatch.')
 (HERE/'dispatch_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
