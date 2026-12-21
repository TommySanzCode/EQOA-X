"""Compare repeated Init/SetTitle/RowCenter to original support instructions."""
from pathlib import Path
import hashlib,itertools,json,os,struct,subprocess
from test_notice import Machine,M32,M64,signed
from pin_layout import main as pin_layout
HERE=Path(__file__).resolve().parent
class WindowMachine(Machine):
    def __init__(self,case):
        super().__init__((1,0,0,0,0,1));self.layout=case;self.window=0x100028;self.total=0
        self.code={}
        for a in(0x8c4c00,0x8c4e78,0x8c4d90):
            b=(HERE/'source'/f'{a:08x}.analysis.bin').read_bytes();self.code.update(zip(range(a,a+len(b),4),struct.unpack('<%dI'%(len(b)//4),b)))
        self.write(self.window+0x30,0,1);self.write(self.window+0x28,0x3e800000,4);self.write(self.window+0x2c,0xbf800000,4)
        self.write(0x700048,0x701000,4);self.write(0x700050,0x702000,4)
        self.write(0x540000,0,8);self.write(0x540010,case[0],4);self.write(0x540014,case[1],4)
        self.write(0x550000,ord('T'),2);self.write(0x550002,0,2);self.write(0x550010,0,2)
    def external(self,a):
        p,q,u=[v&M32 for v in self.r[4:7]]
        if a==0x8be918:assert p==0x700038 and q==0x701000 and u==0x702000;self.r[2]=self.layout[4]
        elif a==0x8c79f0:assert p==self.window # Colors do not change geometry/title/opacity.
        elif a==0x8095c8:
            assert p==self.window+0x30 and q==256 and u in(0x550000,0x550010)
            self.write(p,self.read(u,2),1);self.write(p+1,0,1)
        else:raise AssertionError(('external',hex(a)))
    def instruction(self,pc,delay=False):
        w=self.code[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;rd=(w>>11)&31
        if op==0 and w&63 in(11,24):
            self.steps+=1;self.visited.add(pc)
            if w&63==11:
                if self.r[rt]&M64:self.r[rd]=self.r[rs]
            else:self.r[rd]=signed(signed(self.r[rs],32)*signed(self.r[rt],32),32)&M64
            self.r[0]=0;return pc+4
        return super().instruction(pc,delay)
    def call(self,a,args):
        self.r[4:4+len(args)]=args;self.r[31]=0xffff0000;self.steps=0;pc=a
        while pc!=0xffff0000:pc=self.instruction(pc)
        self.total+=self.steps;assert self.r[29]==0x300000 and all(self.r[i]==v for i,v in self.saved.items())
        assert self.read(self.window+0x28,4)==0x3e800000 and self.read(self.window+0x2c,4)==0xbf800000
    def run_layout(self):
        x,y,width,rows,font,row,sequence=self.layout;records=[]
        for op in sequence:
            if op=='I':self.call(0x8c4c00,[self.window,0x700000,0x540000,0x540010,width,rows,0])
            else:self.call(0x8c4e78,[self.window,0x550000 if op=='T'else 0x550010])
            self.call(0x8c4d90,[0x560000,self.window,row])
            values=[signed(self.read(self.window+off,4),32)for off in(0xc,0x10,0x14,0x20,0x1c,0x18)]
            xx,yy,ww,rr,margin,height=values
            values+=[int(self.read(self.window+0x30,1)!=0),xx-(ww>>1),yy-(height>>1),signed(self.read(0x560004,4),32)]
            assert signed(self.read(0x560000,4),32)==xx-8
            records.append(','.join(map(str,values))+';')
        return ''.join(records)
def main():
    pin_layout();out=HERE/'tests';out.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'window_driver.cpp'),'-o',str(out/'window_driver.exe')],env=env,capture_output=True,check=True)
    cases=[(x,y,w,r,f,row,s)for(x,y),w,r,f,row,s in itertools.product([(320,246),(-11,-7)],(399,400),(0,1,5,7,256),(4,21,22),(-1,0,1,4),('I','IT','ITT','ITE','IE','IEE','ITI','ITIT','IETIET'))]
    run=subprocess.run([str(out/'window_driver.exe')],env=env,text=True,capture_output=True,check=True,input=''.join(' '.join(map(str,c))+'\n'for c in cases))
    lines=run.stdout.splitlines();assert len(lines)==len(cases);steps=0;visited=set()
    for case,line in zip(cases,lines):
        cpu=WindowMachine(case);expected=cpu.run_layout();assert line==expected,(case,line,expected);steps+=cpu.total;visited|=cpu.visited
    pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in[Path(__file__),HERE/'window_model.hpp',HERE/'window_driver.cpp',HERE/'layout_source_evidence.json',HERE/'test_notice.py']}
    report=dict(status='passed',cases=len(cases),original_instructions=steps,visited_words=len(visited),differences=0,source_pins=pins,
                scope='Exact Init/SetTitle(nonnull empty or nonempty)/RowCenter sequence geometry and preserved opacity. Fontheight, color initialization and title copy are bounded external fixtures; no renderer or null-pointer string-copy success claimed.')
    (out/'window_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
