"""Pin original instruction overlays and independently test partial-copy ops."""
from pathlib import Path
import csv,hashlib,json,struct,sys
sys.dont_write_bytecode=True
from original import Oracle,HERE,BASE,OBJ,SIZE,ENTRIES
def main():
 m=Oracle();rows={};partial=0
 for folder in(HERE,BASE/'widget_packets_contract'):
  for path in sorted(folder.glob('export_*/instructions.tsv')):
   for r in csv.DictReader(path.read_text().splitlines(),delimiter='\t'):
    a=int(r['address'],16);raw=bytes.fromhex(r['bytes']);assert m.words[a]==int.from_bytes(raw,'little');rows[a]=raw
 # All eight misalignments of a paired64-bit load/store against a byte-copy
 # reference. This tests only the newly admitted interpreter opcodes.
 for offset in range(8):
  address=0x2500000+offset;source=bytes((i*29+3)&255 for i in range(32));m.write(0x2500000,source)
  m.r[4]=address;m.r[5]=0xa1b2c3d4e5f60718;m.pc=0
  m.plain((0x1a<<26)|(4<<21)|(5<<16)|7);m.plain((0x1b<<26)|(4<<21)|(5<<16))
  assert m.r[5]==int.from_bytes(source[offset:offset+8],'little');partial+=1
  target=0x2600000+offset;m.write(0x2600000,bytes([0x69])*32);m.r[4]=target
  m.plain((0x2c<<26)|(4<<21)|(5<<16)|7);m.plain((0x2d<<26)|(4<<21)|(5<<16))
  expected=bytearray([0x69]*32);expected[offset:offset+8]=source[offset:offset+8]
  assert m.bytes(0x2600000,32)==expected;partial+=1
 traces=[]
 for context in(0,1):
  o=Oracle(context);raw=bytearray([0x69]*SIZE);struct.pack_into('<I',raw,0x4ec,context);struct.pack_into('<I',raw,0x5dc,0x12345678);struct.pack_into('<I',raw,0x5ee4,0xdeadbeef)
  for entry in ENTRIES:
   before=len(o.packet_calls);r=o.run_init(entry,raw);calls=o.packet_calls[before:]
   assert not r['boundary']and len(r['events'])==1
   assert len(calls)==(4 if entry==0x150200 else 112)
   if entry!=0x150200:
    actual={c['offset']:dict(c['fields'])[0x9f]for c in calls if c['register']==0}
    assert actual=={0x970:0x12345678,0xb50:0x12345678,0x1ab0:0xdeadbeef,0x54b0:0xdeadbeef}
   traces.append(dict(entry=entry,context=context,packet_calls=len(calls),instructions=r['instructions']))
 source_blob=b''.join(struct.pack('<I',a)+b for a,b in sorted(rows.items()))
 report=dict(status='passed',original_sha256=hashlib.sha256(m.data).hexdigest(),instruction_addresses=len(rows),instruction_bytes=sum(len(b)for b in rows.values()),addressed_instruction_sha256=hashlib.sha256(source_blob).hexdigest(),partial_memory_checks=partial,traces=traces,inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in(Path(__file__),HERE/'original.py')},scope='Actual original complete helpers; added interpreter partial-copy instructions separately checked against byte copies. No graphics execution.')
 (HERE/'instruction_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'}))
if __name__=='__main__':main()
