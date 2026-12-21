"""Isolate a depth-limited texture sampler candidate with the current geometry."""
import json
from pathlib import Path
import shutil
from boot.stage import substitute as sub
from verify_release import check,digest

HERE=Path(__file__).resolve().parent
ROOT=HERE/'runs/boot-focus'

def prepare(work,folder,media,reference=False):
    receipt=json.loads((ROOT/'lod107/receipt.json').read_text())
    check(all(media['files'].get(name)==h for name,h in receipt['checked'].items()
              if name.endswith(('.geo','.tex'))),'Unexpected scene media')
    table=ROOT/'near_texture_ids.h'
    check(digest(table)=='614dd34ef49b2a7fb587ce84aa858ffb6c9be086ea77fc989a01a00240deadfd','Changed sampler table')
    for src in (HERE/'near_texture.h',table):
        shutil.copyfile(src,work/src.name)
        shutil.copyfile(src,folder/src.name)
    if reference:
        # Same admitted layers and coverage. Ask the Xbox sampler for exactly
        # the base mip, preserving bilinear interpolation and palette reads.
        h=work/'near_texture.h'
        h.write_text(sub(h.read_text(),'copy->flags=(uint8_t)(128u|steps);','copy->mips=1;'))
        shutil.copyfile(h,folder/h.name)
    f=work/'video.c'
    t=sub(f.read_text(),'unsigned palette,address,format,wrap,tests,valid;',
          'unsigned palette,address,format,wrap,filter,tests,valid;')
    t=sub(t,'static unsigned drawing_mesh;', '#include "near_texture.h"\nstatic unsigned drawing_mesh;')
    t=sub(t,'    if(!v)v=white;', '    unsigned filter=texture_filter(kind,s,levels);\n    if(!v)v=white;')
    check(t.count('bound.wrap!=wrap)')==2,'Binding sites changed')
    t=t.replace('bound.wrap!=wrap)','bound.wrap!=wrap||bound.filter!=filter)')
    t=sub(t,'*p++=levels>1?0x02062000u:0x02022000u;','*p++=filter;')
    f.write_text(sub(t,'bound.format=format;bound.wrap=wrap;','bound.format=format;bound.wrap=wrap;bound.filter=filter;'))
    f=work/'scenery.inc'
    t=sub(f.read_text(),'    unsigned lit,scrolling;', '    unsigned lit,scrolling,base_layers;')
    t=sub(t,'    obj->lit=0;obj->scrolling=0;', '    obj->lit=0;obj->scrolling=0;obj->base_layers=0;')
    t=sub(t,'        if(animated)obj->scrolling=1;', '''        if(animated)obj->scrolling=1;
        if(j<32&&near_texture_eligible(s))obj->base_layers|=1u<<j;''')
    t=sub(t,'    if(clip){video_world_done();clip_scenery(d,ix,obj->count);}', '''    unsigned steps=0;
    if(obj->base_layers&&schedule.enabled){
        for(unsigned k=0;k<3;k++)support[k]=m_view[4*k+2]>=0?obj->hi[k]:obj->lo[k];
        steps=near_texture_steps(camera_depth(support));
    }
    if(clip){video_world_done();clip_scenery(d,ix,obj->count,obj->base_layers,steps);}''')
    # schedule.enabled is false for portraits and menus, so the ungrouped
    # path keeps its original texture setting.
    t=sub(t,'            const Surface *s=surfaces(d->mesh)+i;', '''            Surface selected;
            const Surface *s=near_texture_pass(surfaces(d->mesh)+i,i,obj->base_layers,steps,&selected);''')
    f.write_text(t)
    f=work/'clip_triangles.h'
    t=sub(f.read_text(),'const uint16_t *ix,unsigned nused){','const uint16_t *ix,unsigned nused,unsigned mask,unsigned steps){')
    t=sub(t,'        const Surface *s=surfaces(d->mesh)+i;','''        Surface selected;
        const Surface *s=near_texture_pass(surfaces(d->mesh)+i,i,mask,steps,&selected);''')
    f.write_text(t)
    f=work/'scenery_groups.inc'
    f.write_text(sub(f.read_text(),'p->blend==s->blend&&p->alpha==s->alpha&&',
                     'p->blend==s->blend&&p->alpha==s->alpha&&p->flags==s->flags&&'))

def sweep(work):
    """Control filter state alone, with a real but stationary recorded world."""
    f=work/'video.c'
    f.write_text('unsigned sweep_step;\n'+f.read_text())
    f=work/'scenery.inc'
    anchor='        steps=near_texture_steps(camera_depth(support));'
    f.write_text(sub(f.read_text(),anchor,anchor+'\n        if(steps)steps=sweep_step;'))
    f=work/'scene_replay.inc'
    t=sub(f.read_text(),'static bool capture=false;', 'static bool capture=true;')
    t=sub(t,'if(hit(X)){capture=false;selected=(selected+1)%(sizeof recorded_views/sizeof recorded_views[0]);loaded=false;control=0;}',
          'if(hit(X))sweep_step=(sweep_step+1)%65;')
    t=sub(t,'if(capture)inspect_frame(20+selected);','if(capture)inspect_frame(20+sweep_step);')
    f.write_text('extern "C" unsigned sweep_step;\n'+t)

def track(work,folder):
    """Render the same moving inputs with and without the correction and compare to a base-level control."""
    f=work/'video.c'
    f.write_text('unsigned track_mode;\n'+f.read_text())
    f=work/'near_texture.h'
    f.write_text(sub(f.read_text(),'    *copy=*s;', '''    if(!track_mode)return s;
    *copy=*s;
    if(track_mode==2){copy->mips=1;return copy;}'''))
    shutil.copyfile(f,folder/f.name)
    f=work/'scene_replay.inc'
    t=sub(f.read_text(),'static bool capture=false;', 'static bool capture=true;')
    t=sub(t,'if(hit(X)){capture=false;selected=(selected+1)%(sizeof recorded_views/sizeof recorded_views[0]);loaded=false;control=0;}',
        '''if(hit(X)){
        track_mode=(track_mode+1)%4;
        if(!track_mode){selected=(selected+1)%(sizeof recorded_views/sizeof recorded_views[0]);loaded=false;}
    }''')
    t=sub(t,'if(capture)inspect_frame(20+selected);','if(capture)inspect_frame(20+selected*4+track_mode);')
    f.write_text('extern "C" unsigned track_mode;\n'+t)
