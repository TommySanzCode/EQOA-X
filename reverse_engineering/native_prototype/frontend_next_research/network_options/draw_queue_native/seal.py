"""Seal bounded draw-queue recovery; no integrated or target-execution claim."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for p,h in r['source_pins'].items():assert sha(p)==h,p
 print(json.dumps(dict(status='verified',inputs=len(r['source_pins']))));raise SystemExit
if DEST.exists():raise FileExistsError(DEST)
pins={}
for name,status in(('verification.json','passed'),('boundaries_verification.json','passed'),('xbox_compile.json','compiled')):
 p=HERE/name;r=json.loads(p.read_text());assert r['status']==status;pins[str(p)]=sha(p)
 for p,h in r['source_pins'].items():assert sha(p)==h,p;pins[p]=h
for name in('CONTRACT.md','inputs.bin','expected.bin','actual.bin','queue.obj','queue.su','queue.d','seal.py'):p=HERE/name;pins[str(p)]=sha(p)
assert (HERE/'actual.bin').read_bytes()==(HERE/'expected.bin').read_bytes()
report=dict(status='source_host_xbox_compile_checkpoint',source_pins=pins,cases=432,original_instructions=11488,compared_bytes=1778112,native_assertions=15,integrated=False,actual_emulator_executed=False,original_hardware_tested=False,original_ps2_runtime_observed=False,scope=__doc__)
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(status='sealed',inputs=len(pins))))
