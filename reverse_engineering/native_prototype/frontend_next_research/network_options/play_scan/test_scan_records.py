"""Compare chooser bytes/control with original SETUP and BOOT MIPS instructions.

The actual network/RPC service and C string libraries are explicit fixtures.
No configuration read or successful connection is synthesized for the game.
"""
from pathlib import Path
import hashlib,itertools,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;MASK32=(1<<32)-1;MASK64=(1<<64)-1
def signed(x,n):x&=(1<<n)-1;return x-(1<<n)if x>>(n-1)else x
def snapshot(case):
    result,count,selected,mask,variant=case;b=bytearray(0x440);struct.pack_into('<II',b,0,count&MASK32,selected)
    for i in range(6):
        off=0x30+i*0x68;struct.pack_into('<II',b,off,(mask>>i)&1,0x12345600+i)
        name=f'Combination{i+1}'.encode();a=f'Device{i}'.encode();net=f'Network{5-i}'.encode()
        if variant==1:name=b'Profile0'
        if variant==2:name=b'';b[off+7]=0x80
        if variant==3:name=b'N'*30+bytes([49+i]);a=b'D'*31;net=b'B'*31
        if variant==4:name=b'\xff'
        for pos,data in ((8,name),(0x28,a),(0x48,net)):b[off+pos:off+pos+len(data)+1]=data+b'\0'
    return b
class Machine:
    def __init__(self,case,alignment):
        self.case=case;self.r=[0]*32;self.mem={};self.code={};self.steps=0;self.visited=set();self.base=0x100000+alignment
        for name,a in [('setup_00415590.analysis.bin',0x415590),('boot_001026e0.bin',0x1026e0),('boot_00102748.bin',0x102748)]:
            raw=(HERE/'source'/name).read_bytes();self.code.update(zip(range(a,a+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
        for i in range(0x2800):self.mem[self.base+i]=0xa5
        self.r[4]=self.base;self.r[29]=0x300000;self.r[31]=0xffff0000
        self.saved={i:0x123456780000000000000000+i for i in list(range(16,24))+[30]}
        for i,v in self.saved.items():self.r[i]=v
        for i,v in enumerate(snapshot(case)):self.mem[0x493880+i]=v
    def read(self,a,n):
        assert all(a+i in self.mem for i in range(n)),hex(a)
        return sum(self.mem[a+i]<<(8*i)for i in range(n))
    def write(self,a,v,n):
        for i in range(n):self.mem[a+i]=(v>>(8*i))&255
    def cstring(self,a):
        b=bytearray()
        while self.read(a,1):b.append(self.read(a,1));a+=1
        return bytes(b)
    def external(self,a):
        if a==0x102620:
            assert self.r[4]==0x483820 and self.r[5]==0x493880
            assert self.read(self.base+0x17b0,4)==self.read(self.base+0x17b4,4)==0
            self.r[2]=self.case[0]&MASK64
        elif a==0x1338a8:self.r[2]=len(self.cstring(self.r[4]&MASK32))
        elif a==0x133304:
            data=self.cstring(self.r[5]&MASK32)+b'\0'
            for i,v in enumerate(data):self.write((self.r[4]+i)&MASK32,v,1)
            self.r[2]=self.r[4]
        elif a==0x131470:pass  # Original GetDefault diagnostic, not a network effect.
        else:raise AssertionError(('external',hex(a)))
    def instruction(self,pc,delay=False):
        w=self.code[pc];self.steps+=1;self.visited.add(pc);assert self.steps<12000
        op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;rd=(w>>11)&31;sa=(w>>6)&31;fn=w&63;imm=signed(w,16);branch=None
        addr=(self.r[rs]+imm)&MASK32
        if op==9:self.r[rt]=signed(self.r[rs]+imm,32)&MASK64
        elif op==15:self.r[rt]=signed((w&65535)<<16,32)&MASK64
        elif op in (32,35):self.r[rt]=signed(self.read(addr,1 if op==32 else 4),8 if op==32 else 32)&MASK64
        elif op in (30,55):self.r[rt]=self.read(addr,16 if op==30 else 8)
        elif op in (31,43,63):self.write(addr,self.r[rt],{31:16,43:4,63:8}[op])
        elif op in (26,27):
            base=addr&~7;k=addr&7;v=self.r[rt]&MASK64
            if op==26:
                for i in range(k+1):j=7-k+i;v=(v&~(255<<(8*j)))|(self.read(base+i,1)<<(8*j))
            else:
                for i in range(k,8):j=i-k;v=(v&~(255<<(8*j)))|(self.read(base+i,1)<<(8*j))
            self.r[rt]=v
        elif op in (44,45):
            base=addr&~7;k=addr&7
            if op==44:
                for i in range(k+1):self.write(base+i,self.r[rt]>>(8*(7-k+i)),1)
            else:
                for i in range(k,8):self.write(base+i,self.r[rt]>>(8*(i-k)),1)
        elif op==12:self.r[rt]=self.r[rs]&(w&65535)
        elif op==11:self.r[rt]=int((self.r[rs]&MASK64)<(imm&MASK64))
        elif op==0:
            if fn==0:self.r[rd]=signed((self.r[rt]&MASK32)<<sa,32)&MASK64
            elif fn==45:self.r[rd]=(self.r[rs]+self.r[rt])&MASK64
            elif fn==33:self.r[rd]=signed(self.r[rs]+self.r[rt],32)&MASK64
            elif fn==37:self.r[rd]=(self.r[rs]|self.r[rt])&MASK64
            elif fn==24:self.r[rd]=signed(signed(self.r[rs],32)*signed(self.r[rt],32),32)&MASK64
            elif fn==42:self.r[rd]=int(signed(self.r[rs],64)<signed(self.r[rt],64))
            elif fn==43:self.r[rd]=int((self.r[rs]&MASK64)<(self.r[rt]&MASK64))
            elif fn==10:
                if (self.r[rt]&MASK64)==0:self.r[rd]=self.r[rs]
            elif fn==8:branch=self.r[rs]&MASK32
            else:raise AssertionError((hex(pc),hex(w)))
        elif op in (4,5,6,7,20,21):
            a=self.r[rs]&MASK64;b=self.r[rt]&MASK64
            cond={4:a==b,5:a!=b,6:signed(a,64)<=0,7:signed(a,64)>0,20:a==b,21:a!=b}[op]
            if not cond and op in(20,21):self.r[0]=0;return pc+8
            branch=pc+4+4*imm if cond else pc+8
        elif op==3:
            assert not delay;self.r[31]=pc+8;target=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
            self.instruction(pc+4,True)
            if target in self.code:return target
            self.external(target);self.r[0]=0;return pc+8
        else:raise AssertionError((hex(pc),hex(w)))
        self.r[0]=0
        if branch is not None:
            assert not delay;self.instruction(pc+4,True);return branch
        return pc+4
    def run(self):
        pc=0x415590
        while pc!=0xffff0000:pc=self.instruction(pc)
        assert self.r[29]==0x300000 and all(self.r[i]==v for i,v in self.saved.items())
        rows=bytes(self.mem[self.base+0x17b8+i]for i in range(6*0x26c))
        return f'0 {signed(self.r[2],32)} {self.read(self.base+0x17b4,4)} {self.read(self.base+0x17b0,4)} {rows.hex()}'
def main():
    out=HERE/'tests';out.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'scan_driver.cpp'),'-o',str(out/'scan_driver.exe')]
    result=subprocess.run(cmd,env=env,text=True,capture_output=True);(out/'compile.log').write_text(result.stdout+result.stderr);result.check_returncode()
    cases=[(1,6,d,m,v)for d,m,v in itertools.product((0,1,2,6,7,0xffffffff),range(64),(0,2,3,4))]
    cases += [(r,c,2,63,1)for r,c in itertools.product((-2147483648,-18,-15,-3,-1,0,2,2147483647),(-1,0,1,6))]
    run=subprocess.run([str(out/'scan_driver.exe')],input=''.join(' '.join(map(str,c))+'\n'for c in cases),env=env,text=True,capture_output=True,check=True)
    lines=run.stdout.splitlines();assert len(lines)==len(cases);steps=0;visited=set()
    for case,line in zip(cases,lines):
        for alignment in (0,4):
            cpu=Machine(case,alignment);expected=cpu.run();assert line==expected,(case,alignment,line[:60],expected[:60]);steps+=cpu.steps;visited|=cpu.visited
    assert set(range(0x415590,0x4157c0,4))<=visited, 'Every original scanner instruction must be reached.'
    boundary_cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'scan_boundary_test.cpp'),'-o',str(out/'scan_boundary_test.exe')]
    subprocess.run(boundary_cmd,env=env,check=True,capture_output=True)
    boundary=json.loads(subprocess.check_output([str(out/'scan_boundary_test.exe')],env=env,text=True))
    pins={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()for p in[Path(__file__),HERE/'scan_records.hpp',HERE/'scan_driver.cpp',HERE/'scan_boundary_test.cpp',HERE/'source_evidence.json']}
    report={'status':'passed','cases':len(cases),'original_interpretations':len(cases)*2,'instructions':steps,'differences':0,
            'visited_words':len(visited),'source_pins':pins,**boundary,'scope':'Original SETUP scanner plus BOOT default/record accessors; completed RPC and string calls are fixture boundaries. Both descriptor-copy alignments, all slot enable masks, default filtering and unchanged row tails compared. No native network or PS2 runtime.'}
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
