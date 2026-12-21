"""Authored raster model checks; no original GS execution or PS2 parity claim."""
from pathlib import Path
from fractions import Fraction
import ctypes as C,hashlib,json,math,os,random,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
U8=C.c_uint8;U32=C.c_uint32;U64=C.c_uint64;PTR=C.c_void_p
class Color(C.Structure):_fields_=[('c',U8*4)]
class Target(C.Structure):_fields_=[('data',PTR),('bytes',C.c_size_t),('width',U32),('height',U32),('stride_bytes',U32)]
class Cell(C.Structure):_fields_=[('packed',PTR),('packed_bytes',C.c_size_t),('palette',PTR),('palette_bytes',C.c_size_t)]+[(n,U32)for n in('width','height','glyph_width','glyph_height','atlas_x','atlas_y')]
class Context(C.Structure):_fields_=[(n,U32)for n in('origin_x16','origin_y16','left','top','right','bottom')]+[('current',Color)]+[(n,U32)for n in('frame_psm','frame_mask','texture_psm','palette_psm','atlas_width','atlas_height','primitive','tfx','tcc','colclamp','pabe','fba','dthe')]+[(n,U64)for n in('tex1','test','alpha')]
class Vertex(C.Structure):_fields_=[('stq',C.c_float*4),('rgba',U32*4),('xyz',U32*4)]
class Fan(C.Structure):_fields_=[('vertex',Vertex*12),('position',C.c_float*4),('clamp',U64),('gif_tag',U64),('gif_registers',U64)]
class Result(C.Structure):_fields_=[(n,U32)for n in('status','triangles','degenerate_triangles','clipped_triangles')]+[('pixels_written',U64)]
class Sample(C.Structure):_fields_=[('status',U32),('color',Color)]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def clone(x):return type(x).from_buffer_copy(bytes(x))
def context(w=32,h=32,color=(128,128,128,128)):
    c=Context();c.origin_x16=0x6c00;c.origin_y16=0x7200;c.right=w-1;c.bottom=h-1;c.current=Color((U8*4)(*color))
    c.texture_psm=0x14;c.atlas_width=c.atlas_height=128;c.primitive=0x5d;c.tcc=c.colclamp=1;c.tex1=0x60;c.alpha=0x44
    return c
def clamp_word(c):return 10|(c.atlas_x<<4)|((c.atlas_x+c.glyph_width+1)<<14)|(c.atlas_y<<24)|((c.atlas_y+c.glyph_height+1)<<34)
def synthetic(color=(128,128,128,128),origin=(32,28)):
    p=(U8*16)(*[((2*i+1)%16)<<4|(2*i)%16 for i in range(16)])
    pal=(U8*64)(*[v for n in range(16)for v in((n*17)%256,(255-n*13)%256,(n*37)%256,(n*19)%256)])
    c=Cell(C.addressof(p),16,C.addressof(pal),64,8,4,6,2,*origin)
    f=Fan();f.clamp=clamp_word(c);f.gif_tag=0x302ec0000000800c;f.gif_registers=0x512
    xy=[(4,4),(4,0),(0,0),(0,4),(0,8),(4,8),(6,8),(8,8),(8,4),(8,0),(6,0),(4,0)]
    for v,(x,y)in zip(f.vertex,xy):
        v.xyz[:]=(0x6c00+x*16,0x7200+y*16,0,0);v.stq[:]=((origin[0]+x)/128,(origin[1]+y//2)/128,1,0);v.rgba[:]=color
    return c,f,p,pal
def shade(tex,col,dst):
    s=[min(255,a*b//128)for a,b in zip(tex,col)]
    return tuple([max(0,min(255,d+(s[k]-d)*s[3]//128))for k,d in enumerate(dst[:3])]+[s[3]])
def sampled(c,packed,pal,u,v):
    x,fx=divmod(u-32768,65536);y,fy=divmod(v-32768,65536);fx//=4096;fy//=4096
    def tap(x,y):
        x=max(c.atlas_x,min(c.atlas_x+c.glyph_width+1,x))-c.atlas_x;y=max(c.atlas_y,min(c.atlas_y+c.glyph_height+1,y))-c.atlas_y
        k=y*c.width+x;index=(packed[k//2]>>(4*(k%2)))&15
        return pal[4*index:4*index+4]
    a,b,d,e=tap(x,y),tap(x+1,y),tap(x,y+1),tap(x+1,y+1)
    # Weighted floor is an independently expressed form of signed-step lerp.
    top=[((16-fx)*s+fx*t)//16 for s,t in zip(a,b)];bottom=[((16-fx)*s+fx*t)//16 for s,t in zip(d,e)]
    return tuple(((16-fy)*s+fy*t)//16 for s,t in zip(top,bottom))
def truncated(f):return f.numerator//f.denominator if f>=0 else -((-f.numerator)//f.denominator)
def raster_model(f,c,ctx,w,h,stride,initial):
    out=bytearray(initial);writes=0;counts={}
    if ctx.left>ctx.right or ctx.top>ctx.bottom:return out,0,counts
    packed=C.string_at(c.packed,c.packed_bytes);pal=C.string_at(c.palette,64)
    for n in range(1,11):
        vs=[f.vertex[k]for k in(0,n,n+1)]
        points=[(int(v.xyz[0])-ctx.origin_x16,int(v.xyz[1])-ctx.origin_y16)for v in vs]
        (ax,ay),(bx,by),(cx,cy)=points;den=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
        if not den:continue
        # Independent scanline intersection oracle: half-open Y edges, then
        # left-inclusive/right-exclusive integer X spans; no edge-function test.
        for y in range(max(0,ctx.top),min(h,ctx.bottom+1)):
            hits=[]
            for (x0,y0),(x1,y1)in zip(points,points[1:]+points[:1]):
                if min(y0,y1)<=16*y<max(y0,y1):hits.append(Fraction(x0,16)+Fraction((16*y-y0)*(x1-x0),16*(y1-y0)))
            if len(hits)<2:continue
            for x in range(max(0,ctx.left,math.ceil(min(hits))),min(w,ctx.right+1,math.ceil(max(hits)))):
                # Exact rational plane evaluation, separated from coverage.
                wb=Fraction((16*x-ax)*(cy-ay)-(16*y-ay)*(cx-ax),den)
                wc=Fraction((bx-ax)*(16*y-ay)-(by-ay)*(16*x-ax),den);wa=1-wb-wc
                u=truncated(sum(Fraction(float(v.stq[0]))*weight for v,weight in zip(vs,(wa,wb,wc)))*8388608)
                v=truncated(sum(Fraction(float(v.stq[1]))*weight for v,weight in zip(vs,(wa,wb,wc)))*8388608)
                off=y*stride+x*4;out[off:off+4]=shade(sampled(c,packed,pal,u,v),ctx.current.c,out[off:off+4]);writes+=1;counts[x,y]=counts.get((x,y),0)+1
    return out,writes,counts
def native():
    host=HERE/'host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off','-fstack-usage','-static-libgcc','-static-libstdc++','-shared',str(HERE/'raster.cpp'),str(HERE/'bridge.cpp'),str(HERE/'reference_lanes.cpp'),str(HERE.parent/'font_native/font.cpp'),'-o',str(host/'raster.dll')]
    r=subprocess.run(command,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(host/'compile.log').write_text(r.stdout);r.check_returncode()
    dll=C.CDLL(str(host/'raster.dll'));dll.raster_draw.argtypes=[PTR]*5;dll.raster_sample.argtypes=[PTR,C.c_int32,C.c_int32,PTR];dll.raster_shade.argtypes=[PTR,PTR,C.c_size_t]
    dll.raster_reference_shade.argtypes=[PTR,PTR,C.c_size_t];dll.raster_reference_filter.argtypes=[PTR,U32,U32,PTR]
    dll.raster_source_glyph.argtypes=[PTR,C.c_size_t,C.c_int32,U32,PTR,C.c_size_t,PTR,PTR,C.c_float,C.c_float,C.c_float,PTR,PTR]
    return dll
def main():
    required={
        'font_geometry/geometry.hpp':'4dd251cabf967b7642c64807fea76af9697aa2ffd1929cefb93cb5efc0d3c944',
        'font_native/font.cpp':'b3009b12e292d75f2d61313b0c015d080329adcaa6f02ede9a022f58f34a999f',
        'font_render_contract/RENDER_CONTRACT.md':'d42377fc747572637075f2d2e270516b9bba03f4001ef41d1e05a18585280aa3',
        'font_render_contract/source_evidence.json':'5970f7103cc47ae72a1d2e12821671b0d0b8daaf9db618e22f150ce839d0d07d',
        'font_recovery/assets/JAPANESE.PF':'34f247da307de6cd84d38b7140d798bad973f6de36c2c93a177f3c8ca15ccb8e',
        'font_recovery/assets/EUROPEAN.PF':'cc5ac482af92a57150316788810c287460ead46a94e47b90bae3ff4338d9c03e'}
    assert all(sha(HERE.parent/p)==s for p,s in required.items())
    frozen={str(p):sha(p)for folder in('font_recovery','font_geometry','font_native','font_render_contract')for p in(HERE.parent/folder).rglob('*')if p.is_file()and '__pycache__'not in str(p)}
    pins={p.name:sha(p)for p in(HERE/'raster.hpp',HERE/'raster.cpp',HERE/'bridge.cpp',HERE/'reference_lanes.cpp',Path(__file__))}
    refs=ROOT/'native_prototype/frontend_iteration5/gs_source/references';manifest=json.loads((refs/'manifest.json').read_text());reference_pins={}
    for name in('GSDrawScanline.cpp','GSRasterizer.cpp','GSRegs.h','GSVector4i.h'):
        expected=next(r['sha256']for r in manifest['files']if r['file']==name);assert sha(refs/name)==expected;reference_pins[name]=expected
    d=native();rng=random.Random(0x18b9b8);checks=0;shade_cases=[]
    for alpha in range(256):
        for tex in((0,1,255,alpha),(255,128,1,alpha),(125,17,230,alpha)):
            for col in((128,128,128,128),(255,255,255,255),(0,127,1,0)):
                for dst in((255,254,1,255),(0,128,255,0)):shade_cases.append(bytes(tex+col+dst))
    shade_cases.extend(bytes(rng.randrange(256)for _ in range(12))for _ in range(16384))
    raw=b''.join(shade_cases);given=C.create_string_buffer(raw);got=(U8*(4*len(shade_cases)))();d.raster_shade(given,got,len(shade_cases))
    for n,row in enumerate(shade_cases):assert tuple(got[n*4:n*4+4])==shade(row[:4],row[4:8],row[8:]);checks+=4
    lanes=(U8*len(got))();d.raster_reference_shade(given,lanes,len(shade_cases));assert bytes(lanes)==bytes(got);checks+=len(got)
    # Exact eight-bit output and alpha replacement, including negative floor.
    assert shade((0,0,0,1),(128,128,128,128),(1,2,3,240))==(0,1,2,1)
    assert shade((17,35,67,128),(128,128,128,128),(255,255,255,0))==(17,35,67,128);checks+=2
    cell,fan,packed,pal=synthetic();sample_cases=0
    coordinates=[(int(cell.atlas_x*65536+32768+fx*4096+epsilon),int(cell.atlas_y*65536+32768+fy*4096))for fx in range(16)for fy in range(16)for epsilon in(-1,0,1,4095)]
    coordinates.extend((u,v)for u in(-(1<<31),-1,0,cell.atlas_x*65536,(cell.atlas_x+7)*65536,(1<<31)-1)for v in(-(1<<31),-1,0,cell.atlas_y*65536,(cell.atlas_y+3)*65536,(1<<31)-1))
    coordinates.extend((rng.randrange((cell.atlas_x-2)*65536,(cell.atlas_x+10)*65536),rng.randrange((cell.atlas_y-2)*65536,(cell.atlas_y+6)*65536))for _ in range(4096))
    for u,v in coordinates:
        s=Sample();d.raster_sample(C.byref(cell),u,v,C.byref(s));assert s.status==0 and tuple(s.color.c)==sampled(cell,bytes(packed),bytes(pal),u,v);checks+=5;sample_cases+=1
    # Actual compiled signed SSE2 lane operations from the reference's helper
    # formulation, independently compared with the scalar sampler's interior.
    lane_filter_cases=0
    for fx in range(16):
        for fy in range(16):
            taps=bytes(pal[:8])+bytes(pal[32:40]);given=C.create_string_buffer(taps);out=(U8*4)();d.raster_reference_filter(given,fx,fy,out)
            s=Sample();d.raster_sample(C.byref(cell),cell.atlas_x*65536+32768+fx*4096,cell.atlas_y*65536+32768+fy*4096,C.byref(s))
            assert s.status==0 and bytes(out)==bytes(s.color.c);checks+=5;lane_filter_cases+=1
    raster_cases=pixels=0
    def compare(f,c,ctx,w=32,h=32,expected_count=None,initial=None):
        nonlocal checks,raster_cases,pixels
        stride=w*4+12;initial=initial if initial is not None else bytes((i*37+11)&255 for i in range(stride*h+32))
        buf=(U8*len(initial)).from_buffer_copy(initial);target=Target(C.addressof(buf),stride*h,w,h,stride);result=Result()
        d.raster_draw(C.byref(f),C.byref(c),C.byref(ctx),C.byref(target),C.byref(result));assert result.status==0,result.status
        expected,writes,counts=raster_model(f,c,ctx,w,h,stride,initial)
        if bytes(buf)!=expected:
            mismatch=next(i for i,(a,b)in enumerate(zip(buf,expected))if a!=b);raise AssertionError(('raster',raster_cases,mismatch,buf[mismatch],expected[mismatch],writes,result.pixels_written))
        assert result.pixels_written==writes
        if expected_count is not None:assert writes==expected_count and all(v==1 for v in counts.values()),(writes,counts)
        checks+=len(initial)+2;raster_cases+=1;pixels+=writes
        return bytes(buf),result
    compare(fan,cell,context(),expected_count=64)
    flipped=clone(fan)
    for v in flipped.vertex:v.xyz[0]=2*0x6c00+128-v.xyz[0]
    compare(flipped,cell,context(),expected_count=64)
    for dx,dy in((1,1),(-1,-1),(7,15),(16,0),(-32,48)):
        moved=clone(fan)
        for v in moved.vertex:v.xyz[0]+=dx;v.xyz[1]+=dy
        compare(moved,cell,context())
    for bounds in((0,0,0,0),(2,3,4,5),(8,0,8,8),(30,30,31,31),(10,10,2,2)):
        ctx=context();ctx.left,ctx.top,ctx.right,ctx.bottom=bounds;compare(fan,cell,ctx)
    # Active origin cancels a vertex translation; constant ST permits the
    # largest supported coordinate/edge products without buffer-sized work.
    shifted=clone(fan);ctx=context();ctx.origin_x16+=83;ctx.origin_y16-=37
    for v in shifted.vertex:v.xyz[0]+=83;v.xyz[1]-=37
    compare(shifted,cell,ctx,expected_count=64)
    collapsed=clone(fan)
    for v in collapsed.vertex:v.xyz[0]=0x6c00;v.xyz[1]=0x7200
    _,result=compare(collapsed,cell,context(),expected_count=0);assert result.degenerate_triangles==10
    extremes=clone(fan)
    for v in extremes.vertex:
        v.xyz[0]=0 if v.xyz[0]<0x6c40 else 65535;v.xyz[1]=0 if v.xyz[1]<0x7240 else 65535
        v.stq[0]=-16;v.stq[1]=16
    compare(extremes,cell,context())
    for _ in range(160):
        c,f,p,palette=synthetic(color=tuple(rng.randrange(256)for _ in range(4)),origin=(rng.randrange(4)*32,rng.randrange(4)*28));ctx=context(color=tuple(f.vertex[0].rgba))
        sx,sy=rng.randrange(8,41),rng.randrange(8,41);shx,shy=rng.randrange(-9,10),rng.randrange(-9,10);dx,dy=rng.randrange(-64,129),rng.randrange(-64,129)
        for v in f.vertex:
            x=(v.xyz[0]-0x6c00)//16;y=(v.xyz[1]-0x7200)//16;v.xyz[0]=0x6c00+x*sx+y*shx+dx;v.xyz[1]=0x7200+y*sy+x*shy+dy
        ctx.left=rng.randrange(8);ctx.top=rng.randrange(8);ctx.right=rng.randrange(8,32);ctx.bottom=rng.randrange(8,32)
        compare(f,c,ctx)
    # Real immutable PF uploads and geometry, not authored glyph substitutions.
    fonts=[];real_cases=0
    for name in('JAPANESE.PF','EUROPEAN.PF'):
        path=HERE.parent/'font_recovery/assets'/name;raw=path.read_bytes();owned=C.create_string_buffer(raw);font_cases=0
        codes=sorted(set(map(ord,'Network SettingsAddEditDeleteTest Connection ABCxyz0123456789!?.,-éö日本語')))
        for n,code in enumerate(codes):
            for scale in(1.0,struct.unpack('<f',struct.pack('<I',0x3f2e147a))[0]):
                p=(U8*1024)();palette=(U8*64)();c=Cell();f=Fan();color=(U8*4)(128,128,128,255 if n%2 else 128)
                status=d.raster_source_glyph(owned,len(raw),code,n%3,p,1024,palette,color,12.0,32.0,scale,C.byref(c),C.byref(f))
                if status==1:continue
                assert status==0,(name,code,status);ctx=context(64,64,tuple(color));compare(f,c,ctx,64,64);real_cases+=1;font_cases+=1
        fonts.append(dict(font=name,sha256=sha(path),raster_cases=font_cases))
    # Full preflight: even corruption in the last fan record changes no byte.
    rejects=0
    def reject(f,c,ctx,kind,mutate=None):
        nonlocal checks,rejects
        raw=bytes([0xa5])*8192;buf=(U8*len(raw)).from_buffer_copy(raw);t=Target(C.addressof(buf),4096,32,32,128)
        if mutate:mutate(t,buf)
        before=bytes(buf);result=Result();d.raster_draw(C.byref(f),C.byref(c),C.byref(ctx),C.byref(t),C.byref(result))
        assert result.status==kind and result.pixels_written==0 and bytes(buf)==before,(kind,result.status);checks+=8194;rejects+=1
    for field in('frame_psm','frame_mask','texture_psm','palette_psm','atlas_width','atlas_height','primitive','tfx','tcc','colclamp','pabe','fba','dthe','tex1','test','alpha'):
        ctx=context();setattr(ctx,field,getattr(ctx,field)^1);reject(fan,cell,ctx,4)
    for index,field,k,value in((11,'xyz',0,0),(3,'stq',2,0.5),(7,'stq',0,float('nan')),(2,'stq',1,0.12345),(1,'xyz',0,65536),(8,'rgba',3,256),(4,'stq',0,17),(3,'xyz',3,1)):
        f=clone(fan);getattr(f.vertex[index],field)[k]=value;reject(f,cell,context(),5)
    for field in('gif_tag','gif_registers','clamp'):
        f=clone(fan);setattr(f,field,getattr(f,field)^1);reject(f,cell,context(),5)
    for field,value,kind in(('packed',0,1),('palette',0,1),('packed_bytes',15,2),('palette_bytes',63,2),('width',9,3),('height',5,3),('glyph_width',0,3),('glyph_height',123,3),('atlas_x',127,3),('atlas_y',127,3)):
        c=clone(cell);setattr(c,field,value);reject(fan,c,context(),kind)
    for mutate,kind in((lambda t,b:setattr(t,'bytes',4095),2),(lambda t,b:setattr(t,'stride_bytes',127),1),(lambda t,b:setattr(t,'width',2049),1),(lambda t,b:setattr(t,'data',0),1)):
        reject(fan,cell,context(),kind,mutate)
    # Owned range overflow and writable/input alias rejection.
    c=clone(cell);c.packed=(1<<(C.sizeof(PTR)*8))-8;c.packed_bytes=16;reject(fan,c,context(),1)
    for obj in(cell,context(),fan):
        before=bytes(obj);t=Target(C.addressof(obj),8192,1,1,4);r=Result();d.raster_draw(C.byref(fan),C.byref(cell),C.byref(obj)if isinstance(obj,Context)else C.byref(context()),C.byref(t),C.byref(r));assert r.status==1 and bytes(obj)==before;rejects+=1;checks+=2
    for address in(cell.packed,cell.palette):
        t=Target(address,4,1,1,4);r=Result();d.raster_draw(C.byref(fan),C.byref(cell),C.byref(context()),C.byref(t),C.byref(r));assert r.status==1;rejects+=1;checks+=1
    # Source-font preview is an authored layout of recovered glyphs, not NTGUI UI.
    raw=(HERE.parent/'font_recovery/assets/JAPANESE.PF').read_bytes();owned=C.create_string_buffer(raw);image=(U8*(320*112*4))(*([24,37,61,255]*(320*112)));target=Target(C.addressof(image),len(image),320,112,1280)
    for row,text in enumerate(('Network Settings','Add Setting','Test Connection ')):
        x=12.0
        for code in map(ord,text):
            p=(U8*1024)();palette=(U8*64)();c=Cell();f=Fan();color=(U8*4)(128,128,128,255)
            assert d.raster_source_glyph(owned,len(raw),code,0,p,1024,palette,color,x,float(29+row*31),0.68,C.byref(c),C.byref(f))==0
            r=Result();ctx=context(320,112,tuple(color));d.raster_draw(C.byref(f),C.byref(c),C.byref(ctx),C.byref(target),C.byref(r));assert r.status==0;x=f.position[0]
    rgba=bytes(image);rgb=bytes(v for i,v in enumerate(rgba)if i%4!=3);(HERE/'host/source_font_model.ppm').write_bytes(b'P6\n320 112\n255\n'+rgb)
    try:
        from PIL import Image
        Image.frombytes('RGB',(320,112),rgb).save(HERE/'host/source_font_model.png')
    except ImportError:pass
    assert all(Path(p).exists()and sha(Path(p))==s for p,s in frozen.items());assert all(sha(HERE/p)==s for p,s in pins.items())
    report=dict(status='passed',classification='Authored exact-rational raster model and material arithmetic fixtures; no original GS execution, no PS2/Xbox framebuffer equivalence.',shade_cases=len(shade_cases),reference_sse2_shade_cases=len(shade_cases),reference_sse2_filter_cases=lane_filter_cases,filter_cases=sample_cases,raster_cases=raster_cases,real_font_raster_cases=real_cases,rejection_cases=rejects,compared_bytes_and_values=checks,model_pixel_writes=pixels,fonts=fonts,source_pins=pins,required_source_pins=required,reference_commit=manifest['commit'],reference_pins=reference_pins,frozen_files_preserved=len(frozen),frozen_inputs=frozen,preview_sha256=sha(HERE/'host/source_font_model.ppm'),limitations=['Integer-position top-left coverage model checked against independent rational scanline fixtures, not original GS edge precision.','Source integer-texel ST vertices interpolated by exact rational arithmetic and truncated to16.16; actual GS lane/gradient rounding unproved.','Actual font upload and geometry already had original-instruction tests; these pixel tests do not rerun original code.','SSE2 tests independently formulate the pinned reference lane operations; not a compiled complete PCSX2 GS pipeline.','No GS cache/CLUT residency, widget tree, scanout, runtime integration, emulator or target execution.'])
    (HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='frozen_inputs'},indent=2))
if __name__=='__main__':main()
