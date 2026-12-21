"""All original RGBA records, followed by separate model pixel comparisons."""
from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'rounded_pointer_contract';FROZEN=HERE.parent/'pane_raster_native'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(FROZEN/'pane.cpp')=='85b536ebd090f97d3cc22bdcc7983043734131f827732280fbfa600b037436fa'
assert sha(FROZEN/'pane.hpp')=='737076cad32f4e9fd05cdcc6f185f60f30846a8ddb827693f2ad3dc91c7f47b9'
compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic','-fno-fast-math','-ffp-contract=off','pointer.cpp','paint.cpp','../pane_raster_native/pane.cpp','paint_test.cpp','-o','paint_test.exe']
subprocess.run(command,cwd=HERE,env=env,check=True)
source=json.loads((SOURCE/'color_verification.json').read_text());assert source['status']=='passed'
cases=[];expected=[]
for row in source['rows']:
    cases.append([row['width'],row['height'],row['bank'],row['opacity'],*bytes.fromhex(row['primary']),*bytes.fromhex(row['border'])])
    words=[0]
    for group in row['colors']:words.extend(v for c in group for v in c);words.extend([0]*(4*(18-len(group))))
    expected.append(words)
payload=str(len(cases))+'\n'+'\n'.join(' '.join(map(str,c))for c in cases)+'\n';(HERE/'paint_input.txt').write_text(payload)
r=subprocess.run([str(HERE/'paint_test.exe'),'paint'],input=payload,text=True,capture_output=True,check=True,cwd=HERE,env=env)
(HERE/'paint_output.txt').write_text(r.stdout);actual=[list(map(int,s.split()))for s in r.stdout.splitlines()];assert actual==expected
basic=json.loads(subprocess.check_output([str(HERE/'paint_test.exe')],cwd=HERE,env=env,text=True))

# Independent slow pixel traversal of ORIGINAL vertex/color proof records.
# This validates our CPU convention, not the GS's coverage/rounding convention.
geometry=json.loads((SOURCE/'geometry_verification.json').read_text())
ge=next(r for r in geometry['rows']if r['bank']==0 and r['width']==5120 and r['height']==448 and r['x']==r['y']==r['bias']==0)
co=next(r for r in source['rows']if r['bank']==0 and r['width']==5120 and r['height']==448 and r['opacity']==255)
vertices=[[(x-0x6c00+40*16+3,y-0x7200+30*16+7,*c)for(x,y),c in zip(g['xy'],color)]for g,color in zip(ge['groups'],co['colors'])]
def edge(a,b,p):return(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
def top_left(a,b):return b[1]<a[1]or(b[1]==a[1]and b[0]>a[0])
records=[]
for name,clip in (('rounded_canvas.rgba',(0,0,399,99)),('rounded_scissor.rgba',(61,32,301,73))):
    canvas=bytearray([109])*(100*1616)
    for y in range(100):
        for x in range(400):canvas[y*1616+x*4:y*1616+x*4+4]=bytes(((x*3+y)&255,(x+y*2)&255,(x*7+y*5)&255,77))
    writes=0
    for gi,group in enumerate(vertices):
        for i in range(2,len(group)):
            a,b,c=group[0 if gi<5 else i-2],group[i-1],group[i];area=edge(a,b,c)
            if not area:continue
            if area<0:b,c=c,b;area=-area
            left=max(clip[0],-(-min(v[0]for v in(a,b,c))//16));right=min(clip[2],max(v[0]for v in(a,b,c))//16)
            top=max(clip[1],-(-min(v[1]for v in(a,b,c))//16));bottom=min(clip[3],max(v[1]for v in(a,b,c))//16)
            for y in range(top,bottom+1):
                for x in range(left,right+1):
                    weights=(edge(b,c,(x*16,y*16)),edge(c,a,(x*16,y*16)),edge(a,b,(x*16,y*16)))
                    if any(w<0 or(w==0 and not top_left(p,q))for w,(p,q)in zip(weights,((b,c),(c,a),(a,b)))):continue
                    rgba=[sum(w*v[k+2]for w,v in zip(weights,(a,b,c)))//area for k in range(4)]
                    if not rgba[3]:continue
                    p=y*1616+x*4;old=canvas[p:p+4]
                    canvas[p:p+4]=bytes([min(255,max(0,old[k]+((rgba[k]-old[k])*rgba[3]//128)))for k in range(3)]+[rgba[3]]);writes+=1
    observed=(HERE/name).read_bytes();assert observed==canvas,(name,next((i for i,(a,b)in enumerate(zip(observed,canvas))if a!=b),None))
    assert writes==basic['full_writes'if name=='rounded_canvas.rgba'else'scissor_writes']
    records.append(dict(file=name,bytes=len(canvas),writes=writes,sha256=sha(HERE/name)))
    from PIL import Image
    Image.frombytes('RGBA',(400,100),bytes(canvas),'raw','RGBA',1616).save(HERE/name.replace('.rgba','.png'))
report=dict(status='passed',original_cases=len(cases),source_compared_fields=sum(map(len,expected)),original_color_instructions=source['original_instructions'],
    model_boundary_checks=basic['checks'],pixel_model_comparisons=records,compiler_command=command,
    inputs={n:sha(HERE/n)for n in('pointer.hpp','pointer.cpp','sample_words.hpp','paint.hpp','paint.cpp','paint_test.cpp','test_paint.py')},
    source_proof_pins={n:sha(SOURCE/n)for n in('color_verification.json','geometry_verification.json','packet_verification.json','palette_boundary_verification.json')},
    frozen_inputs={str(p.relative_to(HERE.parent)):sha(p)for p in(FROZEN/'pane.hpp',FROZEN/'pane.cpp')},
    limits='Source310RGBA and original packed positions compared separately. CPU integer-pixel/top-left/rationalGouraud checks do not establish GS pixels. Original edge ABE1 and center ABE1 only; original mode0 palette. No widget scheduler, XBE or target run.')
(HERE/'paint_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','original_cases','source_compared_fields','original_color_instructions','model_boundary_checks','pixel_model_comparisons')}))
