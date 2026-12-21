"""Compiled portable geometry versus the original cached-glyph instruction path."""
from pathlib import Path
import copy,hashlib,json,os,random,struct,subprocess
from original import HERE,FONT_DIR,Font,source,execute,bits,f32,flt
ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def matrix(sx=1.,sy=1.,xy=0.,yx=0.,x=0.,y=0.,z=0.,w=1.):return [sx,yx,0.,0.,xy,sy,0.,0.,0.,0.,1.,0.,x,y,z,w]
def fixture(g):return dict(cw=(g.width+9)&~7,ch=(g.height+5)&~3,tw=7,th=7,slot=0,override=0,extra=0.,glyph=matrix(y=25.),projection=matrix(x=1728.,y=1824.),position=[0.,0.,0.,0.],color=[1.,1.,1.,1.])
def command(raw,g,c):
    values=list(g.metrics)+[g.width,g.height,c['cw'],c['ch'],128,c['tw'],c['th'],c['slot']]
    values+=list(struct.unpack_from('<2I',raw,g.face+0x14))
    values += [bits(v)for key in('glyph','projection','position','color')for v in c[key]]
    return ' '.join(map(str,values+[c['override'],bits(c['extra'])]))
def main():
    frozen={str(p):sha(p)for p in FONT_DIR.rglob('*')if p.is_file()and '__pycache__'not in str(p)}
    out=HERE/'host';out.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    build=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off',str(HERE/'geometry_bridge.cpp'),'-o',str(out/'test.exe')],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/'compile.log').write_text(build.stdout);build.check_returncode()
    program,assembly=source();commands=[];expected=[];metadata=[];instructions=0;rng=random.Random(0x18b9b8);capacity_cases=0
    evidence=json.loads((FONT_DIR/'asset_evidence.json').read_text())['assets']
    cases=[]
    for name in('JAPANESE.PF','EUROPEAN.PF'):
        path=FONT_DIR/'assets'/name;assert sha(path)==next(a['sha256']for a in evidence if a['disc_path'].endswith(name))
        raw=path.read_bytes();font=Font(raw)
        for code in list(range(32,127))+[0xa1,0x3042,0x65e5,0xd818]:
            g=font.lookup(code)
            if not g:continue
            # Actual initializer operands, with callback1 and a host IEEE
            # conversion of its double multiply. Software-FP helpers themselves
            # remain outside this geometry proof.
            factor=struct.unpack('<d',struct.pack('<Q',0x3fec28f5c28f5c28))[0]
            for scale,aspect in[(1.,1.),(.5,1.),(f32(flt(0x3f2e147a)*factor),1.),(f32(flt(0x3f1eb851)*factor),1.),(1.,.75)]:
                c=fixture(g);c['glyph']=matrix(sx=scale,sy=f32(scale*aspect),y=f32(f32(25*scale)*aspect));c['position']=[20.,10.,0.,0.]
                c['slot']=rng.randrange((128//c['cw'])*(128//c['ch']));cases.append((name,raw,g,c,code,'font/scaled'))
        # Arbitrary affine matrices, signed subpixel baseline intersections,
        # perspective, advance override and color are controlled stress inputs.
        for index in range(450):
            code=rng.randrange(32,127);g=font.lookup(code);c=fixture(g)
            sx,sy,xy,yx=[rng.choice((-1.,-.25,-.03125,0.,.03125,.25,.75,1.,1.5))for _ in range(4)]
            c['glyph']=matrix(sx=sx,sy=sy,xy=xy,yx=yx,x=rng.choice((0.,.125,-.5)),y=rng.choice((0.,.125,25.)))
            c['position']=[rng.choice((0.,-.5,20.125,150.75)),rng.choice((0.,-.25,10.25,100.5)),rng.choice((0.,.25)),0.]
            c['extra']=rng.choice((0.,-.125,.25,1.));c['override']=rng.choice((0,0,7,12,-8))
            c['color']=[rng.randrange(256)/128 for _ in range(4)];c['slot']=rng.randrange((128//c['cw'])*(128//c['ch']))
            if index%3==0:c['projection'][15]=rng.choice((.5,2.,4.));c['projection'][3]=.0001220703125
            cases.append((name,raw,g,c,code,'controlled transform'))
        g=font.lookup(65);c=fixture(g)
        answer,n=execute(program,assembly,raw,g,c,39);assert answer==[0];instructions+=n;capacity_cases+=1
    for name,raw,g,c,code,kind in cases:
        result,n=execute(program,assembly,raw,g,c);instructions+=n
        commands.append(command(raw,g,c));expected.append(result);metadata.append([name,code,kind])
    # Whole original glyph function intentionally admits no undefined matrix /
    # atlas inputs. The authored geometry boundary rejects them without output.
    raw=(FONT_DIR/'assets/JAPANESE.PF').read_bytes();g=Font(raw).lookup(65)
    for key,value in [('cw',0),('cw',256),('tw',16),('th',16),('extra',float('nan'))]:
        c=fixture(g);c[key]=value;commands.append(command(raw,g,c));expected.append([0]);metadata.append(['authored rejection',key,repr(value)])
    c=fixture(g);c['projection'][15]=0;commands.append(command(raw,g,c));expected.append([0]);metadata.append(['authored rejection','zero projective divisor'])
    run=subprocess.run([str(out/'test.exe')],input=str(len(commands))+'\n'+'\n'.join(commands)+'\n',env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60);run.check_returncode()
    actual=run.stdout.splitlines();assert len(actual)==len(expected)
    words=0
    for index,(line,b)in enumerate(zip(actual,expected)):
        a=list(map(int,line.split()));words+=len(b)
        if a!=b:
            (out/'mismatch.json').write_text(json.dumps(dict(index=index,input=commands[index],case=metadata[index],actual=a,expected=b),indent=2))
            raise AssertionError((index,metadata[index],[(i,x,y)for i,(x,y)in enumerate(zip(a,b))if x!=y][:20]))
    # The exact GIF word is a 12-vertex triangle fan with STQ/RGBA/XYZ2.
    tag=0x302ec0000000800c
    assert(tag&0x7fff,(tag>>46)&1,(tag>>47)&0x7ff,(tag>>58)&3,tag>>60)==(12,1,0x5d,0,3)
    assert(0x60>>5&1,0x60>>6&7)==(1,1)
    assert(0x44&3,0x44>>2&3,0x44>>4&3,0x44>>6&3)==(0,1,0,1)
    assert all(sha(Path(p))==s for p,s in frozen.items())
    pins=[HERE/'geometry.hpp',HERE/'geometry_bridge.cpp',HERE/'original.py',Path(__file__),FONT_DIR/'source_evidence.json',FONT_DIR/'asset_evidence.json',FONT_DIR/'source/0018b9b8.bin',FONT_DIR/'export_03/instructions.tsv']
    report=dict(status='passed',original_glyph_cases=len(cases),original_capacity_cases=capacity_cases,authored_rejection_cases=6,compared_words=words,original_instructions=instructions,mismatches=0,frozen_font_files_preserved=len(frozen),inputs={str(p.relative_to(ROOT)):sha(p)for p in pins},limits='Cached/uploaded glyph path from original NTGUI2, complete packet vertices versus compiled geometry with binary32 host arithmetic. No original EE/VU exceptional-value/flag/timing parity, font cache/allocator integration, GS sampling/rasterization, widget composition, Xbox execution or PS2 screen parity claim.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
