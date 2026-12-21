"""Independent scalar/vector/lane GS-model checks, separate from source proof."""
from pathlib import Path
from fractions import Fraction
import ctypes as C,hashlib,json,math,os,random,subprocess
import numpy as np
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];OLD=HERE.parent/'background_raster_native'
U8=C.c_uint8;U32=C.c_uint32;U64=C.c_uint64;PTR=C.c_void_p
SIZE=640*448*4
class Color(C.Structure):_fields_=[('c',U8*4)]
class Source(C.Structure):_fields_=[('data',PTR),('bytes',C.c_size_t)]
class Target(C.Structure):_fields_=[('data',PTR),('bytes',C.c_size_t)]+[(n,U32)for n in('width','height','stride_bytes')]
class Context(C.Structure):_fields_=[(n,U32)for n in('origin_x16','origin_y16','bitmap_origin_x16','bitmap_origin_y16','field_offset','left','top','right','bottom','opacity','background_alpha','phase','frame_psm','frame_mask','colclamp','dthe','pabe','fba','primitive')]+[(n,U64)for n in('texture0','texture1','clamp','test','alpha')]
class Result(C.Structure):_fields_=[(n,U32)for n in('status','strips_considered','clipped_strips','triangles')]+[('pixels_written',U64)]
class Sample(C.Structure):_fields_=[('status',U32),('color',Color)]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def context():
    c=Context();c.origin_x16=c.bitmap_origin_x16=0x6c00;c.origin_y16=c.bitmap_origin_y16=0x7200
    c.right=639;c.bottom=447;c.opacity=255;c.phase=c.colclamp=1;c.primitive=0x15c
    c.texture0=0x20061405a802b000;c.texture1=0x1000000061;c.clamp=0x3fc003fc005;c.test=13;c.alpha=0x8000000044
    return c
def clone(c):return type(c).from_buffer_copy(bytes(c))
def shade(t,c,d):
    source=[min(255,x*y//128)for x,y in zip(t,c)]
    if source[3]==0:return tuple(d)
    return tuple([max(0,min(255,z+(source[k]-z)*source[3]//128))for k,z in enumerate(d[:3])]+[source[3]])
def sampled(raw,strip,u,v):
    if strip>=8:return 5,(0,0,0,0)
    x,xf=divmod(u-32768,65536);y,yf=divmod(v-32768,65536);xf//=4096;yf//=4096
    coords=[(min(1023,max(0,x+dx)),min(63,max(0,y+dy)))for dy in(0,1)for dx in(0,1)]
    if any(a>=640 or b>=56 for a,b in coords):return 6,(0,0,0,0)
    taps=[raw[(strip*56*640+b*640+a)*4:(strip*56*640+b*640+a)*4+4]for a,b in coords]
    top=[((16-xf)*a+xf*b)//16 for a,b in zip(taps[0],taps[1])]
    bottom=[((16-xf)*a+xf*b)//16 for a,b in zip(taps[2],taps[3])]
    return 0,tuple(((16-yf)*a+yf*b)//16 for a,b in zip(top,bottom))
def reference_frame(raw,ctx,w,h,stride,initial,offset):
    # Independent whole-frame array formulation. It never traverses native
    # strip rectangles or calls the native scalar filter/edge functions.
    image=np.frombuffer(raw,dtype=np.uint8).reshape(8,56,640,4).astype(np.int32)
    x=np.arange(w);y=np.arange(h);s=y//56;ly=y%56
    a=image[s[:,None],np.maximum(0,ly-1)[:,None],np.maximum(0,x-1)[None,:]]
    b=image[s[:,None],np.maximum(0,ly-1)[:,None],x[None,:]]
    c=image[s[:,None],ly[:,None],np.maximum(0,x-1)[None,:]]
    d=image[s[:,None],ly[:,None],x[None,:]]
    # Initial UVs are exactly integral: all four-bit fractions equal8. Retain
    # both independent rounding stages; one average of four taps is different.
    filtered=((a+b)//2+(c+d)//2)//2
    current=np.array([64,64,64,128*ctx.opacity//255],dtype=np.int32)
    source=np.minimum(255,filtered*current//128)
    out=bytearray(initial);target=np.ndarray((h,w,4),dtype=np.uint8,buffer=out,offset=offset,strides=(stride,4,1))
    old=target.astype(np.int32);result=np.empty_like(old)
    result[:,:,:3]=np.clip(old[:,:,:3]+(source[:,:,:3]-old[:,:,:3])*source[:,:,3,None]//128,0,255);result[:,:,3]=source[:,:,3]
    mask=(x[None,:]>=ctx.left)&(x[None,:]<=ctx.right)&(y[:,None]>=ctx.top)&(y[:,None]<=ctx.bottom)
    mask &= source[:,:,3]>0 # TEST 0x0d ATST6 is strict GREATER, AFAIL0 KEEP.
    target[mask]=result[mask];return out,int(mask.sum())
def native():
    host=HERE/'host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    lanes=HERE.parent/'font_raster_native/reference_lanes.cpp';assert sha(lanes)=='2c733aa0f6d21bf278bef87c23634fad9924acebf0be1919e59b332826b8f197'
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fstack-usage','-static-libgcc','-static-libstdc++','-shared',str(HERE/'raster.cpp'),str(HERE/'bridge.cpp'),str(lanes),'-o',str(host/'background.dll')]
    p=subprocess.run(cmd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(host/'compile.log').write_text(p.stdout);p.check_returncode()
    dll=C.CDLL(str(host/'background.dll'));dll.background_draw.argtypes=[PTR]*4;dll.background_sample.argtypes=[PTR,U32,C.c_int32,C.c_int32,PTR];dll.background_shade.argtypes=[PTR,PTR,C.c_size_t]
    dll.raster_reference_shade.argtypes=[PTR,PTR,C.c_size_t];dll.raster_reference_filter.argtypes=[PTR,U32,U32,PTR]
    return dll
def coverage_proof():
    proof=json.loads((HERE.parent/'background_widget_contract/verification.json').read_text());total=0
    counts=np.zeros((448,640),dtype=np.uint8)
    for row in proof['initial_geometry']:
        vs=row['xyz_xy_12_4']
        for indices in((0,1,2),(2,1,3)):
            points=[vs[n]for n in indices]
            for y in range(448):
                hits=[]
                for (x0,y0),(x1,y1)in zip(points,points[1:]+points[:1]):
                    if min(y0,y1)<=16*y<max(y0,y1):hits.append(Fraction(x0,16)+Fraction((16*y-y0)*(x1-x0),16*(y1-y0)))
                if len(hits)>1:
                    left=max(0,math.ceil(min(hits)));right=min(640,math.ceil(max(hits)))
                    counts[y,left:right]+=1;total+=max(0,right-left)
    assert np.all(counts==1)and total==640*448
    return total
def main():
    folders=('background_widget_contract','background_native','font_raster_native','background_raster_native')
    frozen={str(p):sha(p)for folder in folders for p in(HERE.parent/folder).rglob('*')if p.is_file()and '__pycache__'not in str(p)}
    proof=json.loads((OLD/'context_verification.json').read_text());assert proof['status']=='passed'and proof['mismatches']==0
    lanes=HERE.parent/'font_raster_native/reference_lanes.cpp';d=native();rng=random.Random(0x15e3ec);checks=0
    # Exhaustive initial material variation across every texel gray and opacity;
    # distinct destination channels exercise negative signed blend intermediates.
    fixtures=[bytes((t,t,t,255,64,64,64,128*o//255,t^0x55,255-t,(t*73)&255,o))for t in range(256)for o in range(256)]
    fixtures +=[bytes(rng.randrange(256)for _ in range(12))for _ in range(32768)]
    raw=b''.join(fixtures);buf=C.create_string_buffer(raw);out=(U8*(len(fixtures)*4))();ref=(U8*len(out))()
    d.background_shade(buf,out,len(fixtures));d.raster_reference_shade(buf,ref,len(fixtures))
    # The pinned SSE2 helper covers modulation/blend only. Apply the independent
    # GS alpha-test predicate to its result, preserving all destination channels.
    for i,f in enumerate(fixtures):
        if (f[3]*f[7])>>7==0:
            for k in range(4):ref[4*i+k]=f[8+k]
    assert bytes(out)==bytes(ref)
    for i,f in enumerate(fixtures):assert tuple(out[4*i:4*i+4])==shade(f[:4],f[4:8],f[8:]);checks+=8
    assert shade((17,35,67,255),(64,64,64,128),(0,0,0,99))==(15,33,65,255)
    # Authored RGBA test image has deliberately different neighboring strips,
    # colors, and alpha. These bytes are never presented as original art.
    y,x=np.indices((448,640));synthetic=np.stack(((x*13+y*7)%256,(x^y)%256,(x*3+y*41)%256,(x*37+y*19)%256),axis=2).astype(np.uint8).tobytes()
    source_buffer=C.create_string_buffer(synthetic);source=Source(C.addressof(source_buffer),len(synthetic));sample_cases=0
    coords=[(32768+100*65536+fx*4096+eps,32768+22*65536+fy*4096)for fx in range(16)for fy in range(16)for eps in(-1,0,1,4095)]
    coords +=[(u,v)for u in(-(1<<31),-1,0,639*65536,639*65536+32767,639*65536+32768,640*65536,(1<<31)-1)for v in(-(1<<31),-1,0,55*65536,55*65536+32768,56*65536,(1<<31)-1)]
    coords +=[(rng.randrange(-65536,642*65536),rng.randrange(-65536,58*65536))for _ in range(4096)]
    for i,(u,v)in enumerate(coords):
        strip=i%8;s=Sample();d.background_sample(C.byref(source),strip,u,v,C.byref(s));status,color=sampled(synthetic,strip,u,v)
        assert s.status==status and tuple(s.color.c)==color,(strip,u,v,s.status,status,tuple(s.color.c),color);sample_cases+=1;checks+=5
    filter_cases=0
    for fx in range(16):
        for fy in range(16):
            taps=b''.join(synthetic[(2*56*640+(22+dy)*640+100+dx)*4:(2*56*640+(22+dy)*640+100+dx)*4+4]for dy in(0,1)for dx in(0,1))
            given=C.create_string_buffer(taps);got=(U8*4)();s=Sample();d.raster_reference_filter(given,fx,fy,got)
            d.background_sample(C.byref(source),2,32768+100*65536+fx*4096,32768+22*65536+fy*4096,C.byref(s));assert s.status==0 and bytes(got)==bytes(s.color.c);filter_cases+=1;checks+=5
    compared_pixels=coverage_proof();checks+=compared_pixels
    frame_cases=pixel_writes=0;preview=None
    def compare(raw,ctx,w=640,h=448,fill=None,offset=1):
        nonlocal checks,frame_cases,pixel_writes
        owned=C.create_string_buffer(raw);src=Source(C.addressof(owned),len(raw));stride=w*4+13;required=(h-1)*stride+w*4
        initial=bytes((np.arange(stride*h+offset+64,dtype=np.uint32)*37+11).astype(np.uint8))if fill is None else bytes([fill])*(stride*h+offset+64)
        b=(U8*len(initial)).from_buffer_copy(initial);t=Target(C.addressof(b)+offset,required,w,h,stride);r=Result()
        d.background_draw(C.byref(src),C.byref(ctx),C.byref(t),C.byref(r));assert r.status==0,r.status
        expected,writes=reference_frame(raw,ctx,w,h,stride,initial,offset);assert bytes(b)==expected
        clipped=sum(not(ctx.left<=ctx.right and ctx.top<=ctx.bottom and ctx.left<min(w,ctx.right+1)and max(ctx.top,k*56)<min(h,ctx.bottom+1,(k+1)*56))for k in range(8))+1
        assert(r.strips_considered,r.clipped_strips,r.triangles,r.pixels_written)==(9,clipped,18,writes)
        assert C.string_at(src.data,src.bytes)==raw
        checks+=len(b)+5;frame_cases+=1;pixel_writes+=writes
        return b,stride,offset
    for opacity in(0,1,2,63,127,128,129,254,255):
        c=context();c.opacity=opacity;compare(synthetic,c)
    for bounds in((0,0,0,0),(639,447,639,447),(1,55,2,57),(0,56,639,56),(17,22,300,420),(600,400,12,2)):
        c=context();c.left,c.top,c.right,c.bottom=bounds;compare(synthetic,c)
    for _ in range(40):
        c=context();c.left=rng.randrange(640);c.right=rng.randrange(640);c.top=rng.randrange(448);c.bottom=rng.randrange(448);c.opacity=rng.randrange(256);c.phase=rng.randrange(2)
        compare(synthetic,c,rng.randrange(1,641),rng.randrange(1,449))
    original=HERE.parent/'background_native/host/BG.rgba';assert sha(original)=='9565485325da90e619f3d1b92e33a1eb70ac94dda55067d0a26a478bf3c82ed2';art=original.read_bytes()
    for phase in(0,1):
        c=context();c.phase=phase;b,stride,off=compare(art,c,fill=0);pixels=np.ndarray((448,640,4),dtype=np.uint8,buffer=b,offset=off,strides=(stride,4,1)).copy().tobytes()
        if preview is not None:assert preview==pixels
        preview=pixels
    c=context();c.opacity=177;compare(art,c)
    rejects=0
    def reject(ctx,expected,mutate=None):
        nonlocal rejects,checks
        b=(U8*4096)(*([0xa5]*4096));t=Target(C.addressof(b),4096,16,16,64);src=clone(source)
        if mutate:mutate(src,t,b)
        before=bytes(b);before_source=C.string_at(source.data,source.bytes);r=Result();d.background_draw(C.byref(src),C.byref(ctx),C.byref(t),C.byref(r))
        assert r.status==expected and r.pixels_written==0 and bytes(b)==before and C.string_at(source.data,source.bytes)==before_source,(r.status,expected)
        rejects+=1;checks+=len(b)+2
    for field in('origin_x16','origin_y16','bitmap_origin_x16','bitmap_origin_y16','field_offset','background_alpha','frame_psm','frame_mask','colclamp','dthe','pabe','fba','primitive','texture0','texture1','clamp','test','alpha'):
        c=context();setattr(c,field,getattr(c,field)^1);reject(c,3)
    for field,value in(('left',640),('right',640),('top',448),('bottom',448),('opacity',256)):
        c=context();setattr(c,field,value);reject(c,3)
    c=context();c.phase=2;reject(c,4)
    for mut,status in((lambda s,t,b:setattr(s,'data',None),1),(lambda s,t,b:setattr(s,'bytes',SIZE-1),2),(lambda s,t,b:setattr(s,'data',(1<<(8*C.sizeof(PTR)))-16),1),(lambda s,t,b:setattr(t,'data',None),1),(lambda s,t,b:setattr(t,'width',0),1),(lambda s,t,b:setattr(t,'height',0),1),(lambda s,t,b:setattr(t,'width',641),1),(lambda s,t,b:setattr(t,'height',449),1),(lambda s,t,b:setattr(t,'stride_bytes',63),1),(lambda s,t,b:setattr(t,'bytes',1023),2),(lambda s,t,b:setattr(t,'stride_bytes',0xffffffff),2),(lambda s,t,b:setattr(t,'data',s.data),1),(lambda s,t,b:(setattr(t,'data',C.addressof(s)),setattr(t,'width',1),setattr(t,'height',1),setattr(t,'bytes',4)),1),(lambda s,t,b:(setattr(t,'data',C.addressof(t)),setattr(t,'width',1),setattr(t,'height',1),setattr(t,'bytes',4)),1)):
        reject(context(),status,mut)
    c=context();reject(c,1,lambda s,t,b:(setattr(t,'data',C.addressof(c)),setattr(t,'width',1),setattr(t,'height',1),setattr(t,'bytes',4)))
    sample_rejects=0
    for strip,u,v,status in((8,0,0,5),(0xffffffff,0,0,5),(7,640*65536,0,6),(7,0,56*65536,6)):
        s=Sample();d.background_sample(C.byref(source),strip,u,v,C.byref(s));assert s.status==status and bytes(s.color.c)==bytes(4);sample_rejects+=1
    from PIL import Image
    (HERE/'host/source_background_model.rgba').write_bytes(preview);Image.frombytes('RGBA',(640,448),preview).save(HERE/'host/source_background_model.png')
    assert all(sha(Path(p))==digest for p,digest in frozen.items())
    paths=[Path(__file__),HERE/'raster.hpp',HERE/'raster.cpp',HERE/'bridge.cpp',OLD/'recover_context.py',OLD/'context_verification.json',lanes,original,HERE.parent/'background_widget_contract/source_evidence.json',HERE.parent/'background_widget_contract/verification.json',HERE.parent/'background_widget_contract/gs_reference_evidence.json']
    refs=ROOT/'native_prototype/frontend_iteration5/gs_source/references';manifest=json.loads((refs/'manifest.json').read_text());reference_pins={}
    for name in('GSDrawScanline.cpp','GSRasterizer.cpp','GSRegs.h','GSVector4i.h','GSRendererSW.cpp'):
        digest=next(r['sha256']for r in manifest['files']if r['file']==name);assert sha(refs/name)==digest;reference_pins[name]=digest
    report=dict(status='passed',shade_cases=len(fixtures),shade_sse2_cases=len(fixtures),sample_cases=sample_cases,filter_sse2_cases=filter_cases,coverage_pixels=compared_pixels,frame_cases=frame_cases,pixel_writes=pixel_writes,rejections=rejects,sample_rejections=sample_rejects,compared_bytes_or_values=checks,mismatches=0,frozen_files_unchanged=len(frozen),preview_sha256=hashlib.sha256(preview).hexdigest(),source_pins={str(p.relative_to(ROOT)):sha(p)for p in paths},reference_pins=reference_pins,
        limits='Native model versus independent weighted filter, vectorized whole-frame and compiled SSE2 lane formulations. Original context/geometry proof is separate. No complete GS software pipeline, PS2 framebuffer, GPU gradients, live widget tree, emulator execution or performance equivalence.')
    (HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','reference_pins')},indent=2))
if __name__=='__main__':main()
