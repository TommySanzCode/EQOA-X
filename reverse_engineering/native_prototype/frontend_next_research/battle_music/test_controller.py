"""Compiled pure controller versus original selected integer/FPU instructions.

Binary32 host arithmetic is deliberately scoped: this is not a full EE FPU,
RPC scheduler, stream decoder, sound hardware or PS2-equivalence test.
"""
import hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];SOURCE=HERE/'source'
sys.path.insert(0,str(ROOT/'native_prototype/frontend_iteration6/tests'))
from test_timer_contract import Machine,MASK,signed
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bits(f):return struct.unpack('<I',struct.pack('<f',f))[0]
def f32(f):return struct.unpack('<f',struct.pack('<f',f))[0]
def flt(n):return struct.unpack('<f',struct.pack('<I',n&0xffffffff))[0]
class VM(Machine):
    def __init__(self,address,program):
        super().__init__(address,b'');self.words=program;self.f=[0]*32;self.condition=False
    def string(self,a):
        result=bytearray()
        while self.load(a,1):result.append(self.load(a,1));a+=1;assert len(result)<256
        return result.decode()
    def text(self,a,s):
        for i,n in enumerate(s.encode()+b'\0'):self.store(a+i,1,n)
    def plain(self,w):
        op,rs,rt,rd,sa,fn=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>6)&31,w&63
        a=(self.r[rs]+signed(w&65535,16))&MASK
        if op==0 and fn in(2,3,0x21,0x23,0x25,0x2a,0x2b):
            self.steps+=1
            if fn==2:v=(self.r[rt]&0xffffffff)>>sa
            elif fn==3:v=signed(self.r[rt],32)>>sa
            elif fn==0x21:v=signed(self.r[rs]+self.r[rt],32)
            elif fn==0x23:v=signed(self.r[rs]-self.r[rt],32)
            elif fn==0x25:v=self.r[rs]|self.r[rt]
            elif fn==0x2a:v=int(signed(self.r[rs],64)<signed(self.r[rt],64))
            else:v=int(self.r[rs]<self.r[rt])
            self.r[rd]=v&MASK
        elif op==0 and fn in(0x38,0x3c):self.steps+=1;self.r[rd]=(self.r[rt]<<(sa+(32 if fn==0x3c else 0)))&MASK
        elif op==0 and fn in(0x0a,0x0b):
            self.steps+=1
            if (self.r[rt]==0)==(fn==0x0a):self.r[rd]=self.r[rs]
        elif op in(0x20,0x24):self.steps+=1;self.r[rt]=(signed(self.load(a,1),8)if op==0x20 else self.load(a,1))&MASK
        elif op==0x28:self.steps+=1;self.store(a,1,self.r[rt])
        elif op==0x27:self.steps+=1;self.r[rt]=self.load(a,4)
        elif op==0x0a:self.steps+=1;self.r[rt]=int(signed(self.r[rs],64)<signed(w&65535,16))
        elif op==0x0b:self.steps+=1;self.r[rt]=int(self.r[rs]<(signed(w&65535,16)&MASK))
        elif op==0x31:self.steps+=1;self.f[rt]=self.load(a,4)
        elif op==0x39:self.steps+=1;self.store(a,4,self.f[rt])
        elif op==0x11:
            self.steps+=1
            if rs==4:self.f[rd]=self.r[rt]&0xffffffff
            elif rs==0:self.r[rt]=signed(self.f[rd],32)&MASK
            elif rs==16 and fn in(0,1,2):
                x,y=flt(self.f[rd]),flt(self.f[rt]);self.f[sa]=bits(f32(x+y if fn==0 else x-y if fn==1 else x*y))
            elif rs==16 and fn==0x36:self.condition=flt(self.f[rd])<=flt(self.f[rt])
            elif rs==16 and fn==0x24:self.f[sa]=int(flt(self.f[rd]))&0xffffffff
            else:raise AssertionError(('cop1',hex(w)))
        else:super().plain(w)
        self.r[0]=0
    def run(self):
        pc=self.base
        while pc in self.words:
            assert self.steps<3000,hex(pc)
            w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31
            if op in(4,5,0x14,0x15,1,6,7)or(op==0x11 and rs==8):
                self.steps+=1
                if op in(4,0x14):take=self.r[rs]==self.r[rt]
                elif op in(5,0x15):take=self.r[rs]!=self.r[rt]
                elif op==1:assert rt in(0,1);take=(signed(self.r[rs],64)<0)==(rt==0)
                elif op==6:take=signed(self.r[rs],64)<=0
                elif op==7:take=signed(self.r[rs],64)>0
                else:assert rt in(0,1);take=self.condition==(rt==1)
                if take or op not in(0x14,0x15):self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op in(2,3):
                self.steps+=1;target=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
                if op==3:self.r[31]=pc+8
                self.plain(self.words[pc+4])
                if target in self.words:pc=target
                else:self.api(target);pc+=8
            elif op==0 and(w&63)==8:
                self.steps+=1;target=self.r[rs];self.plain(self.words[pc+4]);pc=target
            else:self.plain(w);pc+=4
        return pc

BASE=0x50000;SCENE=0x70000;BATTLE=0x80000
def setup_vm(address,program,cur,selected,r0,r1,direction,fade=0,gain=0x3f800000,cls=0x3f800000,spu=0x10000):
    m=VM(address,program);m.r[4]=BASE;m.events=[];m.random_calls=0;m.random_value=0;m.flags=0x300
    for off,text in[(0xd6c,r0),(0xe6c,r1),(0xf6c,cur),(0x106c,selected)]:m.text(BASE+off,text)
    for off,value in[(0x116c,direction),(0x1170,fade),(0x1174,gain),(0xd64,cls),(0x1178,spu)]:m.store(BASE+off,4,value)
    def api(target):
        if target==0x133304:m.text(m.r[4],m.string(m.r[5]));m.r[2]=m.r[4]
        elif target==0x1331c0:m.r[2]=(0 if m.string(m.r[4])==m.string(m.r[5])else 1)
        elif target==0x8b9490:
            command,count=m.r[4],m.r[5];parameter=m.load(0x90fa68 if command==13 else 0x90fa48,4)if count else 0
            name=m.string(0x90fa48)if command==13 else '-';m.events.append([0,command,count,parameter,name]);m.r[2]=0
        elif target==0x8b9420:assert m.r[4]in(0,1);m.events.append([1,0,0,m.r[4],'-']);m.r[2]=0
        elif target in(0x8b9008,0x8b8820):m.r[2]=0 # No pending ADPCM transfers or active playback objects in this bounded fixture.
        elif target==0x8be578:m.r[2]=m.flags
        elif target==0x131ef8:m.random_calls+=1;m.r[2]=m.random_value
        elif target==0x132be0:m.text(m.r[4],'bgm\\battle%02d.bgm'%signed(m.r[6],32));m.r[2]=18
        else:raise AssertionError(('api',hex(target)))
    m.api=api;return m
def token(s):return s or '-'
def stream_original(program,c):
    status,direction,f,g,cls,spu,cur,selected,r0,r1=c
    m=setup_vm(0x8b6d48,program,cur,selected,r0,r1,direction,f,g,cls,spu)
    m.store(0x90f858,4,status);m.run()
    # Actual Process status dispatch and its StreamBgm call execute. These final
    # general sound status/RPC operations belong to the later owner, not this core.
    assert m.events[-2:]==[[0,3,0,0,'-'],[1,0,0,1,'-']];m.events=m.events[:-2]
    result=[signed(m.load(BASE+0x116c,4),32),m.load(BASE+0x1170,4),token(m.string(BASE+0xf6c)),token(m.string(BASE+0x106c)),token(m.string(BASE+0xd6c)),token(m.string(BASE+0xe6c)),len(m.events)]
    return 'S '+' '.join(map(str,result+sum(m.events,[]))),m.steps
def battle_original(program,c):
    operation,scene,device,track,mode,index,flags,rnd,direction,cur,r0,r1=c
    address=[0x8ba9f0,0x8bad00,0x8bad90,0x8bab58,0x8baf18][operation]
    m=setup_vm(address,program,cur,'',r0,r1,direction);m.r[4]=BATTLE;m.r[5]=index&MASK;m.flags=flags;m.random_value=rnd
    m.store(BATTLE,4,SCENE if scene else 0);m.store(SCENE+0x4ba4,4,BASE if device else 0)
    m.store(BATTLE+4,4,track);m.store(BATTLE+8,4,mode);m.run()
    result=[signed(m.load(BATTLE+4,4),32),signed(m.load(BATTLE+8,4),32),m.random_calls,signed(m.load(BASE+0x116c,4),32),token(m.string(BASE+0xd6c)),token(m.string(BASE+0xe6c))]
    return 'B '+' '.join(map(str,result)),m.steps
def main():
    evidence=json.loads((SOURCE/'evidence.json').read_text());program={}
    for f in evidence['functions']:
        if f['module']!='SUPPORT':continue
        p=SOURCE/(f['stem']+'.analysis.bin');assert sha(p)==f['analysis_sha256']
        if int(f['address'],16)in(0x8b9420,0x8b9490):continue # Actual queue boundary is observed; no fake IOP acknowledgement.
        raw=p.read_bytes();a=int(f['address'],16);program.update(zip(range(a,a+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
    preserved={str(p):sha(p)for p in (ROOT/'native_prototype/frontend_iteration6/native').rglob('*')if p.is_file()}
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    out=HERE/'host';out.mkdir(exist_ok=True)
    r=subprocess.run([str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',str(HERE/'controller_test.cpp'),'-o',str(out/'test.exe')],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/'compile.log').write_text(r.stdout);r.check_returncode()
    inputs=[];expected=[];steps=0;rng=random.Random(0x8b7388)
    names=['','bgm\\battle01.bgm','bgm\\battle02.bgm']
    stream=[]
    for status,direction,fade,cur,r0,r1 in itertools.product((0,1),(-1,0,1,2),(0,.05,.1,.5,.95,1),names,names,names):
        stream.append((status,direction,bits(fade),bits(.625),bits(.375),0x123000,cur,'old',r0,r1))
    for _ in range(1500):
        stream.append((rng.choice((0,1,0xffffffff)),rng.choice((-1,0,1,7)),bits(rng.random()),bits(rng.random()),bits(rng.random()),rng.randrange(0x1c0000),*[rng.choice(names)for i in range(4)]))
    for c in stream:
        answer,n=stream_original(program,c);steps+=n;expected.append(answer);inputs.append('S '+' '.join(str(v)if not isinstance(v,str)else token(v)for v in c))
    battle=[]
    for operation,scene,device,track,mode,index in itertools.product(range(5),(0,1),(0,1),(0,1,8),(0,3),( -1,0,1,8,9)):
        battle.append((operation,scene,device,track,mode,index,0x300,rng.randrange(0x80000000),-1,'bgm\\battle01.bgm','bgm\\battle01.bgm','bgm\\theme.bgm'))
    for c in battle:
        answer,n=battle_original(program,c);steps+=n;expected.append(answer);inputs.append('B '+' '.join(str(v)if not isinstance(v,str)else token(v)for v in c))
    r=subprocess.run([str(out/'test.exe')],input='\n'.join(inputs+['T'])+'\n',env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
    (out/'run.log').write_text(r.stdout);r.check_returncode();actual=r.stdout.splitlines();assert len(actual)==len(expected)+1
    for i,(a,b)in enumerate(zip(actual,expected)):assert a==b,(i,inputs[i],a,b)
    assert actual[-1].startswith('T ');assert all(sha(Path(p))==digest for p,digest in preserved.items())
    result=dict(status='passed',stream_cases=len(stream),battle_cases=len(battle),checks=int(actual[-1][2:]),interpreted_instructions=steps,mismatches=0,
                frt6_native_files_preserved=len(preserved),inputs={p.name:sha(p)for p in (HERE/'controller.hpp',HERE/'controller_test.cpp',HERE/'test_controller.py',SOURCE/'evidence.json')},
                scope='Pure control compared to original instruction slices, actual command transport/IOP/PCM/PS2/Xbox execution absent.')
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
