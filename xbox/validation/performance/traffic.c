// Exercise the client placement cache and submission path with host memory.
// This counts actual foreground geometry, not Xbox time or pixel fill.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "media.h"
#include "sky.h"
#include "eqoa_skin.h"
#include "render_profile.h"
static unsigned ticks;
static float shade_ratio[384];
static float shade_floor(float a,float b){return b>a?b:a;}
static float shade_root(float a){return sqrtf(a);}
static float m_view[16],near_plane=.1f;
#include "renderer.inc"
#include "near_texture.h"
#define MEM_RESERVE 1
#define MEM_COMMIT 2
#define PAGE_READWRITE 4
enum {NV097_ARRAY_ELEMENT16=0x1800,NV097_ARRAY_ELEMENT32=0x1808,NV097_SET_BEGIN_END=0x17fc,
      TRIANGLES=5,NV097_SET_BEGIN_END_OP_END=0};
static unsigned vertex_limit=65536,gpu_next,scene_stats[17];
static LitVertex gpu[65536];
static uint32_t commands[129];
static unsigned materials,flushes,clipped,bulk,skipped,raw;
static unsigned free_kib(void){return 16384;}
static void *VirtualAlloc(void *p,unsigned n,unsigned bits,unsigned flags){return malloc(n);}
static void wait_and_wrap(void){video_world_done();gpu_next=stream_first(sizeof(LitVertex));flushes++;}
static unsigned emit(const Vertex *v){
    assert(gpu_next<vertex_limit);
    LitVertex *out=gpu+gpu_next;
    memcpy(out->pos,v->pos,12);
    memcpy(out->light,v->normal,12);
    memcpy(out->uv,v->texcoord,8);
    clipped++;
    return gpu_next++;
}
static void material(unsigned kind,const Surface *s,const Place *o,unsigned tint,void *paint){
    assert(kind==MEDIA_WORLD&&s->indices&&o&&!paint);
    materials++;
}
static uint32_t *pb_begin(void){return commands;}
static void pb_push(uint32_t *p,uint32_t op,unsigned n){*p=op|(n<<18);}
static uint32_t *pb_push1(uint32_t *p,uint32_t op,unsigned v){
    pb_push(p,op,1);p[1]=v;return p+2;
}
static void pb_end(uint32_t *end){
    assert(end<=commands+128);
    __asm__ volatile(""::"r"(commands):"memory");
}
static int field_last_block(void){return 0;}
#define field_begin(reserve) (assert((reserve)<=128),pb_begin())
#define field_end pb_end
static inline uint32_t placed_lit_version(void){return 1;}
static inline unsigned upload_fixed_vertices(const LitVertex *stream,unsigned count,uint32_t version){
    unsigned start=gpu_next;
    assert(gpu_next+count<=vertex_limit);
    memcpy(gpu+start,stream,count*sizeof(*stream));
    bulk+=count;gpu_next+=count;
    return start;
}
static inline void upload_scenery(const LitVertex *v,unsigned n){(void)upload_fixed_vertices(v,n,0);}
#define POSE_CACHE 4096
static Vertex model_store[POSE_CACHE];
static float depths[POSE_CACHE];
static uint32_t remap[POSE_CACHE],frame_index_words[768];
static void submit(unsigned n){
    assert(n<=768&&n%3==0);
    if(n){scene_stats[12]++;scene_stats[13]+=n/3;}
    __asm__ volatile(""::"r"(frame_index_words):"memory");
}
#define model model_store
#include "clip_triangles.h"
#include "scenery.inc"
#undef model
void traffic_clear(void){clear_scenery();}
void traffic_init(void){
    for(int j=-128;j<256;j++)shade_ratio[128+j]=j/127.f;
}
void traffic_begin(const RwlFrame *v){
    ticks=12500;
    start_world_groups(v);
    memcpy(m_view,v->view,64);
    near_plane=v->near_value;
    materials=flushes=clipped=bulk=skipped=raw=0;
    gpu_next=stream_first(sizeof(LitVertex));
    memset(scene_stats,0,sizeof scene_stats);
}
void draw_model(const Draw *d){
    if(d->kind!=MEDIA_WORLD)return;
    const Mesh *m=d->mesh;
    const int sheet=!d->place->kind&&m->passes&&surfaces(m)[0].blend==3;
    if(!sheet){
        raw+=m->vertices;
        if(draw_scenery(d,NULL))return;
    }
    skipped+=m->vertices;
    video_world_done();
}
void traffic_end(void){
    video_world_done();
    __asm__ volatile(""::"r"(gpu):"memory");
}
void traffic_report(FILE *f){
    fprintf(f,",%u,%u,%u,%u,%u,%u,%u,%u,%u\n",raw,scene_stats[16],bulk,clipped,scene_stats[13],materials,scene_stats[12],flushes,skipped);
}
