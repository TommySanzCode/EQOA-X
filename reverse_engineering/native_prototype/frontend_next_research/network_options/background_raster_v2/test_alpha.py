"""Regression for actual TEST=0x0d GREATER/KEEP, including destination alpha."""
from pathlib import Path
import ctypes as C,hashlib,json,re,sys
sys.dont_write_bytecode=True
import test_raster as r
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    refs=ROOT/'native_prototype/frontend_iteration5/gs_source/references';manifest=json.loads((refs/'manifest.json').read_text())
    row=next(x for x in manifest['files'] if x['file']=='GSRegs.h');assert sha(refs/'GSRegs.h')==row['sha256']
    text=(refs/'GSRegs.h').read_text();value=lambda name:int(re.search(r'\b'+name+r'\s*=\s*(\d+)',text).group(1))
    assert value('ATST_GREATER')==6 and value('ATST_GEQUAL')==5 and value('AFAIL_KEEP')==0
    assert re.search(r'u32 ATE\s*:\s*1;\s*u32 ATST\s*:\s*3;\s*u32 AREF\s*:\s*8;\s*u32 AFAIL\s*:\s*2;',text)
    register=13;assert (register&1,(register>>1)&7,(register>>4)&255,(register>>12)&3)==(1,6,0,0)
    d=r.native();old=C.CDLL(str(HERE.parent/'background_raster_native/host/background.dll'))
    old.background_shade.argtypes=[C.c_void_p,C.c_void_p,C.c_size_t]
    fixtures=bytes(v for ta in range(256) for ca in range(256) for v in (17,65,211,ta,64,64,64,ca,29,103,227,173))
    inp=C.create_string_buffer(fixtures);actual=(r.U8*(65536*4))();prior=(r.U8*len(actual))()
    d.background_shade(inp,actual,65536);old.background_shade(inp,prior,65536)
    rejected=0;prior_mismatches=0
    for ta in range(256):
        for ca in range(256):
            i=ta*256+ca
            if (ta*ca)>>7==0:
                assert tuple(actual[i*4:i*4+4])==(29,103,227,173)
                assert tuple(prior[i*4:i*4+4])==(29,103,227,0)
                rejected+=1;prior_mismatches+=1
            else:assert actual[i*4:i*4+4]==prior[i*4:i*4+4]
    art=(HERE.parent/'background_native/host/BG.rgba').read_bytes();source_buf=C.create_string_buffer(art)
    source=r.Source(C.addressof(source_buf),len(art));frame_results=[]
    for opacity in(0,1,2):
        before=bytes((17,93,151,237))*(640*448);out=(r.U8*len(before)).from_buffer_copy(before)
        target=r.Target(C.addressof(out),len(out),640,448,2560);ctx=r.context();ctx.opacity=opacity;result=r.Result()
        d.background_draw(C.byref(source),C.byref(ctx),C.byref(target),C.byref(result));assert result.status==0
        if opacity<2:assert bytes(out)==before and result.pixels_written==0
        else:assert result.pixels_written==640*448 and bytes(out)!=before
        frame_results.append(dict(opacity=opacity,pixels_written=result.pixels_written,entire_destination_preserved=bytes(out)==before,sha256=sha_bytes(out)))
    report=dict(status='passed',register=register,ate=1,atst=6,comparison='source alpha > 0',afail=0,failure='preserve entire destination RGBA',
        primary_reference=row,reference_manifest_sha256=sha(refs/'manifest.json'),shade_cases=65536,alpha_rejected=rejected,
        preserved_v1_regression_demonstrated=prior_mismatches,frames=frame_results,
        source_pins={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),HERE/'raster.cpp',HERE/'raster.hpp',HERE/'test_raster.py',refs/'GSRegs.h',refs/'manifest.json',HERE.parent/'background_raster_native/host/background.dll']},
        limits='Register decoding and independent alpha predicate tested against actual native v1/v2 outputs. This corrects the prior model; it is not original PS2 framebuffer proof.')
    (HERE/'alpha_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in('source_pins','primary_reference')},indent=2))
def sha_bytes(data):return hashlib.sha256(bytes(data)).hexdigest()
if __name__=='__main__':main()
