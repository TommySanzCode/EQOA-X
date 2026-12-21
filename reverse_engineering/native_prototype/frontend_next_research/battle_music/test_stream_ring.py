"""Compare transfer plans/flag writes with original SNDDRV instruction slices.

Real hardware APIs are recorded and return controlled values. This test does
not claim DMA timing, full IOP emulation, streaming playback, or audio parity.
"""
import hashlib,json,os,struct,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
TIMER=HERE.parents[1]/'frontend_iteration6/tests'
sys.path.insert(0,str(TIMER))
from test_timer_contract import Machine,signed

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

class Iop(Machine):
    def __init__(self,base,raw,half,seed):
        super().__init__(base,raw)
        self.half=half;self.seed=seed;self.buffers=(0x1000000,0x1100000)
        self.chunk=self.buffers[half];self.transfers=[];self.result=0
        self.store(0x11248,4,self.buffers[0]);self.store(0x1124c,4,self.buffers[1])
        self.store(0x11250,4,0x70000);self.store(0x11254,4,0x90000)
        self.api=self.call;self.r[4]=half
    def load(self,address,count):
        if self.chunk<=address and address+count<=self.chunk+0x20000:
            return sum(self.mem.get(address+i,((address+i-self.chunk)*37+self.seed)&255)<<(8*i) for i in range(count))
        return super().load(address,count)
    def plain(self,word):
        op=word>>26;rs=(word>>21)&31;rt=(word>>16)&31;rd=(word>>11)&31
        if op==0 and (word&63)==0x21:
            self.r[rd]=(self.r[rs]+self.r[rt])&0xffffffff;self.steps+=1
        elif op==0x28:
            self.store((self.r[rs]+signed(word&65535,16))&0xffffffff,1,self.r[rt]);self.steps+=1
        else:super().plain(word)
        self.r=[value&0xffffffff for value in self.r];self.r[0]=0
    def call(self,target):
        if target==0x8d24:self.r[2]=0
        elif target==0x8ef8:
            assert self.r[4:6]==[1,0]
            count=self.load(self.r[29]+16,4)
            self.transfers.append((self.r[6]-self.chunk,self.r[7]-0x70000,count))
            self.r[2]=0 # accepted DMA request; not completion
        elif target==0x8f00:
            assert self.r[4:6]==[1,0]
            self.r[2]=self.result&0xffffffff
        else:raise AssertionError(('unexpected API',hex(target)))
    def run(self):
        pc=self.base
        while pc in self.words:
            assert self.steps<500
            word=self.words[pc];op=word>>26;rs=(word>>21)&31;rt=(word>>16)&31
            if op in (4,5):
                take=(self.r[rs]==self.r[rt]) if op==4 else (self.r[rs]!=self.r[rt])
                self.steps+=1;self.plain(self.words[pc+4])
                pc=pc+4+signed(word&65535,16)*4 if take else pc+8
            elif op in (2,3):
                target=((pc+4)&0xf0000000)|((word&0x3ffffff)<<2)
                self.steps+=1
                if op==3:self.r[31]=pc+8
                self.plain(self.words[pc+4])
                if op==3:self.call(target);pc+=8
                else:pc=target
            elif op==0 and (word&63)==8:
                target=self.r[rs];self.steps+=1;self.plain(self.words[pc+4]);pc=target
            else:self.plain(word);pc+=4
        return pc

def program(base):
    path=HERE/'source'/f'iop_{base:08x}.original.bin'
    evidence=json.loads((HERE/'source/evidence.json').read_text())
    record=next(r for r in evidence['functions'] if r['module']=='SNDDRV' and int(r['address'],16)==base)
    assert sha(path)==record['original_sha256']
    return path,path.read_bytes()

def main():
    beginpath,beginraw=program(0xc90);pollpath,pollraw=program(0xe34)
    folder=HERE/'tests/stream_ring';folder.mkdir(parents=True,exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');exe=folder/'test.exe'
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'stream_ring_bridge.cpp'),'-o',str(exe)],check=True,env=env)
    commands=[];expected=[];instructions=0;cases=0
    # Values include waits/errors and repeated post-completion polls. A failed
    # completion is never substituted with ready; begin is already accepted.
    sequences=[[-9,0,2,1,0,-1,1,1],[1,1],[0]*7+[1]+[0]*3+[1]]
    for half in range(2):
        for seed in (0,1,2,3,6,37,127,255):
            for sequence in sequences:
                vm=Iop(0xc90,beginraw,half,seed);vm.run();instructions+=vm.steps
                assert len(vm.transfers)==1
                transfer=vm.transfers[0];assert transfer[0]==0
                changed=[(a-vm.chunk,v) for a,v in sorted(vm.mem.items()) if vm.chunk<=a<vm.chunk+0x20000 and v!=((a-vm.chunk)*37+seed)&255]
                expected.append(f'B {vm.load(0x11228,4)} {vm.load(0x1125c,4)} 0 '+ ' '.join(map(str,transfer))+''.join(f' {a}:{v}' for a,v in changed))
                for completion in sequence:
                    vm.base=0xe34;vm.words=dict(zip(range(0xe34,0xe34+len(pollraw),4),struct.unpack('<%dI'%(len(pollraw)//4),pollraw)))
                    vm.r[31]=0xfffffffc;vm.result=completion;vm.transfers=[];vm.steps=0
                    vm.run();instructions+=vm.steps
                    if vm.transfers:
                        assert vm.r[2]==0 and len(vm.transfers)==1
                        expected.append(f'P 1 {vm.load(0x1125c,4)} 1 '+' '.join(map(str,vm.transfers[0])))
                    else:
                        expected.append(f'P {2 if vm.r[2] else 0} {vm.load(0x1125c,4)} 0 0 0 0')
                commands.append(f'{half} {seed} {len(sequence)} '+' '.join(map(str,sequence)));cases+=1
    expected.append('VALIDATION_OK')
    result=subprocess.run([str(exe)],input='\n'.join(commands)+'\n',capture_output=True,text=True,env=env,check=True,timeout=30)
    actual=result.stdout.splitlines()
    assert len(actual)==len(expected),(len(actual),len(expected))
    for index,(a,b) in enumerate(zip(actual,expected)):assert a==b,(index,a,b)
    report={'status':'passed','source_instruction_cases':cases,'compared_rows':len(actual),'interpreted_instructions':instructions,'mismatches':0,
        'source_pins':{str(p):sha(p) for p in (beginpath,pollpath,HERE/'stream_ring.hpp',HERE/'stream_ring_bridge.cpp',Path(__file__),TIMER/'test_timer_contract.py')},
        'limit':'Normal DMA submission with controlled completion results; source instruction/plan/flag comparison only. Busy-submit retry, asynchronous disk IO, PCM generation and hardware timing are not implemented by this planner.'}
    (folder/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_pins'},indent=2))

if __name__=='__main__':main()
