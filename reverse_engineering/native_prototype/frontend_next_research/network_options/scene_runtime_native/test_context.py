"""Compare retained runtime context services to original words, not native expected values."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host'
sys.path.insert(0,str(BASE/'inherited_context_contract'))
from original import Machine
import source_pin
visibility='--visibility' in sys.argv;pane='--pane' in sys.argv;prefix='pane'if pane else'visibility'if visibility else'context'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
report=json.loads((HERE/'verification.json').read_text())
sources=[Path(p)for p in report['inputs']if p.endswith('.cpp')and Path(p).name!='test_runtime.cpp']+[HERE/('pane_bridge.cpp'if pane else'context_bridge.cpp')]
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',*map(str,sources),'-o',str(HOST/'context.exe')]
r=subprocess.run(command,capture_output=True,text=True,env=env);(HOST/'context_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
before=HOST/(prefix+'_inputs.bin');actual=HOST/(prefix+'_actual.bin')
r=subprocess.run([str(HOST/'context.exe'),str(before),str(actual)]+(['visibility']if visibility else[]),capture_output=True,text=True,env=env);(HOST/(prefix+'_test.log')).write_text(r.stdout+r.stderr);r.check_returncode()
extra={}
if visibility or pane:
 import csv
 elf=source_pin.elf.original()
 for row in csv.DictReader((HERE/('export_primitive_visibility/instructions.tsv'if pane else'export_visibility/instructions.tsv')).open(),delimiter='\t'):
  a=int(row['address'],16);raw=bytes.fromhex(row['bytes']);assert raw==source_pin.elf.raw(elf,a,4);extra[a]=int.from_bytes(raw,'little')
classes=(0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0)
regions=[(0x4000000,32768 if pane else 8192)]+[(a,320)for a in classes]+[(0x502ed4,44)]
size=sum(n for a,n in regions);data=before.read_bytes();got=actual.read_bytes();assert len(data)==320*(size+32)and len(got)==320*size
expected=[];steps=0
for i in range(320):
 row=data[i*(size+32):(i+1)*(size+32)];entry,obj,count,*rest=struct.unpack_from('<8I',row);m=Machine();m.words.update(extra);pos=32
 for address,n in regions:
  for offset,v in enumerate(row[pos:pos+n]):m.memory[address+offset]=v
  pos+=n
 _,n=m.invoke(entry,obj,*rest[:count]);steps+=n
 want=b''.join(bytes(m.memory[address+offset]for offset in range(n))for address,n in regions);expected.append(want);observed=got[i*size:(i+1)*size]
 if observed!=want:
  (HOST/(prefix+'_failure_actual.bin')).write_bytes(observed);(HOST/(prefix+'_failure_expected.bin')).write_bytes(want)
  offsets=[k for k,(a,b)in enumerate(zip(observed,want))if a!=b]
  (HOST/(prefix+'_failure.json')).write_text(json.dumps(dict(case=i,entry=entry,offsets=offsets),indent=2)+'\n');raise AssertionError((i,offsets[:24]))
(HOST/(prefix+'_expected.bin')).write_bytes(b''.join(expected))
evidence=dict(elf=str(source_pin.elf.ELF),elf_sha256=source_pin.elf.ELF_SHA,original_ranges=json.loads((BASE/'inherited_context_contract/source_evidence.json').read_text()),original_globals={hex(a):source_pin.elf.raw(source_pin.elf.original(),a,n).hex()for a,n in((0x502ed4,4),(0x502ee8,4),(0x502efc,4))})
evidence['extra_words']={hex(a):v for a,v in extra.items()}
(HERE/(prefix+'_source_evidence.json')).write_text(json.dumps(evidence,indent=2)+'\n')
paths=sources+[Path(__file__),HERE/'runtime.hpp',HERE/(prefix+'_source_evidence.json'),BASE/'inherited_context_contract/original.py',BASE/'inherited_context_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',before,HOST/(prefix+'_expected.bin')]+([HERE/('export_primitive_visibility/instructions.tsv'if pane else'export_visibility/instructions.tsv')]if visibility or pane else[])
scope='Original166bec Pane hit bounds, including low-word products, wrapped sums, signed division and three-quarter expansion; 320 complete original memory comparisons plus two explicit original-trap boundaries.'if pane else'Original Core/Composite visibility, recursive live child traversal and hit bounds; full-word signed wrapping, forced visibility and inactive list nodes. Complete arena/class/global bytes compared; original return registers are not exposed by this method-effect owner.'if visibility else'Actual retained owner 150a60/150ba0 with source class metadata, wrapped translation, clip, and nested original propagation including inactive list nodes. Complete arena, class and geometry globals compared. These are authored owned graph inputs, not full original scene creation.'
result=dict(status='passed',cases=320,original_instructions=steps,compared_bytes=len(got),scope=scope,inputs={str(p):sha(p)for p in paths})
(HERE/(prefix+'_verification.json')).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items()if k!='inputs'},indent=2))
