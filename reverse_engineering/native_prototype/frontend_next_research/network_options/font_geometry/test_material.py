"""Actual NTGUI material packet words versus the portable contract constants."""
import itertools,json,os,struct,subprocess
from original import HERE,FONT_DIR,Upload,RENDERER,PACKET,BUFFER
from test_geometry import sha,ROOT
from pathlib import Path
def main():
    raw=(FONT_DIR/'source/0018b708.bin').read_bytes();evidence=json.loads((FONT_DIR/'source_evidence.json').read_text())
    assert sha(FONT_DIR/'source/0018b708.bin')==next(r['sha256']for r in evidence['functions']if r['address']==0x18b708)
    program=dict(zip(range(0x18b708,0x18b708+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)))
    out=HERE/'host';out.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    run=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'material_bridge.cpp'),'-o',str(out/'material.exe')],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(out/'material_compile.log').write_text(run.stdout);run.check_returncode()
    cases=list(itertools.product((0x8c100,0,0x1fffc0),(0x8c000,0,0x1fffc0),(64,128,256),(20,19,2,1,0),(6,7,8),(6,7,8)))
    commands=[];expected=[];instructions=capacity_failures=0
    for texture,palette,width,psm,tw,th in cases:
        for capacity in(3,4):
            m=Upload(program)
            for off,value in[(0x388,PACKET),(0x384,capacity),(0x354,texture),(0x358,palette)]:m.store(RENDERER+off,4,value)
            for off,value in[(0x364,width),(0x35c,psm),(0x368,tw),(0x36a,th)]:m.store(RENDERER+off,2,value)
            for i,v in enumerate((BUFFER,BUFFER,0,0,0,0)):m.store(PACKET+4*i,4,v)
            result,n=m.invoke(0x18b708,RENDERER);instructions+=n
            if capacity==3:assert result==0 and m.load(PACKET,4)==BUFFER;capacity_failures+=1;continue
            assert result==1 and m.load(PACKET,4)==BUFFER+64
            assert m.load(BUFFER+40,8)==0x14 and m.load(BUFFER+56,8)==6
            expected.append([m.load(BUFFER+32,8),m.load(BUFFER+48,8)]);commands.append(' '.join(map(str,(texture,palette,width,psm,tw,th))))
    r=subprocess.run([str(out/'material.exe')],input='\n'.join(commands)+'\n',text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=30);r.check_returncode()
    actual=[list(map(int,line.split()))for line in r.stdout.splitlines()];assert actual==expected
    original=next(v for c,v in zip(cases,actual)if c==(0x8c100,0x8c000,128,20,7,7));tex1,tex0=original
    decoded=dict(texture_base=(tex0&16383)<<6,buffer_width=(tex0>>14&63)<<6,psm=tex0>>20&63,tw=tex0>>26&15,th=tex0>>30&15,tcc=tex0>>34&1,tfx=tex0>>35&3,palette_base=(tex0>>37&16383)<<6,cpsm=tex0>>51&15,csm=tex0>>55&1,csa=tex0>>56&31,cld=tex0>>61&7,mag_linear=bool(tex1>>5&1),min_filter=tex1>>6&7)
    assert decoded['tcc']==1 and decoded['tfx']==0 and decoded['cpsm']==0 and decoded['csm']==0 and decoded['cld']==1
    # Reference-only material interpretation pins; no source copied to runtime.
    refs=ROOT/'native_prototype/frontend_iteration5/gs_source/references'
    pins=[HERE/'geometry.hpp',HERE/'material_bridge.cpp',Path(__file__),FONT_DIR/'source/0018b708.bin',FONT_DIR/'source/0017f728.bin',FONT_DIR/'source/0017f598.bin',refs/'GSRegs.h',refs/'GSDrawScanline.cpp',refs/'GSVector4i.h',refs/'manifest.json']
    report=dict(status='passed',source_material_cases=len(cases),source_capacity_failures=capacity_failures,original_instructions=instructions,compared_words=len(cases)*2,mismatches=0,original_initial_material=decoded,inputs={str(p.relative_to(ROOT)):sha(p)for p in pins},limits='Original material packet integer words and existing pinned GS-reference interpretation; no palette filtering/blending rasterizer execution or whole-screen parity.')
    (out/'material_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
