"""Independent read-only verification of generated root menu asset arrays."""
from pathlib import Path
import hashlib,json,re,struct
from PIL import Image,ImageDraw
HERE=Path(__file__).resolve().parent;MENU=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
header=(MENU/'assets/menu_assets.hpp').read_text()
def numbers(name,typ):
    match=re.search(r'static const '+typ+r' '+name+r'\[\] = \{(.*?)\};',header,re.S)
    assert match,name
    return [int(x) for x in re.findall(r'\d+',match[1])]
pairs=[('title_left','ed72f649'),('title_right','e8f741bc'),('menu_left','1a7c86a9'),('menu_right','1600d21c')]
full_pixels=0;images={}
for name,rid in pairs:
    palette=numbers(name+'_palette','uint32_t');indices=numbers(name,'uint8_t')
    assert len(indices)==512*512 and len(palette)<=256
    actual=b''.join(bytes((v>>16&255,v>>8&255,v&255,v>>24&255)) for v in (palette[i] for i in indices))
    im=Image.open(MENU/'assets/statui'/f'texture_{rid}_mip0.png').convert('RGBA')
    assert actual==im.tobytes(),name
    images[name]=im;full_pixels+=len(indices)
font_image=Image.open(MENU/'assets/arialui/arialui_ascii_atlas.png').convert('RGBA')
font_pixels=numbers('font_pixels','uint8_t')
assert bytes(font_pixels)==font_image.getchannel('A').tobytes()
metric=json.loads((MENU/'assets/arialui/arialui_ascii_metrics.json').read_text())
bycode={g['code_unit']:g for g in metric['glyphs']}
assert set(bycode)==set(range(32,127))
g=numbers('glyphs','Glyph');assert len(g)==256*5
for code in range(256):
    glyph=bycode.get(code,bycode[32]);rect=glyph['atlas_rect']
    assert g[code*5:code*5+5]==[rect['x'],rect['y'],rect['width'],rect['height'],glyph['advance_width']]
assert int(re.search(r'font_stride=(\d+);',header)[1])==font_image.width
declared=re.findall(r'static const (?:uint8_t|uint32_t|Glyph) (\w+)\[\]',header)
assert set(declared)=={n for base,_ in pairs for n in (base,base+'_palette')}|{'font_pixels','glyphs'}
frames=['title','main_menu','options','xbox_controls','play','network','controller_disconnected','brightness_50','brightness_125']
checked=0
for name in frames:
    pic=Image.open(MENU/'previews'/f'{name}.ppm').convert('RGB');assert pic.size==(640,480)
    prefix='title' if name=='title' else 'menu';left=images[prefix+'_left'].load();right=images[prefix+'_right'].load();p=pic.load()
    brightness=50 if name=='brightness_50' else 125 if name=='brightness_125' else 100
    # This strip is above every overlay, including the controls panel at y125.
    for y in range(16,120):
        for x in range(640):
            source=(left if x<320 else right)[x if x<320 else x-320,y-16]
            expected=tuple(min(255,v*brightness//100) for v in source[:3])
            assert p[x,y]==expected,(name,x,y,p[x,y],expected)
            checked+=1
sheet=Image.new('RGB',(3*640,3*510),(20,25,30));draw=ImageDraw.Draw(sheet)
for i,name in enumerate(frames):
    x=(i%3)*640;y=(i//3)*510;draw.text((x+12,y+6),name,fill=(255,255,255))
    sheet.paste(Image.open(MENU/'previews'/f'{name}.ppm'),(x,y+30))
sheet.save(HERE/'root_menu_review_sheet.png')
files=[MENU/n for n in ('menu_core.hpp','menu_render.cpp','menu_render.hpp','pack_assets.py','host_preview.cpp','assets/menu_assets.hpp','assets/packed_assets.json')]
host=json.loads((MENU/'host_validation.json').read_text())
for name,digest in host['source_sha256'].items():assert sha(MENU/name)==digest,name
for frame in host['frames']:assert sha(MENU/frame['path'])==frame['sha256'],frame['path']
packed=json.loads((MENU/'assets/packed_assets.json').read_text())
root=MENU.parents[1]
for item in packed['inputs']+[packed['output']]:assert sha(root/item['path'])==item['sha256'],item['path']
result={'passed':True,'fully_reconstructed_original_texture_pixels':full_pixels,'font_coverage_bytes_checked':len(font_pixels),
        'glyph_records_checked':256,'printable_ascii_coverage':95,'only_expected_arrays_present':True,
        'preview_background_pixels_checked':checked,'preview_frames_checked':len(frames),'host_and_pack_manifest_hashes_current':True,
        'reviewed_sha256':{str(p.relative_to(MENU)):sha(p) for p in files},
        'scope':'Independent packed-array decoder compares against original PNGs without importing pack_assets.py. Preview comparisons cover unobscured y16..119; remaining visual/state assessment is separately documented.'}
(HERE/'root_menu_review.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('reviewed_sha256','scope')}))
