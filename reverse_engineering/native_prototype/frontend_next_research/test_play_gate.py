"""Compare portable gate traces to a bounded interpreter of verified original words.

Only gate integer/control instructions execute. External APIs, the scanner,
string services and window services are controlled fixtures; no PS2 game runs.
"""
from pathlib import Path
import hashlib,itertools,json,os,struct,subprocess
from extract_play_gate import main as extract
HERE=Path(__file__).resolve().parent
U32=(1<<32)-1;U64=(1<<64)-1
def signed(v,n):v&=(1<<n)-1;return v-(1<<n) if v>>(n-1) else v
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class Machine:
    def __init__(self,code,case):
        self.code=code;self.case=case;self.r=[0]*32;self.mem={};self.trace=[];self.visited=set();self.strings={};self.steps=0
        self.r[4]=0x100000;self.r[29]=0x300000;self.r[31]=0xffff0000
        self.initial={r:(0x99abcdef0123456787654321+r)for r in range(16,24)}
        self.initial.update({30:0x98123456123456})
        self.r[:]=[self.initial.get(i,x)for i,x in enumerate(self.r)]
        flags=case[5]
        for o,v in [(0x2654,flags&3),(0x134c,bool(flags&4)),(0x1d4,bool(flags&8)),(0x998,79),(0x964,37),(0x99c,0x76543210),(0x17b4,case[3]),(0x17b0,case[4])]:self.write(0x100000+o,v,4)
        self.write(0x8ffaf0,0x700000,4);self.write(0x700030,0,4)
    def read(self,a,n):
        assert all(a+i in self.mem for i in range(n)),hex(a)
        return sum(self.mem[a+i]<<(8*i)for i in range(n))
    def write(self,a,v,n):
        for i in range(n):self.mem[a+i]=(v>>(i*8))&255
    def state(self,o):return self.read(0x100000+o,4)
    def instruction(self,pc,delay=False):
        assert 0x4152d8<=pc<0x41558c and pc%4==0,hex(pc)
        self.visited.add(pc);self.steps+=1;assert self.steps<500
        w=struct.unpack_from('<I',self.code,pc-0x4152d8)[0]
        op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;rd=(w>>11)&31;imm=signed(w,16)
        branch=None
        if op==9:self.r[rt]=signed((self.r[rs]&U32)+imm,32)&U64
        elif op==15:self.r[rt]=signed((w&65535)<<16,32)&U64
        elif op==35:self.r[rt]=signed(self.read((self.r[rs]+imm)&U32,4),32)&U64
        elif op==43:self.write((self.r[rs]+imm)&U32,self.r[rt],4)
        elif op==30:self.r[rt]=self.read((self.r[rs]+imm)&U32,16)
        elif op==31:self.write((self.r[rs]+imm)&U32,self.r[rt],16)
        elif op==0 and (w&63)==45:self.r[rd]=(self.r[rs]+self.r[rt])&U64
        elif op==0 and (w&63)==8:branch=self.r[rs]&U32
        elif op==4:branch=pc+4+4*imm if (self.r[rs]&U64)==(self.r[rt]&U64) else pc+8
        elif op==7:branch=pc+4+4*imm if signed(self.r[rs],64)>0 else pc+8
        elif op==3:
            assert not delay;self.r[31]=pc+8
            self.instruction(pc+4,True);self.external(((pc+4)&0xf0000000)|((w&0x3ffffff)<<2))
            self.r[0]=0;return pc+8
        else:raise AssertionError((hex(pc),hex(w)))
        self.r[0]=0
        if branch is not None:
            assert not delay;self.instruction(pc+4,True);return branch
        return pc+4
    def external(self,address):
        r=self.r;a,b,c,d,t0,t1=r[4:10]
        status,session,scan,count,selected,_=self.case
        if address==0x8035c8:assert a==0;self.trace.append('status');r[2]=status&U64
        elif address==0xa03380:self.trace.append('session');r[2]=session&U64
        elif address==0x415590:assert a==0x100000;self.trace.append('scan');r[2]=scan&U64
        elif address==0xa03020:
            assert a==0x100000;self.trace.append('mem:%d,%d,%d,%d'%(self.read(b,4),self.read(b+4,4),c,self.state(0x2654)))
        elif address==0x8c0408:
            assert a==0x700000 and c==0;r[2]=0x600000+b*4;self.strings[r[2]]=(b,)
        elif address==0x809470:
            assert b==0x400;self.strings[a]=self.strings[c]
        elif address==0x809798:
            assert b==0x400 and c==0x4837e8 # original ASCII LF LF string conversion
        elif address==0x809710:
            assert b==0x400;self.strings[a]+=self.strings[c]
        elif address==0x40f100:
            assert a==0x101330;words=self.strings[c]+(0,)
            self.trace.append('notice:%d,%d,%d,%d,%d,%d,%d,%d'%(self.strings[b][0],words[0],words[1],self.read(t0,4),self.read(t0+4,4),t1,d,self.state(0x134c)))
        elif address==0x8c7e18:
            assert a==0x100000 and c==1
            if b==0x101330:self.trace.append('focus_notice:%d'%self.state(0x134c))
            elif b==0x1001b8:self.trace.append('focus_config:%d,%d,%d,%d'%(self.state(0x1d4),self.state(0x998),self.state(0x964),self.state(0x99c)))
            else:raise AssertionError(hex(b))
        elif address==0x131470:assert a==0x4837f0;self.trace.append('unexpected:%d'%signed(b,32))
        else:raise AssertionError(hex(address))
    def run(self):
        pc=0x4152d8
        while pc!=0xffff0000:pc=self.instruction(pc)
        assert self.r[29]==0x300000
        assert all(self.r[i]==v for i,v in self.initial.items())
        final=[self.state(o)for o in (0x2654,0x134c,0x1d4,0x998,0x964,0x99c)]
        self.trace.append('final:'+','.join(str(n)for n in final)+',0')
        return ';'.join(self.trace)
def main():
    extract()
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');exe=HERE/'play_gate_driver.exe'
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    subprocess.run([str(compiler),'-std=c++14','-O2','-Wall','-Wextra','-Werror','-fno-exceptions','-fno-rtti',str(HERE/'play_gate_driver.cpp'),'-o',str(exe)],check=True,env=env)
    boundary_exe=HERE/'play_gate_boundaries.exe'
    subprocess.run([str(compiler),'-std=c++14','-O2','-Wall','-Wextra','-Werror','-fno-exceptions','-fno-rtti',str(HERE/'play_gate_boundaries.cpp'),'-o',str(boundary_exe)],check=True,env=env)
    boundaries=json.loads(subprocess.run([str(boundary_exe)],check=True,env=env,text=True,capture_output=True).stdout)
    ints=[-(1<<31),-15,-2,-1,0,1,2,3,5,(1<<31)-1]
    cases=list(itertools.product(ints,[-1,0,1,2],ints,[0,3],[0,2],range(16)))
    # The scanner's successful result normally implies count>0. The gate has
    # no validation, so also retain source behavior for unusual API fixtures.
    run=subprocess.run([str(exe)],input=''.join(' '.join(map(str,x))+'\n'for x in cases),text=True,capture_output=True,check=True,env=env)
    lines=run.stdout.splitlines();assert len(lines)==len(cases)
    code=(HERE/'004152d8.analysis_mips.bin').read_bytes();visited=set();instructions=0
    for case,line in zip(cases,lines):
        m=Machine(code,case);expected=m.run();assert line==expected,(case,line,expected)
        visited.update(m.visited);instructions+=m.steps
    assert visited==set(range(0x4152d8,0x41558c,4)),[hex(x)for x in set(range(0x4152d8,0x41558c,4))-visited]
    report=dict(status='passed',cases=len(cases),mismatches=0,original_gate_instruction_words=len(visited),
        interpreted_instructions=instructions,original_external_services_executed=False,full_ps2_execution=False,xbox_execution=False,
        compared='ordered gate query/effect traces, flags at callback boundaries, final child fields, complete gate branch coverage, preserved nonvolatile registers and stack',
        source_inputs={p.name:sha(p)for p in [HERE/'play_gate.hpp',HERE/'play_gate_driver.cpp',HERE/'play_gate_boundaries.cpp',HERE/'extract_play_gate.py',HERE/'play_words.hpp',Path(__file__),HERE/'source_evidence.json',HERE/'004152d8.analysis_mips.bin']},compiler=str(compiler),executable_sha256=sha(exe),missing_service_boundary_checks=boundaries)
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
