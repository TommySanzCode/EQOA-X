"""Decode bounded front-end candidate assets using unchanged existing readers.

Original PNGs are format decodes, not edited artwork. Contact sheets are labeled
inspection composites and are not shipped as recovered original textures.
"""
from pathlib import Path
import collections,hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
MENU=HERE.parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
from mesh_decoder import decode_surface
from character_texture_decoder import verify_png
from font_decoder import parse_font,write_examples
from PIL import Image,ImageDraw,ImageFont
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):p.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
protected=[ROOT/'asset_research'/n for n in ('asset_archive.py','mesh_decoder.py','character_texture_decoder.py','font_decoder.py','font_report.json','font_examples/arial_atlas.png')]
pins={str(p):sha(p) for p in protected}
report={'archives':[],'unsupported':[],'interpretation':[
    'Indexed8 pixels expanded through the unchanged existing decoder using source palette byte order as RGBA.',
    'No recoloring, PS2 icon replacement, alpha remapping, cropping or resampling is applied to exported original textures.',
    'Labeled contact sheets are inspection composites only; visual roles remain to be identified by inspection.']}
pixels=0
for stem in ('ui','statui'):
    directory=MENU/'assets'/stem;directory.mkdir(parents=True,exist_ok=True)
    logical='/DATA2/'+stem.upper()+'.CSF'
    with open_asset(logical) as (reader,roots,source):
        surfaces=[]
        for n in (n for root in roots for n in root.walk() if n.kind==0x1000):
            ident,w,h,fmt,mips=struct.unpack('<I4i',reader.read(n.payload_offset,20))
            if fmt!=1:
                report['unsupported'].append({'archive':logical,'object_offset':n.offset,'resource_hex':f'{ident:08x}','width':w,'height':h,'format':fmt});continue
            assert 0<w<=512 and 0<h<=512 and 0<mips<=10
            pixels+=w*h
            assert pixels*4<=12*1024*1024
            decoded=decode_surface(n,reader,directory)
            decoded['source_archive']=logical;decoded['payload_sha256']=hashlib.sha256(n.payload(reader)).hexdigest()
            for mip in decoded['mipmaps']:
                path=directory/mip['png'];mip.update(verify_png(path,mip['width'],mip['height']));mip['path']=str(path)
            surfaces.append(decoded)
        report['archives'].append({'name':stem,'source':source,'surfaces':surfaces})
    columns=4 if stem=='statui' else 8
    cw,ch=(270,298) if stem=='statui' else (160,166)
    sheet=Image.new('RGB',(columns*cw,((len(surfaces)+columns-1)//columns)*ch),(22,27,33));draw=ImageDraw.Draw(sheet)
    for i,s in enumerate(surfaces):
        image=Image.open(directory/s['mipmaps'][0]['png']).convert('RGBA')
        limit=(cw-14,ch-44);scale=min(limit[0]/image.width,limit[1]/image.height,2)
        size=(max(1,int(image.width*scale)),max(1,int(image.height*scale)))
        preview=image.resize(size,Image.Resampling.NEAREST)
        x=(i%columns)*cw;y=(i//columns)*ch
        for yy in range(y+30,y+ch-6,12):
            for xx in range(x+6,x+cw-6,12):draw.rectangle((xx,yy,min(xx+11,x+cw-7),min(yy+11,y+ch-7)),fill=(55,61,68) if ((xx-x)//12+(yy-y)//12)%2 else (32,37,43))
        sheet.paste(preview,(x+(cw-size[0])//2,y+32),preview)
        draw.text((x+6,y+4),f'{s["resource_id"]:08x}   {s["width"]}x{s["height"]}',fill=(240,240,240))
        draw.text((x+6,y+17),f'object {s["object_offset"]:x}',fill=(169,182,195))
    path=HERE/f'{stem}_contact_sheet.png';sheet.save(path)
    report['archives'][-1]['contact_sheet']={'path':str(path),'sha256':sha(path),'width':sheet.width,'height':sheet.height}
with open_asset('/DATA2/ARIALUI.CSF') as (reader,roots,source):
    data=reader.read(0,reader.size)
    try:
        font,payloads=parse_font(data)
        directory=MENU/'assets'/'arialui';directory.mkdir(parents=True,exist_ok=True)
        write_examples(font,payloads,directory)
        # Atlas metadata from the old writer uses its old report-relative path;
        # write correct new metadata here without modifying any old artifacts.
        font['atlas']['path']=str(directory/'arial_atlas.png');font['sample']['path']=str(directory/'arial_sample.png')
        write(directory/'arialui_glyph_metrics.json',{'resource_id_hex':font['resource_id_hex'],'glyph_height':font['glyph_height'],
              'atlas':font['atlas'],'palette_rgba_bytes':font['palette_rgba_bytes'],'glyphs':font['glyphs']})
        report['font']={'source':source,'logical_sha256':hashlib.sha256(data).hexdigest(),'font':font}
    except ValueError as e:report['font']={'source':source,'error':str(e),'logical_sha256':hashlib.sha256(data).hexdigest()}
for path,digest in pins.items():assert sha(Path(path))==digest,path
report['protected_files_sha256']=pins;report['base_level_decoded_pixels']=pixels
write(HERE/'decoded_assets.json',report)
print(json.dumps({'surfaces':[(r['name'],len(r['surfaces'])) for r in report['archives']],
    'font':report['font'].get('error') or {k:report['font']['font'][k] for k in ('resource_id_hex','glyph_count','glyph_height','maximum_glyph_width')},
    'unsupported':report['unsupported'],'base_level_decoded_pixels':pixels}))
