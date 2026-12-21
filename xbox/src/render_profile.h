#pragma once
// Private replay and recorder only. No timers or per-draw counters in
// the packaged client. Keep these fields in sync with startup_trace.py.
#ifdef PROFILE_RENDER
enum {
    PROF_CACHED, PROF_NEW, PROF_NEAR, PROF_REJECTED, PROF_STATIC, PROF_LOCAL,
    PROF_WORLD, PROF_FIGURES, PROF_SKY, PROF_WRAPS, PROF_PADDING, PROF_MATERIAL,
    PROF_CACHE_MS, PROF_LIGHT_MS, PROF_DRAW_MS, PROF_WORLD_MS, PROF_ACTOR_MS,
    PROF_VBL_MS, PROF_TRANSFERS, PROF_COUNT
};
static unsigned measures[PROF_COUNT],profile_saw_world;
volatile unsigned render_flip[12];
#define PROFILE_FLIP(k) (render_flip[k]++)
static void profile_buffer(int after){
    unsigned back=(uintptr_t)pb_back_buffer()&0x03ffffffu;
    unsigned front=VIDEOREG(PCRTC_START)&0x03ffffffu;
    if(!after){
        render_flip[1]++;
        render_flip[6]=render_flip[4];render_flip[7]=render_flip[5];
        render_flip[4]=back;render_flip[5]=front;
        render_flip[8]=pb_get_vbl_counter();
    }
    if(front==back)render_flip[2+after]++;
    render_flip[0]=0x324c4658;
}
volatile unsigned render_profile[1+PROF_COUNT];
#define PROFILE_ADD(field,n) (measures[PROF_##field]+=(n))
#define PROFILE_BEGIN(t) unsigned t=GetTickCount()
#define PROFILE_END(field,t) PROFILE_ADD(field,GetTickCount()-(t))
static void profile_reset(void){profile_saw_world=0;memset(measures,0,sizeof measures);}
static void profile_publish(void){
    for(unsigned i=0;i<PROF_COUNT;i++)render_profile[1+i]=measures[i];
    render_profile[0]=0x31504658;
}
#else
#define PROFILE_ADD(field,n) ((void)0)
#define PROFILE_BEGIN(t) ((void)0)
#define PROFILE_END(field,t) ((void)0)
#define profile_reset() ((void)0)
#define profile_buffer(after) ((void)0)
#define PROFILE_FLIP(k) ((void)0)
#define profile_publish() ((void)0)
#endif
