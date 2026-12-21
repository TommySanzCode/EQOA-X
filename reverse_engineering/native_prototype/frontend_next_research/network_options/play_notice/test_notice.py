"""Compare native single-button notice to relocated original MIPS words.

The renderer/font counter and parent message target are explicit API fixtures.
Original copy/concat/T instructions execute; no UI success is inferred from
matching the call trace, and no network/PS2/emulator service is executed.
"""
from pathlib import Path
import hashlib,itertools,json,os,struct,subprocess
from pin_source import main as pin
HERE=Path(__file__).resolve().parent;M32=(1<<32)-1;M64=(1<<64)-1
def signed(v,n):v&=(1<<n)-1;return v-(1<<n)if v>>(n-1)else v
class Machine:
    def __init__(self,case):
        self.case=case;self.code={};self.r=[0]*32;self.mem={};self.visited=set();self.steps=0;self.trace=[];self.lo=0
        for a in (0x40eb88,0x40edf0,0x40ef48,0x40f100,0x40f1f0,0x809470,0x809668,0x809710,0x809790,0x809798,0x8c5628):
            b=(HERE/'source'/f'{a:08x}.analysis.bin').read_bytes();self.code.update(zip(range(a,a+len(b),4),struct.unpack('<%dI'%(len(b)//4),b)))
        self.base=0x100000;self.r[4]=self.base;self.r[29]=0x300000;self.r[31]=0xffff0000
        self.saved={i:0xabcdef000000000000000000+i for i in list(range(16,24))+[30]}
        for i,v in self.saved.items():self.r[i]=v
        for i in range(0x500):self.mem[self.base+i]=0xa5
        for off,val in [(0x1c,1),(0x3c,case[2]),(0x3ec,320),(0x3f0,246),(0x3f4,case[2]),(0x3f8,case[1]+3),(0x3fc,0),(0x3e8,case[4])]:self.write(self.base+off,val,4)
        self.write(self.base+0x1a8,ord('T'),2);self.write(self.base+0x1aa,0,2);self.write(self.base+0x1e8,ord('B'),2);self.write(self.base+0x1ea,0,2)
        self.write(0x8ffaf0,0x700000,4);self.write(0x700030,0,4)
        self.write(self.base+0x14,0x600000,4);self.write(0x600020,0x610000,4);self.write(0x610030,0,2);self.write(0x610034,0xdead0000,4)
        for a,n,start in [(0x500000,case[5],65),(0x510000,case[5]*3,97),(0x520000,case[5],65)]:
            for i in range(n):self.write(a+i*2,start+i%26,2)
            self.write(a+n*2,0,2)
        for a,b in [(0x4833c8,b'|q\0'),(0x4833d0,b'|w\0')]:
            for i,v in enumerate(b):self.write(a+i,v,1)
        self.write(0x530000,320,4);self.write(0x530004,246,4)
        op=case[0]
        if op==0:self.r[5:10]=[0x500000,0x510000,0,0x530000,case[2]]
        if op==1:self.r[5:9]=[0,0x127,0x600000,self.base]
        if op==2:self.r[5]=case[3]&M64
    def read(self,a,n):
        assert all(a+i in self.mem for i in range(n)),('read',hex(a),n)
        return sum(self.mem[a+i]<<(i*8)for i in range(n))
    def write(self,a,v,n):
        for i in range(n):self.mem[a+i]=(v>>(i*8))&255
    def text(self,a):
        result=[]
        while(v:=self.read(a,2)):result.append(f'{v:04x}');a+=2
        return ''.join(result)
    def field(self,o):return signed(self.read(self.base+o,4),32)
    def external(self,a):
        r=self.r;p,q,u,v,t0,t1,t2,t3=[x&M32 for x in r[4:12]]
        if a==0x8c4c00:
            assert p==self.base+0x28 and q==0x700000 and self.read(u,8)==0 and t2==0
            self.write(self.base+0x3c,t0,4);self.trace.append(f'init:{signed(self.read(v,4),32)},{signed(self.read(v+4,4),32)},{signed(t0,32)},{signed(t1,32)}')
        elif a==0x8c5ee8:
            assert p==self.base+0x28;self.trace.append(f'count:{self.text(q)}:{signed(u,32)}');r[2]=self.case[1]
        elif a==0x8c6e40:assert p==self.base+0x28;self.trace.append(f'close:{q}')
        elif a==0x8c6da8:assert p==self.base+0x28;self.trace.append(f'open:{q}')
        elif a==0x8c4e78:self.trace.append('title:'+self.text(q))
        elif a==0x8c3bc8:self.trace.append('begin')
        elif a==0x8c3be8:self.trace.append('end')
        elif a==0x8c4f38:self.trace.append('window')
        elif a==0x8c5ec0:self.trace.append(f'text:{self.text(q)}:'+','.join(str(signed(x,32))for x in(u,v,t0,t1,t2,t3)))
        elif a==0x8c0408:assert q==0x312 and u==0;r[2]=0x520000
        elif a==0x8c6d10:self.trace.append('pulse:'+str(self.field(0x3e8)))
        elif a==0x8c42f0:self.trace.append('sound:'+str(q))
        elif a==0xdead0000:
            assert p==0x600000 and q==self.base and t0==0
            self.trace.append(f'parent:{u},{signed(v,32)},{self.field(0x1c)}')
        elif a==0x809378: # strlen16; fixed bounded UTF16 inputs.
            r[2]=len(self.text(p))//4
        elif a==0x809590: # char8to16 ASCII-only fixture used for fixed |q prefix.
            assert 0<p<128;r[2]=p
        else:raise AssertionError(('external',hex(a)))
    def instruction(self,pc,delay=False):
        w=self.code[pc];self.steps+=1;assert self.steps<20000;self.visited.add(pc)
        op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;rd=(w>>11)&31;sa=(w>>6)&31;fn=w&63;imm=signed(w,16)
        r=self.r;address=(r[rs]+imm)&M32;branch=None
        if op==9:r[rt]=signed(r[rs]+imm,32)&M64
        elif op==15:r[rt]=signed((w&65535)<<16,32)&M64
        elif op in(32,33,35):r[rt]=signed(self.read(address,{32:1,33:2,35:4}[op]),{32:8,33:16,35:32}[op])&M64
        elif op in(36,37,30,55):r[rt]=self.read(address,{36:1,37:2,30:16,55:8}[op])
        elif op in(41,43,31,63):self.write(address,r[rt],{41:2,43:4,31:16,63:8}[op])
        elif op==10:r[rt]=int(signed(r[rs],64)<imm)
        elif op==11:r[rt]=int((r[rs]&M64)<(imm&M64))
        elif op==12:r[rt]=r[rs]&(w&65535)
        elif op==14:r[rt]=(r[rs]^(w&65535))&M64
        elif op==0:
            if fn==0:r[rd]=signed(r[rt]<<sa,32)&M64
            elif fn==2:r[rd]=signed((r[rt]&M32)>>sa,32)&M64
            elif fn==3:r[rd]=signed(r[rt],32)>>sa&M64
            elif fn==33:r[rd]=signed(r[rs]+r[rt],32)&M64
            elif fn==35:r[rd]=signed(r[rs]-r[rt],32)&M64
            elif fn==45:r[rd]=(r[rs]+r[rt])&M64
            elif fn==37:r[rd]=(r[rs]|r[rt])&M64
            elif fn==42:r[rd]=int(signed(r[rs],64)<signed(r[rt],64))
            elif fn==43:r[rd]=int((r[rs]&M64)<(r[rt]&M64))
            elif fn==10:
                if r[rt]&M64==0:r[rd]=r[rs]
            elif fn==26:
                x,y=signed(r[rs],32),signed(r[rt],32);assert y!=0;self.lo=signed(abs(x)//abs(y)*(-1 if(x<0)!=(y<0)else 1),32)&M64
            elif fn==18:r[rd]=self.lo
            elif fn==8:branch=r[rs]&M32
            elif fn==9:
                target=r[rs]&M32;r[rd]=pc+8;self.instruction(pc+4,True);self.external(target);r[0]=0;return pc+8
            else:raise AssertionError((hex(pc),hex(w)))
        elif op in(4,5,6,7,20,21):
            a,b=r[rs]&M64,r[rt]&M64;cond={4:a==b,5:a!=b,6:signed(a,64)<=0,7:signed(a,64)>0,20:a==b,21:a!=b}[op]
            if not cond and op in(20,21):r[0]=0;return pc+8
            branch=pc+4+4*imm if cond else pc+8
        elif op==1:
            assert rt in(0,1);cond=signed(r[rs],64)<0 if rt==0 else signed(r[rs],64)>=0;branch=pc+4+4*imm if cond else pc+8
        elif op==3:
            assert not delay;target=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2);r[31]=pc+8;self.instruction(pc+4,True)
            if target in self.code:return target
            self.external(target);r[0]=0;return pc+8
        else:raise AssertionError((hex(pc),hex(w)))
        r[0]=0
        if branch is not None:assert not delay;self.instruction(pc+4,True);return branch
        return pc+4
    def run(self):
        pc=(0x40f100,0x40ef48,0x40edf0,0x40eb88)[self.case[0]]
        while pc!=0xffff0000:pc=self.instruction(pc)
        assert self.r[29]==0x300000 and all(self.r[i]==v for i,v in self.saved.items())
        self.trace.append(f'final:1,{self.field(0x1c)},{self.field(0x3e8)},{self.field(0x3f8)},0')
        raw=[''.join(f'{self.read(self.base+off+i*2,2):04x}'for i in range(n))for off,n in[(0x1a8,32),(0x1e8,256),(0x400,64)]]
        return ';'.join(self.trace)+'|'+'|'.join(raw)
def main():
    pin();out=HERE/'tests';out.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'notice.cpp'),str(HERE/'notice_driver.cpp'),'-o',str(out/'notice_driver.exe')]
    build=subprocess.run(cmd,env=env,text=True,capture_output=True);(out/'compile.log').write_text(build.stdout+build.stderr);build.check_returncode()
    cases=[(0,l,w,0,1,n)for l,w,n in itertools.product((0,1,2,5,256),(81,399,400,500),(0,1,31,32,85,86,255,300))]
    cases +=[(1,l,w,0,s,1)for l,w,s in itertools.product((0,1,2,5,256),(81,400,500),(-1,0,1))]
    cases +=[(2,2,400,k,s,1)for k,s in itertools.product(list(range(256))+[-2147483648,-1,256,2147483647],[-2147483648,-2,-1,0,1,2,2147483647])]
    cases +=[(3,l,w,0,0,n)for l,w,n in itertools.product((0,1,2,5,256),(81,399,400,500),(0,1,2,60,61,62,63,64,80))]
    run=subprocess.run([str(out/'notice_driver.exe')],input=''.join(' '.join(map(str,c))+'\n'for c in cases),env=env,text=True,capture_output=True,check=True)
    actual=run.stdout.splitlines();assert len(actual)==len(cases);visited=set();steps=0
    for case,line in zip(cases,actual):
        cpu=Machine(case);expected=cpu.run();assert line==expected,(case,line[:500],expected[:500]);visited|=cpu.visited;steps+=cpu.steps
    cmd[-3:]=[str(HERE/'notice_boundaries.cpp'),'-o',str(out/'notice_boundaries.exe')]
    subprocess.run(cmd,env=env,check=True,capture_output=True)
    boundary=json.loads(subprocess.check_output([str(out/'notice_boundaries.exe')],env=env,text=True))
    pins={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [HERE/'notice.hpp',HERE/'notice.cpp',HERE/'notice_driver.cpp',HERE/'notice_boundaries.cpp',HERE/'source_evidence.json',HERE/'source_ranges.json',HERE/'pin_source.py',Path(__file__)]}
    report=dict(status='passed',cases=len(cases),original_instructions=steps,visited_words=len(visited),differences=0,source_pins=pins,**boundary,
                scope='Mode0 configure/focus/input/draw and original UTF16 copy/concat/T; exact ordered calls and buffer tails. Font measurement, renderer, word retrieval, ASCII conversion and parent target are fixtures; no PS2/Xbox/network execution.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
