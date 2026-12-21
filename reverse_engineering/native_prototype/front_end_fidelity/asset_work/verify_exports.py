"""Verify preserved texture bytes and record the bounded asset-export manifest."""
from pathlib import Path
import hashlib,json
from PIL import Image
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(data):return hashlib.sha256(data).hexdigest()
surfaces=json.loads((HERE/'setup_pixels.json').read_text())['surfaces']
pixels=0
for s in surfaces:
    files={Path(f['path']).suffix:f for f in s['files']}
    for f in s['files']:
        raw=(BASE/f['path']).read_bytes();assert len(raw)==f['bytes'] and sha(raw)==f['sha256']
    indexes=(BASE/files['.i8']['path']).read_bytes();palette=(BASE/files['.rgba']['path']).read_bytes()
    assert len(indexes)==s['width']*s['height'] and len(palette)==4*s['palette_entries']
    rgba=b''.join(palette[4*i:4*i+4] for i in indexes)
    image=Image.open(BASE/files['.png']['path']).convert('RGBA')
    assert image.size==(s['width'],s['height']) and image.tobytes()==rgba and sha(rgba)==s['logical_rgba_sha256']
    pixels+=len(indexes)
arrows=json.loads((HERE/'menu_arrows.json').read_text())
for a in arrows['arrow_records']:
    rgba=(BASE/a['rgba_file']).read_bytes();image=Image.open(BASE/a['png_file']).convert('RGBA')
    assert image.size==tuple(a['rect_xywh'][2:]) and image.tobytes()==rgba and sha(rgba)==a['rgba_sha256']
font=json.loads((BASE/'assets/arialui/arialui_fidelity_metrics.json').read_text())
assert len(font['glyphs'])==95 and all(g['draw_advance']==g['bitmap_width']+1 for g in font['glyphs'])
glyphs={g['code_unit']:g for g in font['glyphs']}
for entry in font['label_widths']:
    assert entry['source_measured_width']==sum(glyphs[ord(c)]['draw_advance'] for c in entry['text'])
proof=json.loads((HERE/'initializer_word_proof.json').read_text());assert proof['all_decompiled_literal_assignments_matched']
tables=json.loads((HERE/'frontiers_animation_tables.json').read_text())
assert [len(t['frames']) for t in tables['tables']]==[8,3,3,12]
files=[p for p in HERE.iterdir() if p.is_file() and p.name!='asset_exports_manifest.json']
files+=list((BASE/'assets').rglob('*'))
report={'status':'PASS','setup_surface_count':len(surfaces),'source_texture_pixels':pixels,'arrow_count':2,'ascii_glyph_count':95,
        'frame_table_lengths':[8,3,3,12],'files':{str(p.relative_to(BASE)):sha(p.read_bytes()) for p in sorted(files) if p.is_file()},
        'limits':'Byte/metadata verification of bounded source exports; no original runtime or GPU equivalence claim. Vendored disassembler runtime is not included in this export manifest.'}
(HERE/'asset_exports_manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))
validation=json.loads((BASE/'native/animation_validation.json').read_text())
print(json.dumps({'animation_inputs':validation['inputs'],'asset_manifest_sha256':sha((HERE/'asset_exports_manifest.json').read_bytes())},indent=2))
