"""Compare exact constant material normalization with the 06f divisions."""
from pathlib import Path
import shutil
from boot.stage import substitute as sub
HERE=Path(__file__).resolve().parent


def install(work,folder=None,compare=True):
    for d in (work,folder):
        if d:shutil.copyfile(HERE/'material_channels.h',d/'material_channels.h')
    f=work/'video.c'
    t=sub(f.read_text(),'static unsigned drawing_mesh;', '#include "material_channels.h"\nstatic unsigned drawing_mesh;')
    start=t.index('    for(unsigned i=0;i<4;i++){',t.index('    float rgba[16]={0};'))
    old=t[start:t.index('    if(kind!=MEDIA_SKY){',start)]
    if 'placement colour' not in old or len(old)>600:raise ValueError('Unexpected color formula')
    fast='material_color(rgba,s->rgba,s->emissive,kind==MEDIA_WORLD?NULL:place->color,tint);'
    update=('    if(refresh_method)'+fast+'\n    else '+old.lstrip()) if compare else '    '+fast+'\n'
    f.write_text(t[:start]+update+t[start+len(old):])
