"""Apply a sampler experiment strictly inside an isolated test build."""
import json
from pathlib import Path
import shutil

from boot.stage import substitute as sub
from verify_release import check, digest

HERE = Path(__file__).resolve().parent
EXPORT = HERE/'runs/boot-focus/lod107'


def prepare(work, folder, media, mode):
    receipt = json.loads((EXPORT/'receipt.json').read_text())
    expected = {k:v for k,v in receipt['checked'].items() if k.endswith(('.geo','.tex'))}
    check(all(media['files'].get(k)==v for k,v in expected.items()),'Geometry does not match the LOD table')
    for src in (HERE/'apply_lod.hpp', EXPORT/'lod_data.hpp', EXPORT/'lod_limits.h'):
        shutil.copyfile(src, work/src.name)
        shutil.copyfile(src, folder/src.name)
    f = work/'media.cpp'
    code = sub(f.read_text(), '#include "media.h"', '#include "media.h"\n#include "apply_lod.hpp"')
    code = sub(code,'unsigned top;', 'unsigned top,world_for_bias=~0u;')
    code = sub(code, 'return pair(MEDIA_WORLD,stem);',
               'world_for_bias=world;return pair(MEDIA_WORLD,stem);')
    code = sub(code,'    *slot={kind,at,start,start+n,turn};',
               '''    if(kind==MEDIA_WORLD)
        layer_lod::install(m,world_for_bias,geometry[kind].bytes,at,n);
    *slot={kind,at,start,start+n,turn};''')
    f.write_text(code)
    check(mode == 'base', 'Unknown test')
    f = work/'video.c'
    f.write_text(sub(f.read_text(),'#include "clip_triangles.h"', '''#include "lod_limits.h"
// Only select level zero if every transformed vertex is in that region.
// A positive epsilon leaves the full chain active for uncertain corners.
static const Surface *select_level(const Surface *s,float far_z,Surface *temp){
    if((s->flags&128)&&s->mips>1&&far_z+.025f<base_depth[s->flags&127]){
        *temp=*s;temp->mips=1;return temp;
    }
    return s;
}
#include "clip_triangles.h"'''))
    f = work/'clip_triangles.h'
    code = sub(f.read_text(), 'const uint16_t *ix,unsigned nused){', 'const uint16_t *ix,unsigned nused,float far_z){')
    code = sub(code, '        const Surface *s=surfaces(d->mesh)+i;',
               '        Surface temp;const Surface *s=select_level(surfaces(d->mesh)+i,far_z,&temp);')
    f.write_text(code)
    f = work/'scenery.inc'
    code = sub(f.read_text(),'    if(clip){video_world_done();clip_scenery(d,ix,obj->count);}', '''    for(int k=0;k<3;k++)support[k]=m_view[k*4+2]>=0?obj->hi[k]:obj->lo[k];
    float far_z=camera_depth(support);
    if(clip){video_world_done();clip_scenery(d,ix,obj->count,far_z);}''')
    old = 'const Surface *s=surfaces(d->mesh)+i;'
    check(code.count(old)==2,'Scenery call sites changed')
    f.write_text(code.replace(old,'Surface temp;const Surface *s=select_level(surfaces(d->mesh)+i,far_z,&temp);'))
