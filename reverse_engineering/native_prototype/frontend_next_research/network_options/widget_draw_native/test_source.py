"""Compare complete mapped bytes and service order with original draw instructions.

Declared external painters/submissions are observers in these isolated tests,
not implementations of a renderer. Actual scene integration stops at missing GPU.
"""
from pathlib import Path
import ctypes, hashlib, importlib.util, itertools, json, os, random, struct, subprocess, sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(n,p):
    s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('draw_source_elf',BASE/'initial_input_contract/source_pin.py')
integer=load('draw_source_integer',BASE/'initial_input_contract/original_integer.py')
raw=elf.original();evidence=BASE/'inherited_context_contract/source_evidence.json'
report=json.loads(evidence.read_text());words={};pins={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
entries=(0x14d5bc,0x14d678,0x14fcfc,0x14fd98,0x1507ec)
for entry in entries:
    row=next(r for r in report['ranges']if r['address']==entry);p=Path(row['binary']);b=p.read_bytes()
    assert sha(p)==row['sha256'] and b==elf.raw(raw,entry,len(b));pins[str(p)]=sha(p)
    words.update(zip(range(entry,entry+len(b),4),struct.unpack('<'+'I'*(len(b)//4),b)))
for p in(Path(__file__),HERE/'draw.cpp',HERE/'draw.hpp',HERE/'bridge.cpp',BASE/'live_geometry_native/geometry.hpp',evidence,elf.ELF,BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=sha(p)
def short(p):
    b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'draw.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True)
(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n');r.check_returncode()
dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.draw_run.argtypes=[ctypes.POINTER(ctypes.c_uint32)]*2;lib.draw_run.restype=ctypes.c_uint
START=0x60000;SIZE=0x6000;N=SIZE//4;INPUT=99+N;OUT=INPUT+64*13
def fixture(entry,mode=0,at=0):
    row=[entry,START,mode,at]+[0]*(INPUT-4)
    def put(a,v):
        if START<=a<START+SIZE:i=4+(a-START)//4
        elif 0x502f00<=a<0x502f2c:i=4+N+(a-0x502f00)//4
        elif 0x1c28b0<=a<0x1c2a00:i=15+N+(a-0x1c28b0)//4
        else:raise ValueError(hex(a))
        row[i]=v&0xffffffff
    for off,v in((0x4c,0x64000),(0x98,1),(0x9c,0x80000002),(0x570,0x710000),(0x574,0x710010),(0x620,0x710020),(0x5b4,1),(0x5e8,0x700030),(0x5a0,0xfffffff0),(0x5a4,0x80000000),(0x5e4,0xffffffff),(0x5e0,0x12345678),(0x858,1),(0x868,1),(0x834,7),(0x83c,448*16),(0x82c,160)):
        put(START+off,v)
    put(0x64000+0xe0,0x700010);put(0x1c28b0+0x74,0x14d5bc);put(0x1c28b0+0x78,0x14d678)
    put(0x502f10,640);put(0x502f14,448);put(0x502f18,123);put(0x502f1c,456)
    return row,put
cases=[]
for entry,bank,field,odd,dirty,normal in itertools.product(entries,(0,1),(0,1),(0,1),(0,1),(0,1)):
    row,p=fixture(entry);p(START+0x4ec,bank);p(0x502f28,field);p(0x502f00,odd);p(START+0x98,dirty);p(START+0x868,normal);cases.append(row)
for entry,mode,at in itertools.product(entries,range(1,7),range(1,9)):
    row,p=fixture(entry,mode,at);cases.append(row)
# Reserved packet bits, wrapped arithmetic, both banks/field variants and full
# raw field values. Odd uses boolean8 for origin but low32 shift3 for scissor.
rng=random.Random(0x53484431)
for i in range(512):
    row,p=fixture(entries[i%len(entries)]);p(START+0x4ec,i%2)
    for a in(0x502f00,0x502f14,0x502f18,0x502f1c,0x502f28,START+0x834,START+0x83c,START+0x82c):p(a,rng.getrandbits(32))
    for offset in(0x650,0x654,0x660,0x664,0x6a0,0x6a4,0x6b0,0x6b4,0x6f0,0x6f4,0x700,0x704,0x740,0x744,0x750,0x754):p(START+offset,rng.getrandbits(32))
    for off in(0x98,0x570,0x574,0x620,0x5b4,0x5e8,0x858,0x868):
        if rng.getrandbits(1):p(START+off,0)
    if rng.getrandbits(1):p(0x64000+0xe0,0)
    cases.append(row)
instructions=0;expected=bytearray();actual=bytearray();inputs=bytearray()
for index,row in enumerate(cases):
    m=integer.Machine(words)
    for i,v in enumerate(row[4:4+N]):m.store(START+i*4,4,v)
    for i,v in enumerate(row[4+N:15+N]):m.store(0x502f00+i*4,4,v)
    for i,v in enumerate(row[15+N:]):m.store(0x1c28b0+i*4,4,v)
    trace=[]
    def service(pc):
        obj=m.r[4]&0xffffffff
        if pc==0x151524:obj=m.r[5]&0xffffffff;args=[m.r[4],m.load(m.r[6],4)]
        elif pc==0x700030:args=m.r[5:10]
        else:assert pc in(0x700010,0x171828,0x150054),hex(pc);args=[]
        rec=[pc,obj,len(args)]
        for v in args:rec +=[v&0xffffffff,v>>32]
        trace.extend(rec+[0]*(13-len(rec)));count=len(trace)//13
        if count==row[3]:
            mode=row[2]
            if mode==1:m.store(START+0x4ec,4,m.load(START+0x4ec,4)^1);m.store(START+0x9c,4,0x89abcdef)
            elif mode==2:
                for off in(0x570,0x574,0x620):m.store(START+off,4,0)
            elif mode==3:m.store(START+0x5b4,4,1);m.store(START+0x5e8,4,0x700030)
            elif mode==4:m.store(START+0x858,4,0);m.store(START+0x85c,4,0x12345678);m.store(START+0x860,4,0xfedcba98)
            elif mode==5:m.store(START+0x868,4,m.load(START+0x868,4)^1);m.store(0x1c28b0+0x78,4,0x14d5bc)
            elif mode==6:
                for off,v in((0x5a0,0x80000001),(0x5a4,0xffffffff),(0x5e4,0x87654321),(0x5e0,0xfedcba98)):m.store(START+off,4,v)
    m.api=service;m.invoke(row[0],row[1]);instructions+=m.steps
    count=len(trace)//13;values=[0,0,count,count]+[m.load(START+i*4,4)for i in range(N)]+[m.load(0x502f00+i*4,4)for i in range(11)]+[m.load(0x1c28b0+i*4,4)for i in range(84)]+trace+[0]*(64*13-len(trace))
    want=struct.pack('<'+'I'*OUT,*values);out=(ctypes.c_uint32*OUT)();lib.draw_run((ctypes.c_uint32*INPUT)(*row),out);got=bytes(out)
    if got!=want:
        for name,b in(('actual',got),('expected',want),('input',struct.pack('<'+'I'*INPUT,*row))):(HERE/f'first_failure.{name}.bin').write_bytes(b)
        raise AssertionError(dict(case=index,entry=hex(row[0]),mode=row[2],at=row[3],word=next(j for j in range(OUT)if got[j*4:j*4+4]!=want[j*4:j*4+4])))
    expected+=want;actual+=got;inputs+=struct.pack('<'+'I'*INPUT,*row)
for name,b in(('expected',expected),('actual',actual),('inputs',inputs)):(HERE/f'{name}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=len(actual),source_pins=pins,input_sha256=sha(HERE/'inputs.bin'),scope=__doc__)
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
