"""Pack exact original indexed texture/glyph pixels into one native C++ unit.

Reads only the bounded SETUP, UI sheet1, and ARIALUI resources. No renderer,
resampling, recoloring, alpha transformation, or synthesized glyph is involved.
"""
from pathlib import Path
import hashlib,json,math,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
ASSETS=HERE/'assets';WORK=HERE/'asset_work'
ASSETS.mkdir(parents=True,exist_ok=True);WORK.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
from PIL import Image

def sha(data):return hashlib.sha256(data).hexdigest()
def file_record(p):return {'path':str(p.relative_to(HERE)),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}
def original_hash(text):
    h=0
    for ch in text.encode('ascii'):h=(h*131+ch)&0xffffffff
    return h
def emit_array(name,data):
    return 'static const std::uint8_t '+name+'[] = {\n'+''.join('    '+','.join(str(x) for x in data[i:i+32])+',\n' for i in range(0,len(data),32))+'};\n'

def main():
    sealed=ROOT/'native_prototype/front_end_fidelity'
    old_manifest=json.loads((sealed/'asset_work/asset_exports_manifest.json').read_text())
    def verify_sealed():
        for name,expected in old_manifest['files'].items():
            p=sealed/name;assert p.is_file() and sha(p.read_bytes())==expected,(name,'sealed asset changed')
    verify_sealed()
    expected_map=json.loads((sealed/'asset_work/setup_resource_map.json').read_text())
    expected={int(x['resource_hex'],16):x for x in expected_map['surfaces']}
    expected_pixels={int(x['resource_hex'],16):x for x in json.loads((sealed/'asset_work/setup_pixels.json').read_text())['surfaces']}
    arrow_meta=json.loads((sealed/'asset_work/menu_arrows.json').read_text())
    ui_rid=int(arrow_meta['resource_hex'],16);assert ui_rid==0xf8609d05
    inventory=json.loads((ROOT/'iso_inventory.json').read_text(encoding='utf-8-sig'))
    texture_names_entry=next(e for e in inventory['entries'] if e['path']=='/DATA/TEXTURES.TXT')
    assert texture_names_entry['size']<16384
    with Path(inventory['source']).open('rb') as stream:
        stream.seek(texture_names_entry['offset']);texture_names_bytes=stream.read(texture_names_entry['size'])
    texture_names_text=texture_names_bytes.decode('utf-16') if texture_names_bytes[:2] in (b'\xff\xfe',b'\xfe\xff') else texture_names_bytes.decode('utf-8-sig')
    texture_names=texture_names_text.splitlines()
    support=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()
    icon_format=support[0x109460:support.index(b'\0',0x109460)].decode('ascii')
    sprites=[]
    for i in range(252):
        off=0x109df8+36*i;words=list(struct.unpack_from('<9I',support,off));assert words[0]==i
        nameid=words[1];assert nameid<=len(texture_names)
        name=texture_names[nameid-1].split('\t')[0] if nameid else ''
        path=icon_format%name;alpha=struct.unpack('<f',struct.pack('<I',words[7]))[0];assert math.isfinite(alpha)
        sprites.append({'id':i,'texture_name_id':nameid,'texture_name':name,'resource_name':path,
                        'texture_hash':original_hash(path),'src_x':words[2],'src_y':words[3],
                        'width':words[4],'height':words[5],'blend':words[6],'alpha':alpha,'flags':words[8],
                        'source_record_offset':off,'source_record_words':words})
    (WORK/'ui_sprite_table.json').write_text(json.dumps({'source_module_sha256':sha(support),
        'source_table_offset':0x109df8,'record_bytes':36,'record_count':252,
        'texture_names_source':texture_names_entry,'texture_names_sha256':sha(texture_names_bytes),
        'lookup':'GetUITexture0x8c4b48: id>251 maps to record0; otherwise table+id*36.',
        'record_semantics':'VIUI::Blit0x8c13d0: sourceXY+8/+12, size+16/+20, default blend+24, float alpha+28, flags+32; localized texture name ID+4.',
        'language_column':0,'sprites':sprites},indent=2)+'\n')
    required_ui_ids=list(range(0x21,0x35))+[0x3d,0x55,0x56,0x58,0x59]+list(range(0x65,0x6b))+[0x80,0xa4,0xa5,0xa6]
    required_ui_hashes={sprites[i]['texture_hash'] for i in required_ui_ids}
    textures=[];source_archives=[]
    for archive in ('/DATA2/SETUP.CSF','/DATA2/UI.CSF'):
        with open_asset(archive) as (reader,roots,source):
            source_archives.append(source)
            for node in (n for r in roots for n in r.walk() if n.kind==0x1000):
                data=node.payload(reader);rid,w,h,fmt,mips,palcount=struct.unpack_from('<I5i',data)
                if archive.endswith('/UI.CSF') and rid not in required_ui_hashes:continue
                assert 0<w<=512 and 0<h<=512 and fmt==1 and mips==1 and 0<palcount<=256
                palette=data[24:24+palcount*4];pos=24+palcount*4
                stride=struct.unpack_from('<i',data,pos)[0];pos+=4
                assert w<=stride<=2048 and pos+h*stride==len(data)
                indexes=b''.join(data[pos+y*stride:pos+y*stride+w] for y in range(h))
                assert max(indexes)<palcount
                rgba=b''.join(palette[4*x:4*x+4] for x in indexes)
                if rid in expected_pixels:
                    assert sha(rgba)==expected_pixels[rid]['logical_rgba_sha256']
                    names=sorted({m['text'] for m in expected[rid]['observed_name_matches']})
                else:
                    assert rid in required_ui_hashes
                    if rid==ui_rid:assert sha(data)==arrow_meta['surface_payload_sha256']
                    names=sorted({s['resource_name'] for s in sprites if s['texture_hash']==rid})
                ip=ASSETS/f'texture_{rid:08x}.i8';ip.write_bytes(indexes)
                pp=ASSETS/f'texture_{rid:08x}.palette.rgba';pp.write_bytes(palette)
                image=Image.frombytes('RGBA',(w,h),rgba);png=ASSETS/f'texture_{rid:08x}.png';image.save(png)
                textures.append({'hash':rid,'hash_hex':f'{rid:08x}','names':names,'width':w,'height':h,
                    'source_stride':stride,'runtime_stride':w,'palette_count':palcount,'source_archive':archive,
                    'source_payload_offset':node.payload_offset,'source_payload_sha256':sha(data),'rgba_sha256':sha(rgba),
                    'indexes':indexes,'palette':palette,'files':[file_record(p) for p in (ip,pp,png)]})
    assert len(textures)==10+len(required_ui_hashes) and len({t['hash'] for t in textures})==len(textures)
    textures.sort(key=lambda t:t['hash'])
    # Compare exact arrow rectangles in the full newly packed atlas.
    sheet=next(t for t in textures if t['hash']==ui_rid)
    arrows=[]
    for a in arrow_meta['arrow_records']:
        x,y,w,h=a['rect_xywh'];indices=b''.join(sheet['indexes'][(y+j)*sheet['width']+x:(y+j)*sheet['width']+x+w] for j in range(h))
        rgba=b''.join(sheet['palette'][4*i:4*i+4] for i in indices)
        assert sha(rgba)==a['rgba_sha256']
        arrows.append({'id':a['ui_texture_id'],'texture_hash':ui_rid,'source_rect_xywh':[x,y,w,h],'rgba_sha256':sha(rgba)})

    with open_asset('/DATA2/ARIALUI.CSF') as (reader,roots,source):
        source_archives.append(source)
        assert len(roots)==1 and roots[0].kind==0x7000
        header,widthnode,pixelnode=roots[0].children
        assert [n.kind for n in roots[0].children]==[0x7010,0x7020,0x7030]
        fontid,count,height,depth,blend=struct.unpack('<IiiiI',header.payload(reader))
        assert fontid==0x227ecdd7 and count==7573 and height==21 and depth==0
        widths=widthnode.payload(reader);assert len(widths)==count and all(widths)
        data=pixelnode.payload(reader);pc=struct.unpack_from('<i',data)[0];assert 0<pc<=16
        fontpal=data[4:4+4*pc]
        assert all(fontpal[i]==fontpal[i+1]==fontpal[i+2] for i in range(0,len(fontpal),4))
        pos=4+4*pc;glyphs=[];fontpixels=bytearray()
        for index,w in enumerate(widths):
            source_record=pixelnode.payload_offset+pos;code,stride=struct.unpack_from('<Hi',data,pos);pos+=6
            assert (w+1)//2<=stride<=256 and pos+stride*height<=len(data)
            packed=data[pos:pos+stride*height];pos+=stride*height
            pixels=bytes((packed[y*stride+x//2]>>(4*(x&1)))&15 for y in range(height) for x in range(w))
            assert max(pixels)<pc
            glyphs.append({'codepoint':code,'width':w,'height':height,'stride':w,'advance':w+1,
                           'source_row_stride':stride,'source_record_offset':source_record,'pixel_offset':len(fontpixels),
                           'pixels_sha256':sha(pixels)})
            fontpixels.extend(pixels)
        assert pos==len(data) and [g['codepoint'] for g in glyphs]==sorted({g['codepoint'] for g in glyphs})
        fp=ASSETS/'arialui_glyphs.i8';fp.write_bytes(fontpixels)
        pp=ASSETS/'arialui.palette.rgba';pp.write_bytes(fontpal)
        font={'hash':fontid,'height':height,'palette_count':pc,'source_glyph_count':count,'packed_glyph_count':len(glyphs),
              'source_bit_depth_enum':depth,'source_blend_selector':blend,'source_payload_offset':pixelnode.payload_offset,
              'source_payload_sha256':sha(data),'glyphs':glyphs,'files':[file_record(fp),file_record(pp)]}
    # Independently compare all earlier source-validated ASCII raster hashes and corrected advances.
    old_font=json.loads((sealed/'assets/arialui/arialui_fidelity_metrics.json').read_text())
    by_code={g['codepoint']:g for g in glyphs}
    for old in old_font['glyphs']:
        g=by_code[old['code_unit']]
        assert g['pixels_sha256']==old['pixel_indices_sha256'] and g['advance']==old['draw_advance']

    header='''// Generated original source asset views. See packed_assets.json.
#ifndef EQOA_FRONTEND_ASSETS_HPP
#define EQOA_FRONTEND_ASSETS_HPP
#include <cstddef>
#include <cstdint>
namespace eqoa_frontend { namespace assets {
struct Texture {
    std::uint32_t hash;
    std::uint16_t width,height,stride,palette_count;
    const std::uint8_t *indices,*palette_rgba;
};
struct Glyph {
    std::uint16_t codepoint,width,height,stride,advance;
    const std::uint8_t* indices;
};
struct UiSprite {
    std::uint32_t id,texture_hash;
    std::int32_t src_x,src_y,width,height;
    std::uint32_t blend,flags;
    float alpha;
};
const Texture* texture(std::uint32_t hash);
const Texture* texture_at(std::size_t index);
std::size_t texture_count();
const Glyph* glyph(std::uint16_t codepoint);
const Glyph* glyph_at(std::size_t index);
std::size_t glyph_count();
const std::uint8_t* font_palette_rgba();
std::uint16_t font_palette_count();
std::uint16_t font_height();
// Original GetUITexture behavior: out-of-range IDs return record0.
const UiSprite* ui_sprite(std::uint32_t id);
std::size_t ui_sprite_count();
std::uint32_t ui_texture_name_id(std::uint32_t id);
} }
#endif
'''
    cpp=['// Generated by pack_assets.py. Exact source indexes and RGBA palette bytes.\n#include "assets.hpp"\nnamespace eqoa_frontend { namespace assets {\nnamespace {\n']
    for t in textures:
        name=f'tex_{t["hash"]:08x}';cpp.append(emit_array(name,t['indexes']));cpp.append(emit_array(name+'_palette',t['palette']))
    cpp.append(emit_array('font_pixels',fontpixels));cpp.append(emit_array('font_palette',fontpal))
    cpp.append('static const Texture textures[] = {\n')
    for t in textures:
        name=f'tex_{t["hash"]:08x}'
        cpp.append('    {0x%08xu,%d,%d,%d,%d,%s,%s_palette},\n'%(t['hash'],t['width'],t['height'],t['runtime_stride'],t['palette_count'],name,name))
    cpp.append('};\nstatic const Glyph glyphs[] = {\n')
    for g in glyphs:cpp.append('    {%d,%d,%d,%d,%d,font_pixels+%d},\n'%(g['codepoint'],g['width'],g['height'],g['stride'],g['advance'],g['pixel_offset']))
    cpp.append('};\nstatic const UiSprite sprites[] = {\n')
    for s in sprites:
        literal=format(s['alpha'],'.9g')
        if '.' not in literal and 'e' not in literal:literal+='.0'
        cpp.append('    {%du,0x%08xu,%d,%d,%d,%d,%du,%du,%sf},\n'%(s['id'],s['texture_hash'],s['src_x'],s['src_y'],s['width'],s['height'],s['blend'],s['flags'],literal))
    cpp.append('};\nstatic const std::uint32_t sprite_name_ids[] = {'+','.join(str(s['texture_name_id'])+'u' for s in sprites)+'};\n')
    cpp.append('''
}
std::size_t texture_count() { return sizeof(textures)/sizeof(textures[0]); }
const Texture* texture_at(std::size_t i) { return i<texture_count()?&textures[i]:nullptr; }
const Texture* texture(std::uint32_t hash) {
    for(std::size_t i=0;i<texture_count();++i) if(textures[i].hash==hash) return &textures[i];
    return nullptr;
}
std::size_t glyph_count() { return sizeof(glyphs)/sizeof(glyphs[0]); }
const Glyph* glyph_at(std::size_t i) { return i<glyph_count()?&glyphs[i]:nullptr; }
const Glyph* glyph(std::uint16_t codepoint) {
    std::size_t lo=0,hi=glyph_count();
    while(lo<hi) { const std::size_t mid=lo+(hi-lo)/2;
        if(glyphs[mid].codepoint<codepoint)lo=mid+1;else hi=mid;
    }
    return lo<glyph_count() && glyphs[lo].codepoint==codepoint ? &glyphs[lo] : nullptr;
}
const std::uint8_t* font_palette_rgba() { return font_palette; }
std::uint16_t font_palette_count() { return '''+str(pc)+'''; }
std::uint16_t font_height() { return '''+str(height)+'''; }
std::size_t ui_sprite_count() { return sizeof(sprites)/sizeof(sprites[0]); }
const UiSprite* ui_sprite(std::uint32_t id) { return &sprites[id<ui_sprite_count()?id:0]; }
std::uint32_t ui_texture_name_id(std::uint32_t id) { return sprite_name_ids[id<ui_sprite_count()?id:0]; }
} }
''')
    hp=ASSETS/'assets.hpp';hp.write_text(header,encoding='ascii')
    cp=ASSETS/'assets.cpp';cp.write_text(''.join(cpp),encoding='ascii')
    manifest={'schema':'EQOA_FRONTEND_PACKED_ASSETS1','status':'PASS','source_archives':source_archives,
              'textures':[{k:v for k,v in t.items() if k not in ('indexes','palette')} for t in textures],
              'font':font,'arrows':arrows,'required_ui_ids':required_ui_ids,'ui_sprite_table':file_record(WORK/'ui_sprite_table.json'),'generated':[file_record(hp),file_record(cp)],
              'pixel_and_palette_bytes':sum(len(t['indexes'])+len(t['palette']) for t in textures)+len(fontpixels)+len(fontpal),
              'source_seal_manifest':{'path':str((sealed/'asset_work/asset_exports_manifest.json').relative_to(ROOT)),
                                      'sha256':sha((sealed/'asset_work/asset_exports_manifest.json').read_bytes())},
              'notes':['Textures retain full original dimensions, linear source indexes, palette entry order, RGBA bytes and alpha.',
                       'Font expands original indexed4 pixels low nibble first, omits source row padding, and keeps width+1 original advance. All7573 glyphs are present.',
                       'Full sheet1 includes original controller artwork as data. Renderer must choose Xbox replacements for controller prompts; no artwork is modified by this packer.',
                       'Unknown texture/glyph lookups return null. No implicit fallback, filtering, blend conversion or gamma conversion is performed.',
                       'Original source stride and record offsets remain in this manifest. Native rows use tightly packed stride equal to width.']}
    (ASSETS/'packed_assets.json').write_text(json.dumps(manifest,indent=2)+'\n')
    verify_sealed()
    print(json.dumps({'status':'PASS','textures':len(textures),'glyphs':len(glyphs),
                      'pixel_and_palette_bytes':manifest['pixel_and_palette_bytes'],'cpp_bytes':cp.stat().st_size,
                      'header_sha256':sha(hp.read_bytes()),'cpp_sha256':sha(cp.read_bytes())},indent=2))

if __name__=='__main__':main()
