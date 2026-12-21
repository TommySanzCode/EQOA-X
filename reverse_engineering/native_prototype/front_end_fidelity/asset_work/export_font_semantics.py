"""Separate original glyph bitmap dimensions from the source renderer advance."""
from pathlib import Path
import hashlib,json,struct
from PIL import Image
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];OUT=HERE.parent/'assets'/'arialui'
OUT.mkdir(parents=True,exist_ok=True)
def sha(d):return hashlib.sha256(d).hexdigest()
support=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()
offset=0x1093b8;end=support.index(0,offset);fontname=support[offset:end].decode('ascii')
old=ROOT/'native_prototype/main_menu/assets/arialui'
metrics=json.loads((old/'arialui_ascii_metrics.json').read_text())
png=(old/'arialui_ascii_atlas.png').read_bytes();assert sha(png)==metrics['atlas']['png_sha256']
(OUT/'arialui_ascii_atlas.png').write_bytes(png)
g=[{'code_unit':v['code_unit'],'ascii_character':v['ascii_character'],'bitmap_width':v['bitmap_width'],
    'bitmap_height':v['bitmap_height'],'draw_advance':v['bitmap_width']+1,'source_row_stride_bytes':v['source_row_stride_bytes'],
    'atlas_rect':v['atlas_rect'],'pixel_indices_sha256':v['pixel_indices_sha256']} for v in metrics['glyphs']]
bycode={v['code_unit']:v for v in g}
labels=['Play','Network Setup','Options','Fx Volume','Music Volume','Stereo','Save Options']
report={'source_font_resource':metrics['resource_id_hex'],'source_glyph_height':metrics['glyph_height'],
        'vifont_hashed_name':fontname,'vifont_name_rel_offset':offset,
        'atlas':dict(metrics['atlas'],path=str(OUT/'arialui_ascii_atlas.png')),'palette_rgba_bytes':metrics['palette_rgba_bytes'],
        'glyphs':g,'draw_and_measure_spacing':1,'string_width_includes_trailing_spacing':True,
        'source_contract':{'InitChars0x831ba0':'glyph.byte10 = serialized width; source and cache stride are separate fields',
            'GetStringWidth0x831830_and0x8318e0':'sum(glyph.byte10 + spacing) for every character, including last',
            'VIRasterGetStringWidth0x821b08_and0x821b40':'passes spacing=1',
            'VIRasterDrawString0x820a28_and0x820c48':'quad.right=cursor+width; next.cursor=quad.right+1'},
        'label_widths':[{'text':s,'old_no_gap_width':sum(bycode[ord(c)]['bitmap_width'] for c in s),
                         'source_measured_width':sum(bycode[ord(c)]['draw_advance'] for c in s)} for s in labels],
        'limits':'Atlas pixels copied unchanged from the previously source-validated ARIALUI decode. New semantic metrics correct the old advance_width label; original UI draw colors and coordinates are separate source requirements.'}
(OUT/'arialui_fidelity_metrics.json').write_text(json.dumps(report,indent=2)+'\n')
proofs=[]
for name,off,size in [('InitChars',0x31ba0,300),('FontWidth8',0x31830,172),('FontWidth16',0x318e0,176),
                      ('RasterWidth8',0x21b08,52),('RasterWidth16',0x21b40,52),('RasterDraw8',0x20a28,544),('RasterDraw16',0x20c48,544)]:
    data=support[off:off+size];assert len(data)==size
    proofs.append({'name':name,'rel_offset':off,'size':size,'sha256':sha(data),'original_words':[f'{w:08x}' for w in struct.unpack('<'+'I'*(size//4),data)]})
(HERE/'font_source_semantics.json').write_text(json.dumps({'support_sha256':sha(support),'functions':proofs,
    'font_name':fontname,'font_name_raw_hex':support[offset:end+1].hex(),'metrics_path':str(OUT/'arialui_fidelity_metrics.json')},indent=2)+'\n')
print(json.dumps({'font_name':fontname,'label_widths':report['label_widths'],'font_height':metrics['glyph_height']}))
