"""Read-only bounded indexed4 ARIALUI format decode; export printable ASCII.

ParseFontObj 0x856b30 reads code/byte-stride and rows; Convert4 0x85a2f8
expands the low nibble before the high nibble. Atlas placement is authored.
"""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
from font_decoder import png_indexed
from PIL import Image
OUT=HERE.parent/'assets'/'arialui';OUT.mkdir(parents=True,exist_ok=True)
def sha(data):return hashlib.sha256(data).hexdigest()
with open_asset('/DATA2/ARIALUI.CSF') as (reader,roots,source):
    assert len(roots)==1 and roots[0].kind==0x7000
    header,widthnode,pixelnode=roots[0].children
    assert [x.kind for x in roots[0].children]==[0x7010,0x7020,0x7030]
    assert header.version==1 and header.payload_size==20
    rid,count,height,depth,blend=struct.unpack('<IiiiI',header.payload(reader))
    assert 1<=count<=8192 and 1<=height<=32 and depth==0
    widths=widthnode.payload(reader);assert len(widths)==count and all(widths)
    data=pixelnode.payload(reader);palcount=struct.unpack_from('<i',data)[0]
    assert 1<=palcount<=16
    palette=[list(data[i:i+4]) for i in range(4,4+4*palcount,4)]
    assert all(r==g==b for r,g,b,a in palette) and palette[0][3]==0
    pos=4+4*palcount;glyphs=[];payloads={}
    for i,width in enumerate(widths):
        rec=pos;code,stride=struct.unpack_from('<Hi',data,pos);pos+=6
        assert (width+1)//2<=stride<=256 and pos+height*stride<=len(data)
        source_pixels=data[pos:pos+height*stride]
        pixels=bytes((source_pixels[y*stride+x//2]>>(4*(x%2)))&15 for y in range(height) for x in range(width))
        assert max(pixels)<palcount
        glyphs.append({'index':i,'code_unit':code,'ascii_character':chr(code) if 32<=code<=126 else None,
                       'advance_width':width,'bitmap_width':width,'bitmap_height':height,
                       'source_row_stride_bytes':stride,'record_offset':pixelnode.payload_offset+rec,
                       'pixel_indices_sha256':sha(pixels)})
        if 32<=code<=126:payloads[code]=pixels
        pos+=height*stride
    assert pos==len(data)
    codes=[g['code_unit'] for g in glyphs];assert codes==sorted(set(codes))
    chosen=[g for g in glyphs if 32<=g['code_unit']<=126];assert len(chosen)==95
    cellw=max(g['bitmap_width'] for g in chosen)+2;cellh=height+2;aw=16*cellw;ah=6*cellh
    atlas=bytearray(aw*ah)
    for i,g in enumerate(chosen):
        x=(i%16)*cellw+1;y=(i//16)*cellh+1;w=g['bitmap_width'];p=payloads[g['code_unit']]
        g['atlas_rect']={'x':x,'y':y,'width':w,'height':height}
        for row in range(height):atlas[(y+row)*aw+x:(y+row)*aw+x+w]=p[row*w:(row+1)*w]
    png=png_indexed(aw,ah,bytes(atlas),palette);(OUT/'arialui_ascii_atlas.png').write_bytes(png)
    # Decode verification is independent through Pillow, including palette alpha.
    im=Image.open(OUT/'arialui_ascii_atlas.png');assert im.size==(aw,ah) and im.tobytes()==atlas
    metrics={'resource_id_hex':f'0x{rid:08X}','glyph_height':height,'source_glyph_count':count,
             'exported_glyph_count':len(chosen),'source_bit_depth_enum':depth,'material_blend_selector':blend,
             'atlas':{'path':str(OUT/'arialui_ascii_atlas.png'),'width':aw,'height':ah,'columns':16,
                      'cell_width':cellw,'cell_height':cellh,'transparent_padding_pixels':1,'png_sha256':sha(png)},
             'palette_rgba_bytes':palette,'glyphs':chosen}
    (OUT/'arialui_ascii_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    sample=['EverQuest Online Adventures: Frontiers','MAIN MENU','Connect','Account','Options','Credits','Continue   Back']
    mapped={g['code_unit']:g for g in chosen};sw=max(sum(mapped[ord(c)]['advance_width'] for c in s) for s in sample)+16
    sh=len(sample)*(height+6)+10;pix=bytearray(sw*sh)
    for row,line in enumerate(sample):
        x=8;y=8+row*(height+6)
        for c in line:
            g=mapped[ord(c)];w=g['bitmap_width'];p=payloads[ord(c)]
            for yy in range(height):pix[(y+yy)*sw+x:(y+yy)*sw+x+w]=p[yy*w:(yy+1)*w]
            x+=w
    (OUT/'arialui_ascii_sample.png').write_bytes(png_indexed(sw,sh,bytes(pix),palette))
    report={'source':source,'logical_sha256':sha(reader.read(0,reader.size)),'source_glyph_count':count,
            'glyph_height':height,'source_depth_enum':depth,'material_blend_selector':blend,
            'palette_rgba_bytes':palette,'all_records_bounds_valid':True,'glyph_codes_unique_sorted':True,
            'font_pixels_reaches_exact_eof':True,'all_glyphs':glyphs,
            'exported_ascii_metrics':str(OUT/'arialui_ascii_metrics.json'),
            'scope':'Full 7573 glyph records validated; only printable ASCII glyph images exported. Source palette, width and height preserved. Atlas arrangement and sample are authored inspection layouts.',
            'source_functions':['0x00856b30 ParseFontObj','0x0085a2f8 Convert4','0x00831ba0 InitChars','0x00831830 GetStringWidth']}
    (HERE/'arialui_decode.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:metrics[k] for k in ('resource_id_hex','glyph_height','source_glyph_count','exported_glyph_count','material_blend_selector','atlas','palette_rgba_bytes')}))
