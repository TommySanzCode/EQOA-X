#include "refresh_probe.h"
volatile RefreshProbe refresh_probe={0x31504652,REFRESH_TOTAL,sizeof(RefreshRow),0,0,0,0,0};
volatile unsigned refresh_method;
static volatile RefreshRow *current;
void refresh_open(unsigned selected){
    unsigned done=refresh_probe.done;
    current=0;refresh_method=0;
    if(done>=REFRESH_TOTAL)return;
    unsigned frame=done%(4*REFRESH_BLOCK),block=frame/REFRESH_BLOCK;
    refresh_method=(selected&1)^(block==1||block==2);
    current=refresh_probe.frames+done;
    current->camera=selected;
    current->frame=frame;
    current->policy=refresh_method;
    current->request_ms=GetTickCount();
    refresh_probe.on=1;
}
static void refresh_record_target(void){
    if(!current)return;
    current->acquired=pb_get_vbl_counter();
    current->back=(uintptr_t)pb_back_buffer()&0x03ffffffu;
    current->front=VIDEOREG(PCRTC_START)&0x03ffffffu;
    refresh_probe.writing=current->back;
}
void refresh_close(void){
    if(!current)return;
    current->submit_ms=GetTickCount();
    current->ending=pb_get_vbl_counter();
    current->vblank_ms=frame_counts.vblank_ms;
    current->reset_ms=frame_counts.command_ms;
    current->wait_ms=frame_counts.gpu_wait_ms;
    current->texture_loads=scene_stats[10];
    current->reads=frame_counts.reads;
    current->errors=frame_counts.errors;
    current->triangles=scene_stats[13];
    current->vertices=scene_stats[16];
    current->models=scene_stats[15];
    current->actors=scene_stats[14];
    current->interventions=render_flip[9];
    current->requeues=render_flip[10];
    current->bad_start=render_flip[2];
    current->bad_scene=render_flip[11];
    current->bad_end=render_flip[3];
    if(refresh_probe.done+1==REFRESH_TOTAL)refresh_probe.on=0;
    ++refresh_probe.done;
    current=0;
}
