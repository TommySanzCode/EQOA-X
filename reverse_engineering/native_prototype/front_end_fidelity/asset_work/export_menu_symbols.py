"""Recover original selected-word rows and arrow source pixels, without art edits."""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];OUT=HERE.parent/'assets'/'ui'
OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
from PIL import Image
def sha(data):return hashlib.sha256(data).hexdigest()
inv=json.loads((ROOT/'iso_inventory.json').read_text(encoding='utf-8-sig'))
def iso(path):
    e=next(e for e in inv['entries'] if e['path']==path);assert e['size']<128*1024
    with Path(inv['source']).open('rb') as f:f.seek(e['offset']);d=f.read(e['size'])
    assert len(d)==e['size'];return e,d
entry,raw=iso('/DATA/WORDS.TXT');lines=raw.decode('utf-8-sig').splitlines()
words={'source':entry,'sha256':sha(raw),'basis':'VIUI::GetString 0x8c0408 indexes ID-1; SETUP+0x148b8 passes IDs below.',
       'selected':[{'id':i,'id_hex':hex(i),'physical_line_1_based':i,'text':lines[i-1]} for i in (0x316,0x663,0x1a6)]}
(HERE/'menu_words.json').write_text(json.dumps(words,indent=2)+'\n')
entry,raw=iso('/DATA/TEXTURES.TXT');text=raw.decode('utf-16') if raw[:2] in (b'\xff\xfe',b'\xfe\xff') else raw.decode('utf-8-sig')
support=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()
names=text.splitlines();name=names[0].split('\t')[0]
format_bytes=support[0x109460:support.index(b'\0',0x109460)]
resource_name=format_bytes.decode('ascii')%name;rid=0
for c in resource_name.encode('ascii'):rid=(rid*131+c)&0xffffffff
with open_asset('/DATA2/UI.CSF') as (reader,roots,archive):
    selected=[]
    for n in (n for r in roots for n in r.walk() if n.kind==0x1000):
        p=n.payload(reader)
        if struct.unpack_from('<I',p)[0]!=rid:continue
        actual,w,h,fmt,mips,pc=struct.unpack_from('<I5i',p);assert fmt==1 and mips==1
        palette=p[24:24+4*pc];pos=24+4*pc;stride=struct.unpack_from('<i',p,pos)[0];pos+=4
        indexes=b''.join(p[pos+y*stride:pos+y*stride+w] for y in range(h))
        rgba=b''.join(palette[4*i:4*i+4] for i in indexes)
        for i in (0x58,0x59):
            off=0x109df8+36*i;rec=list(struct.unpack_from('<9I',support,off));assert rec[0]==i and rec[1]==1
            x,y,sw,sh=rec[2:6];assert x+sw<=w and y+sh<=h
            # Exact source rectangle copy: no resampling, recoloring, or painted pixels.
            crop=b''.join(rgba[((y+j)*w+x)*4:((y+j)*w+x+sw)*4] for j in range(sh))
            fn=OUT/f'arrow_{i:02x}.rgba';fn.write_bytes(crop)
            png=OUT/f'arrow_{i:02x}.png';Image.frombytes('RGBA',(sw,sh),crop).save(png)
            selected.append({'ui_texture_id':i,'source_record_offset_hex':hex(off),'source_record_words':rec,'rect_xywh':[x,y,sw,sh],
                             'rgba_sha256':sha(crop),'rgba_file':str(fn.relative_to(HERE.parent)),'png_file':str(png.relative_to(HERE.parent))})
        report={'texture_name_source':entry,'texture_name_source_sha256':sha(raw),'name_table_id':1,'name':name,'resource_name':resource_name,'resource_hex':f'{rid:08x}',
                'resource_name_basis':'VIHashResourceID_Icon 0x8bf038 formats SUPPORT+0x109460 with localized texture name, then VIHashResourceID.',
                'archive':archive,'surface_payload_offset':n.payload_offset,'surface_payload_sha256':sha(p),'dimensions':[w,h],
                'arrow_records':selected,'notes':['Only original arrow source rectangles are exported. Other UI.CSF graphics, including PS2 prompt artwork, are not exported here.',
                'Original Blit flags, blend mode and pulse alpha remain renderer inputs; RGBA extraction alone does not establish PS2 blending equivalence.']}
        (HERE/'menu_arrows.json').write_text(json.dumps(report,indent=2)+'\n');break
    else:raise RuntimeError(f'UI texture {name} {rid:08x} not found')
print(json.dumps({'words':words['selected'],'texture_name':name,'resource_hex':f'{rid:08x}','arrows':selected},indent=2))
