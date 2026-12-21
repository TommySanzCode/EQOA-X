"""Recheck this bounded decode and immutable imported inputs, without changes."""
from pathlib import Path
import hashlib,json
from PIL import Image
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
menu=json.loads((HERE/'decoded_assets.json').read_text())
title=json.loads((HERE/'title_decoded_assets.json').read_text())
protected=menu['protected_files_sha256']
for p,h in protected.items():assert Path(p).is_file() and sha(Path(p))==h,p
surfaces=pngs=0
for archive in menu['archives']+title['archives']:
    for surface in archive['surfaces']:
        surfaces+=1
        for mip in surface['mipmaps']:
            p=HERE.parent/'assets'/archive['name']/mip['png']
            with Image.open(p) as im:
                assert im.size==(mip['width'],mip['height'])
                assert hashlib.sha256(im.convert('RGBA').tobytes()).hexdigest()==mip['rgba_sha256']
            assert sha(p)==mip['png_sha256'];pngs+=1
font=json.loads((HERE/'arialui_decode.json').read_text())
assert font['all_records_bounds_valid'] and font['glyph_codes_unique_sorted'] and font['font_pixels_reaches_exact_eof']
metrics=json.loads((HERE.parent/'assets'/'arialui'/'arialui_ascii_metrics.json').read_text())
assert sha(Path(metrics['atlas']['path']))==metrics['atlas']['png_sha256']
owned=list(HERE.glob('*.py'))+[HERE/'ASSET_NOTES.md']
report={'passed':True,'indexed8_surfaces':surfaces,'texture_pngs':pngs,'original_font_glyphs_validated':font['source_glyph_count'],
        'ascii_glyphs_exported':metrics['exported_glyph_count'],'protected_inputs_unchanged':protected,
        'author_scripts_and_notes_sha256':{p.name:sha(p) for p in sorted(owned)}}
(HERE/'asset_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('protected_inputs_unchanged','author_scripts_and_notes_sha256')}))
