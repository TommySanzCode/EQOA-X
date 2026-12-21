"""Compare compiled command sink against selected original R5900 instructions.

Actual progress, RowCenter, frame/edge decomposition and FillRectangle functions
execute in this bounded interpreter. Font/material/texture/blit APIs are observed
or supplied from the pinned original records. Floating point is host binary32,
not a full EE FPU, VU, GS or PS2 execution environment.
"""
from pathlib import Path
import hashlib,itertools,json,math,os,random,struct,subprocess,sys
from test_timer_contract import Machine,MASK,signed
HERE=Path(__file__).resolve().parent;PROJECT=HERE.parent;SOURCE=HERE/'progress_source'
FRT5=PROJECT.parent/'frontend_iteration5'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bits(f):return struct.unpack('<I',struct.pack('<f',f))[0]
def flt(i):return struct.unpack('<f',struct.pack('<I',i&0xffffffff))[0]
def f32(f):return flt(bits(f))
class ProgressMachine(Machine):
    def __init__(self,program,records,height):
        super().__init__(0x8c66a0,program[0x8c66a0]);self.f=[0]*32
        self.program=program;self.records=records;self.height=height;self.commands=[];self.fan=[];self.color=[]
        self.api=self.call
    def plain(self,w):
        op,rs,rt,rd,sa,fn=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>6)&31,w&63
        a=(self.r[rs]+signed(w&65535,16))&MASK
        if op==0 and fn in(3,0x21,0x23,0x2b,0x3c,0x3e,0x3f):
            self.steps+=1
            if fn==3:v=signed(self.r[rt],32)>>sa
            elif fn==0x21:v=signed(self.r[rs]+self.r[rt],32)
            elif fn==0x23:v=signed(self.r[rs]-self.r[rt],32)
            elif fn==0x2b:v=int(self.r[rs]<self.r[rt])
            elif fn==0x3c:v=self.r[rt]<<(sa+32)
            elif fn==0x3e:v=self.r[rt]>>(sa+32)
            else:v=signed(self.r[rt],64)>>(sa+32)
            self.r[rd]=v&MASK
        elif (op==0 and fn==0x18)or(op==0x1c and fn==2):
            self.steps+=1;self.r[rd]=signed(signed(self.r[rs],32)*signed(self.r[rt],32),32)&MASK
        elif op in(0x1a,0x1b,0x2c,0x2d):
            self.steps+=1;shift=a&7;address=a-shift;value=self.load(address,8)
            if op==0x1a:self.r[rt]=((value<<((7-shift)*8))|(self.r[rt]&(MASK>>((shift+1)*8))))&MASK
            elif op==0x1b:self.r[rt]=((value>>(shift*8))|(self.r[rt]&(MASK<<((8-shift)*8))))&MASK
            elif op==0x2c:self.store(address,8,(value&(MASK<<((shift+1)*8)))|(self.r[rt]>>((7-shift)*8)))
            else:self.store(address,8,(value&(MASK>>((8-shift)*8)))|(self.r[rt]<<(shift*8)))
        elif op==0x31:self.steps+=1;self.f[rt]=self.load(a,4)
        elif op==0x39:self.steps+=1;self.store(a,4,self.f[rt])
        elif op==0x11:
            self.steps+=1
            if rs==4:self.f[rd]=self.r[rt]&0xffffffff
            elif rs==0:self.r[rt]=signed(self.f[rd],32)&MASK
            elif rs==16 and fn==6:self.f[sa]=self.f[rd]
            elif rs==16 and fn==2:self.f[sa]=bits(f32(flt(self.f[rd])*flt(self.f[rt])))
            elif rs==16 and fn==36:self.f[sa]=int(flt(self.f[rd]))&0xffffffff
            elif rs==20 and fn==32:self.f[sa]=bits(signed(self.f[rd],32))
            else:raise AssertionError(('cop1',hex(w)))
        else:super().plain(w)
        self.r[0]=0
    def run(self):
        pc=self.base
        while pc in self.words:
            assert self.steps<20000
            w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31
            if op in(1,4,5,6,7,0x14,0x15):
                self.steps+=1;value=signed(self.r[rs],64)
                if op in(4,0x14):take=self.r[rs]==self.r[rt]
                elif op in(5,0x15):take=self.r[rs]!=self.r[rt]
                elif op==6:take=value<=0
                elif op==7:take=value>0
                else:
                    assert rt in(0,1);take=value<0 if rt==0 else value>=0
                if take or op<0x14:self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op==3:
                self.steps+=1;target=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
                self.r[31]=pc+8;self.plain(self.words[pc+4]);self.call(target);pc+=8
            elif op==0 and(w&63)==8:
                self.steps+=1;target=self.r[rs];self.plain(self.words[pc+4]);pc=target
            else:self.plain(w);pc+=4
        return pc
    def nested(self,target):
        oldbase,oldwords,oldra=self.base,self.words,self.r[31]
        self.base=target;raw=self.program[target];self.words=dict(zip(range(target,target+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
        self.r[31]=0xfffffffc;self.run();self.base,self.words,self.r[31]=oldbase,oldwords,oldra
    def ints(self,address,count):return [signed(self.load(address+4*i,4),32)for i in range(count)]
    def call(self,target):
        if target in(0x8c4d90,0x8c2848,0x8c3598,0x8c3768,0x8c0f98):self.nested(target);return
        if target==0x8be918:self.r[2]=self.height;return
        if target==0x130b70:
            for i in range(self.r[6]):self.store(self.r[4]+i,1,self.r[5])
            return
        if target==0x8c4b48:
            id=self.r[4];assert id in self.records
            address=0x909df8+id*36;record=self.records[id]
            for i,value in enumerate(record):self.store(address+4*i,4,bits(value)if i==7 else value)
            self.r[2]=address;return
        if target in(0x8c1858,0x8c1618,0x8c1728):
            id=self.r[5];record=self.records[id];x,y=self.ints(self.r[6],2);sw,sh=record[4:6]
            if target==0x8c1618:dw,dh=sw,sh;blend=self.r[7];flags=self.r[8];scaled=0
            else:
                dw,dh=self.ints(self.r[7],2);blend=self.r[8]
                if target==0x8c1858:flags=0;scaled=1
                else:sw,sh=dw,dh;flags=self.r[9];scaled=0
            self.commands.append([0,id,x,y,sw,sh,dw,dh,flags,blend,self.f[12],scaled]);self.r[2]=0;return
        if target==0x8202b8:self.solid_material=True;return
        if target==0x81e8e8:self.fan=[];return
        if target==0x81f4f0:self.color=[self.load(self.r[5]+i*4,4)for i in range(4)];return
        if target==0x81f178:self.fan+=self.ints(self.r[5],2);return
        if target==0x81e968:
            assert self.solid_material and len(self.fan)==8 and len(self.color)==4
            self.commands.append([1]+self.fan+self.color+[0,1]);return
        raise AssertionError(('api',hex(target),[hex(x)for x in self.r[4:10]]))

def original(program,records,c):
    cx,cy,ww,wh,top,fh,alpha,x,row,width,progress,missing=c;assert not missing
    m=ProgressMachine(program,records,fh);m.r[4]=0x50000;m.r[5]=x&MASK;m.r[6]=row&MASK;m.r[7]=width&MASK;m.f[12]=progress
    for off,value in [(0,0x60000),(0xc,cx),(0x10,cy),(0x14,ww),(0x18,wh),(0x1c,top),(0x28,alpha)]:m.store(0x50000+off,4,value)
    m.store(0x60048,4,0x70000);m.run()
    return [0,len(m.commands)]+sum(m.commands,[]),m.steps

def main():
    subprocess.run([sys.executable,str(SOURCE/'recover_progress.py')],check=True,stdout=subprocess.DEVNULL)
    evidence=json.loads((SOURCE/'source_evidence.json').read_text());program={}
    for r in evidence['functions']:
        a=int(r['address'],16);p=SOURCE/f'{a:08x}.analysis_mips.bin'
        assert sha(p)==r['analysis_sha256']
        assert sha(SOURCE/f'{a:08x}.original_mips.bin')==r['original_sha256']
        assert sha(SOURCE/f'{a:08x}.c')==r['pseudocode_sha256']
        program[a]=p.read_bytes()
    records={r['id']:r['record']for r in evidence['ui_records']}
    inputs=[PROJECT/'native/startup_progress.hpp',PROJECT/'native/startup_progress.cpp',
        PROJECT/'native/ui_geometry.hpp',PROJECT/'native/ui_geometry.cpp',
        PROJECT/'assets/assets.hpp',PROJECT/'assets/assets.cpp',Path(__file__),
        HERE/'startup_progress_bridge.cpp',HERE/'test_timer_contract.py',SOURCE/'recover_progress.py',SOURCE/'source_evidence.json']
    sleigh=PROJECT.parents[1]/'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Extensions/ghidra-emotionengine-reloaded/data/languages'
    inputs += [sleigh/p for p in ['cop1.sinc','eecore.sinc','mips.sinc']]
    before={str(p):sha(p)for p in inputs}
    legacy={str(p):sha(p)for p in [FRT5/'native/ui_geometry.cpp',FRT5/'native/ui_geometry.hpp',FRT5/'assets/assets.cpp',FRT5/'assets/assets.hpp']}
    for suffix in ['native/ui_geometry.cpp','native/ui_geometry.hpp','assets/assets.cpp','assets/assets.hpp']:
        assert sha(PROJECT/suffix)==sha(FRT5/suffix),('Unexpected change to copied dependency',suffix)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');out=HERE/'startup_progress_host';out.mkdir(exist_ok=True)
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','');exe=out/'test.exe'
    subprocess.run([str(compiler),'-std=c++17','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror',
        str(HERE/'startup_progress_bridge.cpp'),str(PROJECT/'native/startup_progress.cpp'),
        str(PROJECT/'native/ui_geometry.cpp'),str(PROJECT/'assets/assets.cpp'),'-o',str(exe)],env=env,check=True)
    commands=[];expected=[];labels=[];steps=0;cases=[]
    for id,r in records.items():
        commands.append('A '+str(id));expected.append(r[:7]+[bits(r[7]),r[8],1]);labels.append(('atlas',id))
    # Odd centers/sizes, cropped/offscreen positions, original startup width,
    # small fonts, zero/negative/overfilled progress and opacity independence.
    for fh,wh,ww,alpha,progress in itertools.product([5,8,9,21,35],[1,155],[1,550,551],[0,.5,1],[-.25,0,.25,1,1.25]):
        cases.append((320,236,ww,wh,18,fh,bits(alpha),40,6,470,bits(progress),0))
    rng=random.Random(0x8c66a0)
    for _ in range(1200):
        cases.append((rng.randint(-800,800),rng.randint(-600,600),rng.randint(1,1000),rng.randint(1,800),
            rng.randint(-30,30),rng.randint(5,60),bits(rng.random()),rng.randint(-100,100),rng.randint(-10,15),
            rng.randint(1,1500),bits(rng.uniform(-1.5,2)),0))
    for width in [1,3,470,471,10000001,16777217]:
        for value in [0,0x80000000,bits(.5)-1,bits(.5),bits(.5)+1,bits(-.5)-1,bits(-.5),bits(-.5)+1,bits(1)-1,bits(1)]:
            cases.append((320,236,550,155,18,21,bits(.3),40,6,width,value,0))
    for c in cases:
        original_result,n=original(program,records,c);steps+=n
        commands.append('D '+' '.join(map(str,c)));expected.append(original_result);labels.append(c)
    base=(320,236,550,155,18,21,bits(.5),40,6,470,bits(.25),0)
    invalid=[]
    def reject(index,value,result):
        c=list(base);c[index]=value;invalid.append((c,result))
    reject(11,1,1)
    for index in [2,3,9]:reject(index,0,2);reject(index,-1,2)
    reject(5,4,2)
    for value in [bits(-.1),bits(1.01),0x7fc00000,0x7f800000,0xff800000]:reject(6,value,2)
    for value in [0x7fc00000,0x7f800000,0xff800000,bits(1e30),bits(-1e30)]:reject(10,value,3)
    reject(0,2147483647,4);reject(0,-2147483648,4);reject(1,2147483647,4)
    reject(4,2147483647,4);reject(8,2147483647,4);reject(9,2147483647,4)
    for c,result in invalid:
        commands.append('D '+' '.join(map(str,c)));expected.append([result,0]);labels.append(('boundary',c))
    run=subprocess.run([str(exe)],input='\n'.join(commands)+'\n',text=True,capture_output=True,env=env,check=True)
    lines=run.stdout.splitlines();assert len(lines)==len(expected),(len(lines),len(expected))
    for i,(line,want)in enumerate(zip(lines,expected)):
        got=list(map(int,line.split()));assert got==want,dict(case=labels[i],actual=got,expected=want)
    assert all(sha(Path(p))==h for p,h in before.items()),'A pinned input changed during comparison'
    assert all(sha(Path(p))==h for p,h in legacy.items()),'FRT5 dependency modified'
    report=dict(comparative_draw_cases=len(cases),boundary_rejections=len(invalid),atlas_records=len(records),
        original_instructions_interpreted=steps,mismatches=0,source_words_verified=evidence['words_verified'],
        commands_observed=sum(e[1]for e in expected[len(records):len(records)+len(cases)]),
        source_functions_interpreted=['0x8c66a0','0x8c4d90','0x8c2848','0x8c3598','0x8c3768','0x8c0f98'],
        scope='Exact command comparison using selected original relocated R5900 instructions and host binary32, not a PS2 FPU/VU/GS or screen comparison. Texture and solid rasterization are downstream.',
        inputs=before,legacy_dependencies_unchanged=legacy,compiler=dict(path=str(compiler),sha256=sha(compiler)),binary_sha256=sha(exe))
    (HERE/'startup_progress_checks.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in ['inputs','legacy_dependencies_unchanged','compiler']}))
if __name__=='__main__':main()
