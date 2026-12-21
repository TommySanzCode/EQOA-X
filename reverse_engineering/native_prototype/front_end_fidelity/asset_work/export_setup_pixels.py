"""Export original source indexes/palettes and verify the earlier decoded PNGs.

No sprite frames, screen positions or playback timing are inferred from pixels.
"""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];OUT=HERE.parent/'assets'/'setup'
OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
from PIL import Image
def sha(d):return hashlib.sha256(d).hexdigest()
mapping=json.loads((HERE/'setup_resource_map.json').read_text());byid={int(s['resource_hex'],16):s for s in mapping['surfaces']}
results=[]
with open_asset('/DATA2/SETUP.CSF') as (reader,roots,source):
    for n in (n for r in roots for n in r.walk() if n.kind==0x1000):
        raw=n.payload(reader);rid,w,h,fmt,mips,pc=struct.unpack_from('<I5i',raw);assert fmt==1 and mips==1
        palette=raw[24:24+pc*4];pos=24+pc*4;stride=struct.unpack_from('<i',raw,pos)[0];pos+=4
        assert 0<w<=512 and 0<h<=512 and w<=stride<=2048 and pos+stride*h==len(raw)
        indexes=b''.join(raw[pos+y*stride:pos+y*stride+w] for y in range(h));assert max(indexes)<pc
        rgba=b''.join(palette[4*i:4*i+4] for i in indexes)
        prior=ROOT/'native_prototype/main_menu/assets/setup'/f'texture_{rid:08x}_mip0.png'
        png=prior.read_bytes();im=Image.open(prior).convert('RGBA');assert im.size==(w,h) and im.tobytes()==rgba
        # Byte-for-byte copy into the new milestone after original ISO check.
        dest=OUT/prior.name;dest.write_bytes(png)
        ip=OUT/f'texture_{rid:08x}.i8';ip.write_bytes(indexes)
        pp=OUT/f'texture_{rid:08x}.palette.rgba';pp.write_bytes(palette)
        padding=rgba[-4:];coordinates=[(x,y) for y in range(h) for x in range(w) if rgba[(y*w+x)*4:(y*w+x+1)*4]!=padding]
        bounds=None if not coordinates else [min(p[0] for p in coordinates),min(p[1] for p in coordinates),max(p[0] for p in coordinates)+1,max(p[1] for p in coordinates)+1]
        results.append({'resource_hex':f'{rid:08x}','names':sorted({s['text'] for s in byid[rid]['observed_name_matches']}),
                        'width':w,'height':h,'source_stride':stride,'exported_index_stride':w,'palette_entries':pc,
                        'source_object_offset':n.offset,'source_payload_offset':n.payload_offset,'source_payload_sha256':sha(raw),
                        'logical_rgba_sha256':sha(rgba),'prior_png_exactly_matches_original_iso_rgba':True,
                        'non_final_pixel_color_bounds_exclusive':bounds,'final_pixel_rgba':list(padding),
                        'files':[{ 'path':str(p.relative_to(HERE.parent)), 'sha256':sha(p.read_bytes()),'bytes':p.stat().st_size } for p in (dest,ip,pp)]})
report={'archive':source,'surfaces':results,'notes':[
    'Original linear source palette order and palette alpha are retained. Indexed8 GS upload CLUT reordering is not applied to this logical texture export.',
    'Bounding boxes describe stored pixels only. They do not supply animation UV frames, draw coordinates, scale, blend flags, or playback timing.',
    'All earlier SETUP PNGs were independently compared against the original ISO before copying; no color or alpha mismatch found.']}
(HERE/'setup_pixels.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'surfaces':len(results),'all_prior_pngs_match_original':True,'backgrounds':[s for s in results if s['width']==512]},indent=2))
