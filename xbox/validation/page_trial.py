"""Measure reuse of unchanged, contiguous scenery already in the actual Xbox vertex bank."""
from pathlib import Path
import shutil
from boot.stage import substitute as sub

HERE=Path(__file__).resolve().parent


def install(work,folder,mode):
    if mode not in ('pages1','pages2'):raise ValueError(mode)
    for dst in (work,folder):shutil.copyfile(HERE/'scenery_pages.h',dst/'scenery_pages.h')
    f=work/'video.c'
    t=sub(f.read_text(),'static unsigned gpu_next,bank_bytes,stream_stride;', '''static unsigned gpu_next,bank_bytes,stream_stride;
#include "scenery_pages.h"
static SceneryPages placed_pages;
static unsigned reusable_vertices,reused_vertices;''')
    t=sub(t,'    gpu=primary_vertices;swatches=0;', '''    gpu=primary_vertices;swatches=0;
    pages_begin(&placed_pages);''')
    t=sub(t,'    if(extend)gpu=spill_vertices;else video_wait();',
        '''    if(extend)gpu=spill_vertices;
    else{video_wait();pages_wrap(&placed_pages,gpu!=primary_vertices);}''')
    if mode=='pages2':
        for dst in (work,folder):shutil.copyfile(HERE/'page_gap.h',dst/'page_gap.h')
        t=sub(t,'static SceneryPages placed_pages;', '''#include "page_gap.h"
static SceneryPages placed_pages;
static unsigned gap_budget;''')
        t=sub(t,'    pages_begin(&placed_pages);','    pages_begin(&placed_pages);gap_budget=spill_vertices?4096:0;')
    f.write_text(t)
    f=work/'scenery.inc'
    t=sub(f.read_text(),'        obj->lit=1;','        obj->lit=pages_new(&placed_pages);')
    t=sub(t,'        }else upload_scenery(stream,obj->count);','''        }else{
            int same=pages_match(&placed_pages,gpu!=primary_vertices,gpu_next,obj->lit);
            reusable_vertices+=obj->count;
            if(refresh_method&&same){
                reused_vertices+=obj->count;
                gpu_next+=obj->count;
            }else upload_scenery(stream,obj->count);
        }''')
    if mode=='pages2':
        t=sub(t,'    const unsigned start=gpu_next;', '    unsigned start=gpu_next;')
        t=sub(t,'            int same=pages_match(', '''            if(refresh_method&&gap_budget){
                unsigned gap=pages_gap(&placed_pages,gpu!=primary_vertices,gpu_next,obj->lit,
                                       vertex_limit,obj->count,gap_budget);
                gap_budget-=gap;
                gpu_next+=gap;
                start=gpu_next;
            }
            int same=pages_match(''')
    f.write_text(t)
    h=work/'refresh_probe.h'
    h.write_text(sub(h.read_text(),'} RefreshRow;', '    unsigned reusable,reused;\n} RefreshRow;'))
    f=work/'refresh_probe.inc'
    t=sub(f.read_text(),'    current->camera=selected;', '''    reusable_vertices=reused_vertices=0;
    current->camera=selected;''')
    t=sub(t,'    current->batches=scene_stats[12];','''    current->batches=scene_stats[12];
    current->reusable=reusable_vertices;
    current->reused=reused_vertices;''')
    f.write_text(t)
    for src in (h,f):shutil.copyfile(src,folder/src.name)
