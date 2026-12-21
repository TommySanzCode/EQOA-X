from pathlib import Path
import hashlib,json
import reader_oracle as oracle
HERE=Path(__file__).resolve().parent;p=oracle.program();m=oracle.Machine(p,[0]*12,bytes(8),bytes(8))
# LHU t0,0(t1); ADDIU t2,t0,1; ADDIU t3,t0,1; SH t3,2(t1).
m.words.update({0x7e0000:0x95280000,0x7e0004:0x250a0001,0x7e0008:0x250b0001,0x7e000c:0xa52b0002})
m.r[9]=oracle.FILE;m.r[8]=0x10;m.write(oracle.FILE,0x80ff,2)
for pc in range(0x7e0000,0x7e0010,4):m.instruction(pc)
assert m.r[10]==0x11 and m.r[11]==0x8100 and m.read(oracle.FILE+2,2)==0x8100 and m.pending is None
# A store directly after LHU reads the old register before committing the load.
m.r[8]=0x55;m.write(oracle.FILE,0xff80,2);m.words[0x7e0004]=0xa5280002
m.instruction(0x7e0000);m.instruction(0x7e0004)
assert m.r[8]==0xff80 and m.read(oracle.FILE+2,2)==0x55
report=dict(status='passed',assertions=6,scope='IOP unsigned halfword load delay and halfword stores; authored ISA checks',source_pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),HERE/'reader_oracle.py')})
(HERE/'oracle_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
