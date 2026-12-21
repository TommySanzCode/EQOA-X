from pathlib import Path
import hashlib,json
from PIL import Image
HERE=Path(__file__).resolve().parent
out=[]
for ident in ('1a7c86a9','1600d21c','ed72f649','e8f741bc'):
    path=HERE.parent/'assets'/'statui'/f'texture_{ident}_mip0.png'
    im=Image.open(path).convert('RGBA');px=im.load();padding=px[511,511]
    assert im.size==(512,512)
    differing=[(x,y) for y in range(512) for x in range(512) if px[x,y]!=padding]
    box=[min(x for x,y in differing),min(y for x,y in differing),max(x for x,y in differing)+1,max(y for x,y in differing)+1]
    assert box==[0,0,320,448]
    assert all(px[x,y]==padding for y in range(512) for x in range(512) if x>=320 or y>=448)
    out.append({'resource_hex':ident,'stored_size':[512,512],'non_padding_bounds_exclusive':box,
                'padding_rgba':list(padding),'padding_constant_outside_rectangle':True,
                'png_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
report={'backgrounds':out,'interpretation':'The exact non-padding image bounds are 320x448 in each texture. This is pixel evidence, not proof of original runtime destination dimensions or safe-area policy.'}
(HERE/'statui_active_bounds.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
