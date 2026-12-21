"""Compare compiled draft with pinned R5900 functions using controlled API results.

This executes selected integer instructions with mocked system APIs. It does not
emulate the PS2 timer circuit, run the game, or enable an Xbox clock service.
"""
import hashlib,itertools,json,os,random,struct,subprocess
from fractions import Fraction
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
SOURCE=PROJECT/'timer_source'
MASK=(1<<64)-1
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def signed(v,bits):
    v&=(1<<bits)-1
    return v-(1<<bits)if v>>(bits-1)else v
class Machine:
    def __init__(self,base,raw):
        self.base=base;self.words=dict(zip(range(base,base+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
        self.r=[0]*32;self.r[29]=0x20000;self.r[31]=0xfffffffc
        self.mem={};self.events=[];self.steps=0;self.api=lambda target:None
        self.attr_read=False;self.attr_watch=False
    def load(self,a,n):
        if a==0x30014 and n==2 and self.attr_watch:self.attr_read=True
        return sum(self.mem.get(a+i,0)<<(8*i)for i in range(n))
    def store(self,a,n,v):
        for i in range(n):self.mem[a+i]=(v>>(8*i))&255
        if a in(0x10000010,0x10000020):self.events.append([1 if a==0x10000010 else 2,v&0xffffffff,0,0])
    def plain(self,w):
        self.steps+=1
        op,rs,rt,rd,sa,fn=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>6)&31,w&63
        imm=signed(w&65535,16);a=(self.r[rs]+imm)&MASK
        if op==0:
            if fn==0:self.r[rd]=signed((self.r[rt]&0xffffffff)<<sa,32)&MASK
            elif fn==0x2d:self.r[rd]=(self.r[rs]+self.r[rt])&MASK
            elif fn==15:self.events.append([6,0,0,0])
            else:raise AssertionError(('fn',hex(w)))
        elif op==9:self.r[rt]=signed(self.r[rs]+imm,32)&MASK
        elif op==0x19:self.r[rt]=(self.r[rs]+imm)&MASK
        elif op==15:self.r[rt]=signed((w&65535)<<16,32)&MASK
        elif op==12:self.r[rt]=self.r[rs]&(w&65535)
        elif op==13:self.r[rt]=self.r[rs]|(w&65535)
        elif op==0x23:self.r[rt]=signed(self.load(a,4),32)&MASK
        elif op==0x25:self.r[rt]=self.load(a,2)
        elif op==0x37:self.r[rt]=self.load(a,8)
        elif op==0x2b:self.store(a,4,self.r[rt])
        elif op==0x29:self.store(a,2,self.r[rt])
        elif op==0x3f:self.store(a,8,self.r[rt])
        elif op==0x1f:self.store(a,16,self.r[rt]) # R5900 sq, upper64 zero in fixtures
        elif op==0x1e:self.r[rt]=self.load(a,16) # R5900 lq, same explicit input scope
        elif w==0x42000038:self.events.append([7,0,0,0])
        else:raise AssertionError(('op',hex(w)))
        self.r[0]=0
    def run(self):
        pc=self.base
        while pc in self.words:
            assert self.steps<500
            w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31
            if op in(4,5,0x14,0x15):
                self.steps+=1;equal=self.r[rs]==self.r[rt];take=equal if op in(4,0x14)else not equal
                if take or op<0x14:self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op==3:
                self.steps+=1;target=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
                self.r[31]=pc+8;self.plain(self.words[pc+4]);self.api(target);pc+=8
            elif op==0 and(w&63)==8:
                self.steps+=1;nextpc=self.r[rs];self.plain(self.words[pc+4]);pc=nextpc
            else:self.plain(w);pc+=4
        return pc
def timer_original(raw,op,time,mode,handler,ready,add_result):
    m=Machine([0x804700,0x804780,0x8047c0,0x8047f8][op],raw)
    m.store(0x90ef00,8,time);m.store(0x90ef08,4,mode);m.store(0x90ef0c,4,handler);m.store(0x90ef10,4,ready)
    def api(target):
        if target==0x13ccc0:m.events.append([0,m.r[4],0,0])
        elif target==0x13cd28:m.events.append([4,m.r[4],0,0])
        elif target==0x13bec0:
            m.events.append([3,m.r[4],m.r[5],signed(m.r[6],32)]);m.r[2]=add_result&MASK;return
        elif target==0x13bee0:m.events.append([5,m.r[4],m.r[5]&0xffffffff,0])
        else:raise AssertionError(hex(target))
        m.r[2]=0
    m.api=api;m.run()
    result=m.r[2]if op==3 else 0
    return [m.load(0x90ef00,8),m.load(0x90ef08,4),signed(m.load(0x90ef0c,4),32),m.load(0x90ef10,4),result,len(m.events)]+sum(m.events,[]),m.steps
def copy_original(raw,gs,sy,completion,attrs,ss,ssy,sc):
    m=Machine(0x803738,raw);m.store(0x30014,2,attrs);m.attr_watch=True
    calls=[];released=False;syncs=0
    def api(target):
        nonlocal released,syncs
        if target==0x8034e0:m.r[2]=0x40000
        elif target==0x132be0:m.r[2]=20 # sprintf not executed
        elif target==0x100920:
            assert(m.r[4],m.r[5])==(64,64);m.r[2]=0x30000
        elif target==0x114320:
            assert(m.r[4],m.r[5],m.r[7],m.r[8],m.r[9])==(0,0,0,1,0x30000)
            m.r[2]=gs&MASK
        elif target==0x113ff8:
            assert m.r[4]==0;syncs+=1
            m.store(m.r[6],4,completion if syncs==1 else sc)
            m.r[2]=(sy if syncs==1 else ssy)&MASK
        elif target==0x1148d0:
            assert(m.r[4],m.r[5],m.r[7],m.r[8])==(0,0,0x30000,4)
            calls.append('set');m.r[2]=ss&MASK
        elif target==0x1009d0:
            assert m.r[4]==0x30000;released=True;m.r[2]=0
        elif target==0x131470:m.r[2]=0
        else:raise AssertionError(hex(target))
    m.api=api;m.run();m.attr_watch=False
    return[signed(m.r[2],32),int(m.attr_read),int(bool(calls)),int(syncs==2),int(released),m.load(0x30014,2)],m.steps
def readiness_original(raw,stage,ready,status,copy_return):
    m=Machine(0x414a8c,raw);m.r[18]=0x50000;m.r[16]=30
    m.store(0x52640,4,stage);m.store(0x52650,4,ready);calls=[]
    def api(target):
        if target==0x8035c8:assert m.r[4]==0;m.r[2]=status&MASK;calls.append('status')
        elif target==0x803738:
            assert(m.load(0x52640,4),m.load(0x52650,4))==(34,1)
            calls.append('copy');m.r[2]=copy_return&MASK
        elif target==0x8bed80:calls.append('options');m.r[2]=0x4444
        else:raise AssertionError(hex(target))
    m.api=api;m.run()
    return(m.load(0x52640,4),m.load(0x52650,4),calls),m.steps
def main():
    evidence=json.loads((SOURCE/'source_evidence.json').read_text());program={};steps=0
    for r in evidence['functions']:
        base=int(r['address'],16);original=SOURCE/f'{base:08x}.original_mips.bin';p=SOURCE/f'{base:08x}.analysis_mips.bin'
        assert sha(original)==r['original_sha256']and sha(p)==r['analysis_sha256'];program[base]=p.read_bytes()
    preserved={str(p):sha(p)for p in(PROJECT.parent/'frontend_iteration5/native').glob('*')if p.is_file()}
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');out=HERE/'timer_contract_host';out.mkdir(exist_ok=True)
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    source=HERE/'timer_contract_bridge.cpp';exe=out/'test.exe'
    subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(exe)],env=env,check=True)
    rng=random.Random(0x8047f8);commands=['N'];expected=['N 1'];timer_cases=copy_cases=0
    values=[0,1,2,0xfffffffe,0xffffffff,0x100000000,0x7ffffffffffffffe,0x7fffffffffffffff,0xfffffffffffffffe,MASK]
    for op in range(4):
        cases=[(v,mode,h,r,a)for v in values for mode in(0,0x5c1,0xffffffff)for h,r,a in[(0,0,0),(-1,1,-1),(37,7,11)]]
        cases += [(rng.getrandbits(64),rng.getrandbits(32),signed(rng.getrandbits(32),32),rng.getrandbits(32),signed(rng.getrandbits(32),32))for _ in range(3000)]
        for c in cases:
            result,n=timer_original(program[[0x804700,0x804780,0x8047c0,0x8047f8][op]],op,*c);steps+=n;timer_cases+=1
            commands.append('T '+' '.join(map(str,(op,*c))));expected.append('T '+' '.join(map(str,result)))
    # Every concrete 16-bit attribute word, including values read after a
    # non-1 completion. Extra randomized API failures cover ignored outcomes.
    copy_inputs=[(0,1,1,a,0,1,0)for a in range(65536)]
    copy_inputs += list(itertools.product((-7,0,2),(0,1,2),(-5,0,1,2),(0,8,0xffff),(-6,0,1),(-8,1),(0,-3)))
    for c in copy_inputs:
        result,n=copy_original(program[0x803738],*c);steps+=n;copy_cases+=1
        commands.append('C '+' '.join(map(str,c)));expected.append('C '+' '.join(map(str,result)))
    run=subprocess.run([str(exe)],input='\n'.join(commands)+'\n',text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=30)
    run.check_returncode();actual=run.stdout.splitlines();assert len(actual)==len(expected)
    for index,(a,b)in enumerate(zip(actual,expected)):
        assert a==b,(index,commands[index],a,b)
    readiness_cases=0
    for stage,ready,status,copy_result in itertools.product((0,31,32,33,34),(0,1),(-1,0,1,3,0x100000000),(-1,0,1,0xffffffff)):
        result,n=readiness_original(program[0x414a8c],stage,ready,status,copy_result);steps+=n;readiness_cases+=1
        wanted=(stage,ready,[])if stage!=32 else((34,1,['status','copy','options'])if status==0 else(30,ready,['status']))
        assert result==wanted
    # Frequency is exact rational arithmetic; no floating point is needed by
    # the source. These assume zero initial counter phase and every IRQ handled.
    rate=Fraction(147456000,16*18750);period=1/rate
    assert rate==Fraction(12288,25)and period==Fraction(25,12288)
    examples=[{'elapsed_seconds':s,'ideal_delivered_interrupts':(s*rate.numerator)//rate.denominator,
               'ideal_GetTime':2*((s*rate.numerator)//rate.denominator),'milliseconds':1000*s}for s in(1,10,60,3600)]
    assert all(sha(Path(p))==v for p,v in preserved.items())
    report=dict(timer_cases=timer_cases,copy_cases=copy_cases,readiness_cases=readiness_cases,
        interpreted_instructions=steps,source_words=evidence['words_checked'],mismatches=0,
        frt5_native_files_preserved=len(preserved),missing_service_mutation_checks=1,
        ideal_interrupts_per_second=str(rate),ideal_seconds_per_interrupt=str(period),
        ideal_GetTime_units_per_second=str(2*rate),examples=examples,
        inputs={str(p.relative_to(PROJECT)):sha(p)for p in(source,PROJECT/'native/original_timer.hpp',PROJECT/'native/copy_prohibition_contract.hpp',SOURCE/'source_evidence.json')},
        scope='Compiled draft versus pinned integer instructions with mocked external APIs and concrete memory. No original hardware execution, timer-circuit simulation, native copy enforcement or Xbox clock installation.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
