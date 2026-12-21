"""Original tail/show/hide words over exact captured retained owner state."""
from pathlib import Path
import csv,hashlib,importlib.util,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host'
def load(name,p):
 spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
source=load('root_order_geometry_source',BASE/'live_geometry_native/source.py');words,proof=source.program();raw=source.elf.original()
extra={};listings=[*sorted((BASE/'hierarchy_links_contract').glob('export_*/instructions.tsv')),BASE/'initial_input_contract/export_01/instructions.tsv']
for path in listings:
 for row in csv.DictReader(path.open(),delimiter='\t'):
  a=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert source.elf.raw(raw,a,4)==b;extra[a]=int.from_bytes(b,'little')
words.update(extra)
report=json.loads((HERE/'verification.json').read_text());files=[Path(p)for p in report['inputs']if p.endswith('.cpp')and not Path(p).name.startswith('test_')]
if HERE/'list_order.cpp'not in files:files.append(HERE/'list_order.cpp')
files.append(HERE/'order_bridge.cpp');env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',*map(str,files),'-o',str(HOST/'order.exe')]
r=subprocess.run(cmd,env=env,capture_output=True,text=True);(HOST/'order_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(HOST/'order.exe'),str(HOST/'order_inputs.bin'),str(HOST/'order_actual.bin')],env=env,capture_output=True,text=True);(HOST/'order.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr);r.check_returncode()
classes=(0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20);regions=[(0x4000000,32768)]+[(a,336)for a in classes]+[(0x502ed4,44)];size=sum(n for a,n in regions)
before=(HOST/'order_inputs.bin').read_bytes();actual=(HOST/'order_actual.bin').read_bytes();assert len(before)==128*(size+8)and len(actual)==128*size
steps=0;expected=[];fixtures=[]
for i in range(128):
 row=before[i*(size+8):(i+1)*(size+8)];entry,obj=struct.unpack_from('<2I',row);m=source.integer.Machine(words);off=8
 for address,n in regions:
  for j,b in enumerate(row[off:off+n]):m.memory[address+j]=b
  off+=n
 _,count=m.invoke(entry,obj);steps+=count;want=b''.join(bytes(m.memory[a+j]for j in range(n))for a,n in regions);got=actual[i*size:(i+1)*size];expected.append(want);fixtures.append(dict(entry=hex(entry),object=hex(obj),instructions=count))
 if want!=got:
  (HOST/'order_first_failure.actual.bin').write_bytes(got);(HOST/'order_first_failure.expected.bin').write_bytes(want);detail=dict(case=i,entry=hex(entry),object=hex(obj),offset=next(j for j,(a,b)in enumerate(zip(got,want))if a!=b));(HOST/'order_first_failure.json').write_text(json.dumps(detail,indent=2));raise AssertionError(detail)
(HOST/'order_expected.bin').write_bytes(b''.join(expected));sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins=files+[Path(__file__),HERE/'runtime.hpp',BASE/'live_geometry_native/source.py',BASE/'initial_input_contract/original_integer.py',*listings,source.elf.ELF]
result=dict(status='passed',cases=128,original_instructions=steps,compared_bytes=len(actual),scope='Original tail/show/hide on captured retained root and child state, including full arena, eight live classes and signed timer/global bytes. This independently proves method effects; initial construction is native input, not an original constructor parity claim.',fixtures=fixtures,source=proof,extra_words={hex(a):v for a,v in extra.items()},inputs={str(p):sha(p)for p in pins})
(HERE/'order_verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k]for k in('status','cases','original_instructions','compared_bytes')}))
