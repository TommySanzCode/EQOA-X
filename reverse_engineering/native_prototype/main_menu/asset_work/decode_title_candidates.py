"""Optional bounded SETUP/ADDART texture decode, separate from runtime choices."""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
from mesh_decoder import decode_surface
from character_texture_decoder import verify_png
from PIL import Image,ImageDraw
report={'archives':[],'unsupported':[],'scope':'Only indexed8 surface objects decoded; animation streams and unsupported indexed4 surface deliberately left unparsed.'}
for stem in ('setup','addart'):
    output=HERE.parent/'assets'/stem;output.mkdir(parents=True,exist_ok=True)
    with open_asset('/DATA2/'+stem.upper()+'.CSF') as (reader,roots,source):
        decoded=[]
        for node in (n for r in roots for n in r.walk() if n.kind==0x1000):
            rid,w,h,fmt,mips=struct.unpack('<I4i',reader.read(node.payload_offset,20))
            assert 0<w<=512 and 0<h<=512 and 0<mips<=10
            if fmt!=1:
                report['unsupported'].append({'archive':source['iso_path'],'resource_hex':f'{rid:08x}','format':fmt,'width':w,'height':h});continue
            surface=decode_surface(node,reader,output)
            for mip in surface['mipmaps']:
                mip.update(verify_png(output/mip['png'],mip['width'],mip['height']))
            decoded.append(surface)
        sheet=Image.new('RGB',(4*270,((len(decoded)+3)//4)*298),(22,27,33));draw=ImageDraw.Draw(sheet)
        for i,s in enumerate(decoded):
            im=Image.open(output/s['mipmaps'][0]['png']).convert('RGBA');im.thumbnail((256,256),Image.Resampling.NEAREST)
            x=(i%4)*270;y=(i//4)*298
            draw.text((x+7,y+4),f'{s["resource_id"]:08x}  {s["width"]}x{s["height"]}',fill=(245,245,245))
            sheet.paste(im,(x+(270-im.width)//2,y+28),im)
        sheetpath=HERE/(stem+'_contact_sheet.png');sheet.save(sheetpath)
        report['archives'].append({'name':stem,'source':source,'surfaces':decoded,'contact_sheet':str(sheetpath)})
(HERE/'title_decoded_assets.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'surfaces':[(r['name'],len(r['surfaces'])) for r in report['archives']],'unsupported':report['unsupported']}))
