"""Seal the bounded texture consumer, independent models and reached target path."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;RUNTIME=HERE.parent/'scene_bitmap_textures_runtime';DEST=HERE/'handoff.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if '--verify'in sys.argv:
 r=json.loads(DEST.read_text())
 for row in r['files']:assert sha(row['path'])==row['sha256'],row['path']
 for p,h in r['inputs'].items():assert sha(p)==h,p
 print(dict(status='verified',files=len(r['files']),inputs=len(r['inputs'])));raise SystemExit
assert not DEST.exists();inputs={}
for p in(HERE/'verification.json',RUNTIME/'original_verification.json',RUNTIME/'xbox_qualification.json'):
 r=json.loads(p.read_text());assert r['status']=='passed';inputs[str(p)]=sha(p)
 for path,h in r['source_pins'].items():assert sha(path)==h,path;inputs[path]=h
files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))for p in sorted(HERE.rglob('*'))if p.is_file()and'host'not in p.relative_to(HERE).parts and p.name!='handoff.json']
report=dict(schema=1,status='host_models_and_reached_actual_xemu_texture_checkpoint',files=files,inputs=inputs,native_assertions=1193,address_model_cases=786432,filtered_shader_model_cases=768,actual_emulator_executed=True,original_hardware_tested=False,original_ps2_runtime_observed=False,scope='Actual original source image packets and two transfers per initial scene exercised in integrated BTX1. Full VRAM/residency compare independently. Broad address/filter/shader cases are host models; actual target covers only reached initial material. Explicit context/residency and scalar coverage remain models; no general GS or PS2 pixel-equivalence claim.')
DEST.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(dict(status='sealed',files=len(files),inputs=len(inputs)))
