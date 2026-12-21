"""Time display delivery and character reuse in private live-world recorders."""
from pathlib import Path
from boot.stage import substitute as sub
HERE=Path(__file__).resolve().parent


def install(work):
    # The older fixed-scene fixtures use their archived Makefile.
    if 'frontiers_display.obj:' not in (work/'Makefile').read_text():return
    f=work/'flip_release.inc'
    t=(HERE/'live_display.inc').read_text()+'\n'+f.read_text()
    t=sub(t,'    static unsigned retry;', '''    static unsigned retry;
    unsigned front=VIDEOREG(PCRTC_START)&0x03ffffffu;
    display_ready(front);''')
    t=sub(t,'        (VIDEOREG(PCRTC_START)&0x03ffffffu) !=','        front !=')
    t=sub(t,'        retry=1;', '        display_tally.deferred++;\n        retry=1;')
    t=sub(t,'    retry=0;', '''    if(retry&&front!=(pb_FBAddr[pb_BackBufferIndex[next]]&0x03ffffffu))display_tally.missed++;
    retry=0;''')
    f.write_text(t)
    f=work/'video.c'
    t='extern volatile unsigned drawing_address,slot_guards,slot_retries,slot_conflict;\n'+f.read_text()
    t=sub(t,'    PROFILE_FLIP(9);','    PROFILE_FLIP(9);slot_guards++;')
    t=sub(t,'        PROFILE_FLIP(10);','        PROFILE_FLIP(10);slot_retries++;')
    t=sub(t,'    profile_buffer(0);','''    profile_buffer(0);
    drawing_address=(uintptr_t)pb_back_buffer()&0x03ffffffu;
    if(displaying_target())slot_conflict++;''')
    t=sub(t,'    profile_buffer(1);','''    profile_buffer(1);
    if(drawing_address&&displaying_target())slot_conflict++;
    drawing_address=0;''')
    traffic='static SceneryPages placed_pages;' in t
    if traffic:
        t=sub(t,'static SceneryPages placed_pages;', '''static SceneryPages placed_pages;
static unsigned page_candidates,page_saved,page_gaps,page_flushes;''')
        t=sub(t,'    profile_buffer(0);','''    page_candidates=page_saved=page_gaps=page_flushes=0;
    profile_buffer(0);''')
        t=sub(t,'        gap_budget-=gap;', '''        page_gaps+=gap;
        gap_budget-=gap;''')
        t=sub(t,'    if(pages_match(&placed_pages,bank,start,version))gpu_next+=count;', '''    page_candidates+=count;
    if(pages_match(&placed_pages,bank,start,version)){page_saved+=count;gpu_next+=count;}''')
        t+='''\nvoid page_totals(volatile unsigned *out){
    out[0]=page_candidates;out[1]=page_saved;out[2]=page_gaps;out[3]=page_flushes;
    out[4]=1+(spill_vertices!=NULL);out[5]=scenery_memory_kib();
}
'''
        p=work/'scenery.inc'
        p.write_text(sub(p.read_text(),'    if(fixed_cursor+n>fixed_pending)video_world_done();',
                     '    if(fixed_cursor+n>fixed_pending){page_flushes++;video_world_done();}'))
    f.write_text(t)
    f=work/'frame_intervals.inc'
    t='extern void display_totals(volatile unsigned *);\n'+f.read_text()
    t=sub(t,'frame_words=29','frame_words=42')
    t=sub(t,'    row[27]=','    display_totals(row+29);\n    row[27]=')
    if traffic:
        t='extern void page_totals(volatile unsigned *);\n'+sub(t,'frame_words=42','frame_words=48')
        t=sub(t,'    display_totals(row+29);','    display_totals(row+29);page_totals(row+42);')
    f.write_text(t)
    f=work/'actors.cpp'
    t='extern "C" void note_animation_reuse(unsigned);\n'+f.read_text()
    f.write_text(sub(t,'        if(resident){','        if(resident){\n            note_animation_reuse(model->anim_size);'))
    f=work/'media.cpp'
    f.write_text(sub(f.read_text(),'animations.read(m->anim,dest,m->anim_size)',
                     'traced_read(animations,8,m->anim,dest,m->anim_size)'))
