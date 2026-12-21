"""Native source-derived vertex records, followed by model raster checks."""
from pathlib import Path
import hashlib,json,os,random,re,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'pane_geometry_contract'))
from original_runner import Machine
from source_tools import get
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
registers=HERE.parents[2]/'frontend_iteration5/gs_source/references/GSRegs.h'
register_text=registers.read_text()
assert re.search(r'ATST_GREATER\s*=\s*6',register_text)
assert re.search(r'AFAIL_KEEP\s*=\s*0',register_text)
assert re.search(r'ATE\s*:\s*1\s*;\s*u32\s+ATST\s*:\s*3\s*;\s*u32\s+AREF\s*:\s*8\s*;\s*u32\s+AFAIL\s*:\s*2',register_text)
assert (0x0d&1,(0x0d>>1)&7,(0x0d>>4)&255,(0x0d>>12)&3)==(1,6,0,0)
compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic','-fno-fast-math','-ffp-contract=off','pane.cpp','host_test.cpp','-o','host_test.exe']
subprocess.run(command,cwd=HERE,env=env,check=True)
m=Machine((0x169988,0x169d18),(0x167ecc,0x16831c),(0x14b844,0x14b940),(0x14bd78,0x14bfa4));OBJ=0x2100000;rng=random.Random(0x514e45)
cases=[]
for i in range(400):
    w,h=(rng.choice([0,1,3,32,416,4480,5120]),rng.choice([0,1,3,32,176,192,240,256,448]))
    colors=get(m.data,0x4f8980+16*(i%4),16)if i<200 else bytes(rng.randrange(256)for _ in range(16))
    cases.append([rng.randrange(-40000,40001),rng.randrange(-40000,40001),w,h,rng.randrange(-320,321),rng.randrange(65536),rng.randrange(65536),rng.randrange(256),*colors])
for x,y,w,h,bias,ox,oy,opacity in ((65535,-65535,32767,32767,65535,65535,0,255),
    (-65535,65535,32767,1,-65535,0,65535,1),(0,0,0,32767,0,0x6c00,0x7200,0),
    (65535,65535,32766,32767,-65535,65535,65535,254)):
    cases.append([x,y,w,h,bias,ox,oy,opacity,*range(0,256,16)])
cases.append([13*16+7,4*16+3,37*16+1,29*16+5,0,0x6c00,0x7200,192,16,48,112,33,255,90,15,192,23,211,54,250,170,13,220,97])
source=[];steps=checks=0
for c in cases:
    x,y,w,h,bias,ox,oy,opacity,*colors=c;m.zero(OBJ,0x6000);m.write(OBJ+0x5c0,bytes(colors))
    for off,v in((0x5a0,x),(0x5a4,y),(0x5ac,w),(0x5b0,h),(0x5d4,bias),(0x4dc,ox),(0x4e0,oy),(0x618,opacity)):m.store(OBJ+off,4,v)
    _,n=m.invoke(0x169988,OBJ);steps+=n;_,n=m.invoke(0x167ecc,OBJ);steps+=n
    source.append([0]+[v for i in range(14)for v in[m.load(OBJ+0x990+i*32,2),m.load(OBJ+0x992+i*32,2),*m.bytes(OBJ+0x980+i*32,4)]])
payload=str(len(cases))+'\n'+'\n'.join(' '.join(map(str,c))for c in cases)+'\n'
(HERE/'host_input.txt').write_text(payload)
r=subprocess.run([str(HERE/'host_test.exe'),'generate'],input=payload,text=True,capture_output=True,cwd=HERE,env=env,check=True)
(HERE/'host_output.txt').write_text(r.stdout);native=[list(map(int,line.split()))for line in r.stdout.splitlines()];assert native==source;checks=sum(len(x)for x in source)
basic=subprocess.check_output([str(HERE/'host_test.exe')],cwd=HERE,env=env,text=True);baseline=json.loads(basic)
fan=[struct.unpack_from('<HH4B',(HERE/'gradient_fan.bin').read_bytes(),i*8)for i in range(14)]
assert [v for row in fan for v in row]==source[-1][1:]
width,height,stride=80,64,336;expected=bytearray([109])*(height*stride)
for y in range(height):
    for x in range(width):expected[y*stride+x*4:y*stride+x*4+4]=bytes([(x*3+y)&255,(x+y*2)&255,(x*7+y*5)&255,77])
vertices=[(v[0]-0x6c00,v[1]-0x7200,*v[2:])for v in fan]
def edge(a,b,p):return(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
def top_left(a,b):return b[1]<a[1]or(b[1]==a[1]and b[0]>a[0])
writes=0
for y in range(6,48):
    for x in range(8,69):
        hits=[]
        for i in range(1,13):
            a,b,c=vertices[0],vertices[i],vertices[i+1];area=edge(a,b,c)
            if not area:continue
            if area<0:b,c=c,b;area=-area
            weights=[edge(b,c,(x*16,y*16)),edge(c,a,(x*16,y*16)),edge(a,b,(x*16,y*16))]
            if any(w<0 or(w==0 and not top_left(p,q))for w,(p,q)in zip(weights,((b,c),(c,a),(a,b)))):continue
            hits.append([sum(w*v[2+k]for w,v in zip(weights,(a,b,c)))//area for k in range(4)])
        assert len(hits)<=1,'fan seam double-write'
        if hits and hits[0][3]>0:
            src=hits[0];p=y*stride+x*4;dst=expected[p:p+4]
            expected[p:p+4]=bytes([min(255,max(0,dst[k]+((src[k]-dst[k])*src[3]//128)))for k in range(3)]+[src[3]]);writes+=1
actual=(HERE/'gradient_canvas.rgba').read_bytes();assert actual==expected and writes==1036
report=dict(status='passed',original_geometry_color_cases=len(cases),source_compared_fields=checks,original_instructions=steps,model_raster_checks=baseline['checks'],compiler_command=command,
    inputs={p.name:sha(p)for p in(HERE/'pane.hpp',HERE/'pane.cpp',HERE/'host_test.cpp',Path(__file__))},
    source_contract_pins={n:sha(HERE.parent/'pane_geometry_contract'/n)for n in('source_tools.py','original_runner.py','source_evidence.json','source_words.json')},
    test_register_decode=dict(value='0x0d',ate=1,atst='GREATER',aref=0,afail='KEEP',reference=str(registers),sha256=sha(registers)),
    independently_compared_gradient_bytes=len(expected),gradient_pixels_written=writes,
    canvas_pins={n:sha(HERE/n)for n in('constant_canvas.rgba','scissor_canvas.rgba','alpha_ramp_canvas.rgba','gradient_canvas.rgba','gradient_fan.bin')},
    limits='Actual original words versus native14-vertex geometry/color records; raster coverage, Gouraud rational rounding, fan edge ownership and authored buffers are model checks, not PS2 pixel equivalence. Nonzero border/style/corner shape is explicitly unsupported.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','original_geometry_color_cases','source_compared_fields','original_instructions','model_raster_checks')}))
