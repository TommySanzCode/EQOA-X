"""Measure waits and draws cumulatively in private Xbox replay fixtures."""
from pathlib import Path
from boot.stage import substitute as sub

# Use the same wrapping tick source and no GPU readback. There is no
# timing code in the player image. Each word is an unsigned running sum.
NAMES='frames vbl jump acquire clear setup cachedlight cachedsubmit actors overlay finish vbl_calls padding wraps statics locals materials'.split()

def prepare(work):
    video=work/'video.c'
    text=video.read_text()
    if '#define PROFILE_RENDER' not in text:raise ValueError('Missing profile')
    preamble="""volatile unsigned render_pacing[18];
static unsigned elapsed[18];
static void pace_record(void){
    elapsed[1]++;
    elapsed[7]+=measures[PROF_LIGHT_MS];
    elapsed[8]+=measures[PROF_DRAW_MS];
    elapsed[9]+=measures[PROF_ACTOR_MS];
    elapsed[13]+=measures[PROF_PADDING];
    elapsed[14]+=measures[PROF_WRAPS];
    elapsed[15]+=measures[PROF_STATIC];
    elapsed[16]+=measures[PROF_LOCAL];
    elapsed[17]+=measures[PROF_MATERIAL];
    render_pacing[0]=0;
    for(unsigned i=1;i<18;i++)render_pacing[i]=elapsed[i];
    render_pacing[0]=0x31434d54;
}
"""
    text=sub(text,'void video_begin(',preamble+'void video_begin(')
    text=sub(text,'now_vbl=pb_wait_for_vbl();','{now_vbl=pb_wait_for_vbl();elapsed[12]++;}')
    text=sub(text,'    began=now_vbl;was_field=field;','''    elapsed[2]+=GetTickCount()-start_vbl;
    PROFILE_BEGIN(move_head);
    began=now_vbl;was_field=field;''')
    text=sub(text,'    acquire_target();','''    elapsed[3]+=GetTickCount()-move_head;
    PROFILE_BEGIN(safe);
    acquire_target();
    elapsed[4]+=GetTickCount()-safe;''')
    text=sub(text,'    pb_erase_depth_stencil_buffer(','''    PROFILE_BEGIN(initialize);
    pb_erase_depth_stencil_buffer(''')
    text=sub(text,'    gpu=primary_vertices;swatches=0;','''    elapsed[5]+=GetTickCount()-initialize;
    PROFILE_BEGIN(view_setup);
    gpu=primary_vertices;swatches=0;''')
    text=sub(text,'    #include "gpu_setup.inc"','''    #include "gpu_setup.inc"
    elapsed[6]+=GetTickCount()-view_setup;''')
    text=sub(text,'void video_end(void){','''void video_end(void){
    PROFILE_BEGIN(overlay_time);''')
    text=sub(text,'    profile_buffer(1);','''    elapsed[10]+=GetTickCount()-overlay_time;
    PROFILE_BEGIN(end_frame);
    profile_buffer(1);''')
    text=sub(text,'    profile_publish();','''    elapsed[11]+=GetTickCount()-end_frame;
    pace_record();
    profile_publish();''')
    video.write_text(text)
