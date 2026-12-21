"""Differential original-IOP checks for small pure configuration primitives.

The existing bounded IOP interpreter supplies branch/load delay behavior.
Original byte/data pins are independent of C++ expectations. ASCII ctype,
strncmp, strcat and representable decimal strtol are explicit library fixtures;
no real identity, file, attachment, or network service is called.
"""
from pathlib import Path
import hashlib,importlib.util,json,os,random,struct,subprocess

HERE=Path(__file__).resolve().parent
CORE=HERE.parent/'native_index/oracle/original_count.py'
spec=importlib.util.spec_from_file_location('pinned_netcnf_iop_core',CORE)
core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
MASK=0xffffffff


def program():
    evidence=json.loads((HERE/'source_evidence.json').read_text())
    raw=(HERE/'source/netcnf.original.irx').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==core.MODULE_SHA
    words={}
    for address in (0x12d4,0x1374,0x13c4,0x15c4):
        row=next(f for f in evidence['functions'] if f['module']=='NETCNF' and f['address']==address)
        data=(HERE/'source'/f'netcnf_{address:08x}.bin').read_bytes()
        assert row['contiguous_listing_complete'] and len(data)==row['bytes']
        assert hashlib.sha256(data).hexdigest()==row['sha256']
        assert data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack(f'<{len(data)//4}I',data)))
    return words,raw


class Machine(core.Machine):
    def __init__(self,words,raw):
        super().__init__(b'x\0',0,program=(words,{}))
        self.ranges += [(0x9400,0x9500,False),(0x500100,0x500600,True)]
        for i,b in enumerate(raw[0xa0+0x9400:0xa0+0x9500]):self.mem[0x9400+i]=b

    def put(self,address,data):
        for i,b in enumerate(data):self.write(address+i,b,1)

    def external(self,address):
        self.calls.append(address)
        assert self.pending is None
        if address==0x9184:
            self.r[2]=4 if ord('0')<=self.r[4]<=ord('9') else 0
        elif address==0x91d4:
            assert self.r[5:7]==[0,10]
            self.r[2]=int(self.cstring(self.r[4]))
        elif address==0x91cc:
            a,b=[self.cstring(p)[:self.r[6]] for p in self.r[4:6]]
            self.r[2]=0 if a==b else (1 if a>b else MASK)
        elif address==0x91a4:
            self.put(self.r[4]+len(self.cstring(self.r[4])),self.cstring(self.r[5])+b'\0')
            self.r[2]=self.r[4]
        else:raise ValueError(f'Unexpected external primitive service: {address:x}')
        self.r[0]=0

    def instruction(self,pc,delay=False):
        w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;rd=(w>>11)&31;sa=(w>>6)&31;fn=w&63
        if op not in (10,12,13,34,38,42,46) and not (op==0 and fn in (2,37,43)):
            return super().instruction(pc,delay)
        self.steps+=1;self.visited.add(pc);r=self.r[:]
        if op in (34,38,42,46):
            address=(r[rs]+core.signed(w,16))&MASK
            aligned=address&~3;offset=address&3
            # R3000 LWL/LWR pairs merge against an immediately pending load
            # to this register. Ordinary instructions still see its old value.
            value=self.pending[1] if self.pending and self.pending[0]==rt else r[rt]
            pending=None
            if op in (34,38):
                pairs=((i,3-offset+i) for i in range(offset+1)) if op==34 else ((i,i-offset) for i in range(offset,4))
                for memory_byte,register_byte in pairs:
                    shift=register_byte*8
                    value=(value&~(255<<shift))|(self.read(aligned+memory_byte,1)<<shift)
                pending=(rt,value)
            else:
                pairs=((i,3-offset+i) for i in range(offset+1)) if op==42 else ((i,i-offset) for i in range(offset,4))
                for memory_byte,register_byte in pairs:
                    self.write(aligned+memory_byte,r[rt]>>(register_byte*8),1)
            if self.pending:self.r[self.pending[0]]=self.pending[1]&MASK
            self.pending=pending;self.r[0]=0
            return pc+4
        if op==10:target,value=rt,int(core.signed(r[rs])<core.signed(w,16))
        elif op==12:target,value=rt,r[rs]&(w&65535)
        elif op==13:target,value=rt,r[rs]|(w&65535)
        elif fn==2:target,value=rd,r[rt]>>sa
        elif fn==37:target,value=rd,r[rs]|r[rt]
        else:target,value=rd,int(r[rs]<r[rt])
        if self.pending:self.r[self.pending[0]]=self.pending[1]&MASK
        self.pending=None;self.r[target]=value&MASK;self.r[0]=0
        return pc+4

    def call(self,address):
        pc=address
        while pc!=self.RETURN:pc=self.instruction(pc)
        assert self.r[29]==self.STACK and all(self.r[i]==v for i,v in self.saved.items()) and not self.pending
        return core.signed(self.r[2])


def execute(case,words,raw):
    machine=Machine(words,raw);kind=case[0]
    if kind=='c':
        _,device,name=case
        machine.put(0x500100,device+b'\0');machine.put(0x500200,name)
        machine.r[4:6]=[0x500100,0x500200]
        result=machine.call(0x15c4)
        final=bytes(machine.read(0x500200+i,1) for i in range(256))
        expected=f'0 {result} {final.hex()}'
    elif kind=='k':
        machine.put(0x500100,case[1]);machine.r[4]=0x500100
        machine.call(0x12d4)
        expected=bytes(machine.read(0xac08+i,1) for i in range(24)).hex()
    else:
        _,width,value,count=case
        machine.r[4:6]=[value,count]
        expected=str(machine.call(0x1374 if width==8 else 0x13c4))
    return expected,machine


def cases():
    out=[]
    for device in (b'mc0:',b'mc1:',b'mcold',b'hdd0:',b'hddx',b'MC0:',b'pfs0:',b'pfsx',b'PFS0:',b''):
        for number in (0,1,2,5,6,7,9,10,11,99,999,1000,1001,9999,10000):
            for prefix in (b'Combination',b'x',b' -',b'\xff'):
                for digits in (str(number).encode(),f'{number:04}'.encode()):
                    value=prefix+digits+b'-ignored-tail'
                    name=value+b'\0'+b'\xa5'*(255-len(value))
                    out.append(('c',device,name))
    # All possible identity-byte values at every one of its eight positions.
    for position in range(8):
        for value in range(256):
            data=bytearray(b'\xa5'*8);data[position]=value;out.append(('k',bytes(data)))
    for value in range(256):
        for count in range(9):out.append(('r',8,value,count))
    rng=random.Random(0x15c4)
    for value in [0,1,0xffff,0x8000,0x5555,0xaaaa]+[rng.randrange(0x10000) for _ in range(1024)]:
        for count in range(9):out.append(('r',16,value,count))
    return out


def line(case):
    if case[0]=='c':return f'c {case[1].hex() or "-"} {case[2].hex()}'
    if case[0]=='k':return 'k '+case[1].hex()
    return ' '.join(map(str,case))


def check_unaligned_core(raw):
    checks=0
    for alignment in range(4):
        address=0x500180+alignment
        for reverse in (False,True):
            pair=[(34,3),(38,0)]
            if reverse:pair.reverse()
            words={0x3000+4*i:(op<<26)|(4<<21)|(5<<16)|offset for i,(op,offset) in enumerate(pair)}
            words[0x3008]=0
            machine=Machine(words,raw)
            machine.put(0x500180,bytes.fromhex('1032547698badcfe'))
            machine.r[4:6]=[address,0x89abcdef]
            machine.instruction(0x3000)
            assert machine.r[5]==0x89abcdef and machine.pending[0]==5
            machine.instruction(0x3004)
            expected=machine.read(address,4)
            assert machine.pending==(5,expected)
            machine.instruction(0x3008)
            assert machine.r[5]==expected and machine.pending is None
            checks+=1
            pair=[(42,3),(46,0)]
            if reverse:pair.reverse()
            words={0x3000+4*i:(op<<26)|(4<<21)|(5<<16)|offset for i,(op,offset) in enumerate(pair)}
            machine=Machine(words,raw)
            machine.put(0x50017f,b'\xa5'*10)
            machine.r[4:6]=[address,0x67452301]
            machine.instruction(0x3000);machine.instruction(0x3004)
            expected=bytearray(b'\xa5'*10)
            expected[alignment+1:alignment+5]=bytes.fromhex('01234567')
            assert bytes(machine.read(0x50017f+i,1) for i in range(10))==expected
            checks+=1
    return checks


def main():
    words,raw=program();data=cases();output=HERE/'tests';output.mkdir(exist_ok=True)
    unaligned_checks=check_unaligned_core(raw)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'primitives_driver.cpp'),'-o',str(output/'primitives_driver.exe')]
    build=subprocess.run(command,capture_output=True,text=True,env=env)
    (output/'compile.log').write_text(build.stdout+build.stderr);build.check_returncode()
    run=subprocess.run([str(output/'primitives_driver.exe')],input='\n'.join(line(c) for c in data)+'\n',text=True,capture_output=True,check=True,env=env)
    lines=run.stdout.splitlines();assert len(lines)==len(data)
    steps=0;visited=set()
    for case,native in zip(data,lines):
        expected,machine=execute(case,words,raw)
        assert native==expected,(case,native,expected)
        steps+=machine.steps;visited.update(machine.visited)
    # Native-only owned-buffer boundaries intentionally do not execute the
    # original unbounded digit search after a terminator or outside a buffer.
    boundaries=[('c',b'mc0:',b'no digits\0'+b'\xa5'*246),('c',b'mc0:',b'X'*256)]
    checked=subprocess.run([str(output/'primitives_driver.exe')],input='\n'.join(line(c) for c in boundaries)+'\n',text=True,capture_output=True,check=True,env=env)
    for case,result,boundary in zip(boundaries,checked.stdout.splitlines(),(2,1)):
        assert result==f'{boundary} 0 {case[2].hex()}'
    paths=[Path(__file__),CORE,HERE/'primitives.hpp',HERE/'primitives_driver.cpp',HERE/'source_evidence.json',HERE/'grammar_tables.json']
    report={'status':'passed','comparisons':len(data),'native_boundary_checks':len(boundaries),
            'synthetic_oracle_unaligned_checks':unaligned_checks,
            'original_instructions_executed':steps,'visited_words':len(visited),'mismatches':0,
            'functions':[hex(a) for a in (0x12d4,0x1374,0x13c4,0x15c4)],
            'source_pins':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
            'scope':'Original zero-base IOP instructions versus portable primitives with explicit ASCII/library fixtures. No PS2 execution, real identity read, file decoding or successful environment/network configuration.'}
    (output/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_pins'},indent=2))

if __name__=='__main__':main()
