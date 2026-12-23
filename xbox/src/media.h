#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include "style.h"
#include "launch.h"
#ifdef __cplusplus
extern "C" {
#endif

enum { MEDIA_WORLD, MEDIA_ACTOR, MEDIA_UI, MEDIA_SKY, MEDIA_FLORA, MEDIA_FILES };
typedef struct {
    uint32_t first,indices,texture,offset,bytes;
    uint16_t width,height;
    uint8_t mips,wrap,blend,alpha;
    uint8_t layer,lod,material,flags;
    uint8_t rgba[4],emissive[4];
    float uv[6],scroll[2];
} Surface;
typedef struct {
    uint32_t id,kind;
    float low[3],high[3];
    union {
        struct {int looping,priority;char path[88];} audio;
        struct {int type;float from,to,distance,strength,density;unsigned texture,body,flags;} volume;
        struct {float radius,color[3];} lamp;
        uint32_t params[24];
    };
    Surface surface;
    unsigned version,raw_size,extra[12];
} Special;
typedef struct {
    float p[3],uv[2];
    int8_t n[4];
    uint8_t light[4];
} PackedVertex;
typedef struct {
    uint32_t vertices,indices,passes,skinned;
} Mesh;
typedef struct {
    uint32_t offset,bytes,id;
    int32_t room;
    float pos[3],yaw,scale;
    uint8_t color[4];
    float low[3],high[3];
    uint32_t slot,kind;
} Place;
typedef struct {
    uint32_t id,disc,offset,bytes,anim,anim_size;
    float scale;
    int32_t race,sex,skeleton;
    float low[3],high[3];
    unsigned levels,cutoffs;
    float distances[16],bones[16];
} ActorInfo;

typedef struct {
    int entry,layer;
    unsigned texture,offset,bytes;
    uint16_t width,height;
    uint8_t mips,alpha,color[4],dye,trim[4];
    unsigned shell,edge,covered;
} CostumeLayer;
typedef struct {
    uint32_t id,offset,bytes,palette[256];
    uint8_t mask[256];
} FabricTrim;
const FabricTrim *actor_fabric(unsigned id);
typedef struct {
    unsigned kind;
    const Mesh *mesh;
    const Place *place;
    const void *pose;
    int bones;
    const float *mount;
    uint32_t tint;
    const CostumeLayer *outfit;
    unsigned lod;
    float pitch;
    unsigned body;
    float inflate;
    unsigned geometry_offset;
    unsigned pose_slot; // exact model pose within this frame or 0
    const float *low,*high; // optional padded world-space actor bounds, valid for this draw only
    uint64_t deferred; // room passes copied for the second draw, zero for normal draws
    const uint32_t *pet_paint;
    unsigned pet_rule;
    const BodyStyle *style;
    unsigned emissive;
    const float *basis; // synchronous actor transform shared by body, attachments and bounds
    unsigned geometry_bytes; // zero on transient and legacy draws
} Draw;
// net::petdye area_of and npctint::multipliers. Preserve layer alpha.
static inline void pet_tint_area(uint8_t *rgba,unsigned area,const uint32_t *paint){
    unsigned color=paint[area],alpha=color&255;
    if(!alpha)return;
    for(unsigned i=0;i<3;i++){
        unsigned value=(color>>(24-8*i))&255;
        unsigned multiplier=255-((255-value)*alpha+127)/255;
        rgba[i]=(uint8_t)((rgba[i]*multiplier+127)/255);
    }
}
static inline void pet_tint(uint8_t *rgba,unsigned material,const uint32_t *paint){
    unsigned area=material<64?((paint[2+material/32]>>(material%32))&1):0;
    pet_tint_area(rgba,area,paint);
}
static inline unsigned pet_cloud(unsigned model,unsigned rule,const uint32_t *paint){
    if(!paint||(model!=0x6e5e0e2au&&model!=0x3670482du))return 0;
    for(unsigned i=0;i<2;i++){
        if(i&&!rule&&(paint[2]|paint[3]))break;
        uint8_t rgb[3]={255,255,255};
        pet_tint_area(rgb,rule?1-i:i,paint);
        if(rgb[0]==255&&rgb[1]==255&&rgb[2]==255)continue;
        unsigned high=0;
        for(unsigned k=0;k<3;k++)if(high<rgb[k])high=rgb[k];
        if(high<72)for(unsigned k=0;k<3;k++)rgb[k]=high?(rgb[k]*72+high/2)/high:72;
        return 0xff000000u|(rgb[0]<<16)|(rgb[1]<<8)|rgb[2];
    }
    return 0;
}
// Rotations by zero in different exporter paths produce both -0 and
// +0. They map to the same texel. Avoid splitting such a span, even
// when two interleaved materials reference hundreds of short runs.
static inline int same_mapping(const Surface *a,const Surface *b){
    if(!memcmp(a->uv,b->uv,sizeof a->uv)&&!memcmp(a->scroll,b->scroll,sizeof a->scroll))return 1;
    for(unsigned i=0;i<6;i++)if(a->uv[i]!=b->uv[i])return 0;
    return a->scroll[0]==b->scroll[0]&&a->scroll[1]==b->scroll[1];
}
static inline int skip_pass(const Draw *d,unsigned pass){
    return d->deferred && pass<64 && ((d->deferred>>pass)&1u);
}
static inline unsigned mesh_stride(const Mesh *m){return m->skinned?36:28;}
static inline const PackedVertex *packed_at(const Mesh *m,unsigned i){
    return (const PackedVertex *)((const unsigned char *)(m+1)+mesh_stride(m)*i);
}
static inline const Surface *surfaces(const Mesh *m){return (const Surface *)packed_at(m,m->vertices);}
static inline const uint16_t *mesh_indices(const Mesh *m){return (const uint16_t *)(surfaces(m)+m->passes);}

// GLW1 follows the unchanged index buffer in a converted actor. Older
// banks and transient capes keep the original lighting normals.
static inline const int8_t *glow_normals(const Draw *d){
    const Mesh *m=d->mesh;
    if(!d->geometry_bytes||d->kind!=MEDIA_ACTOR)return NULL;
    const unsigned start=16u+mesh_stride(m)*m->vertices+72u*m->passes+((m->indices*2u+3u)&~3u);
    if(start>d->geometry_bytes||4u+3u*m->vertices>d->geometry_bytes-start)return NULL;
    const unsigned char *p=(const unsigned char*)m+start;
    return p[0]=='G'&&p[1]=='L'&&p[2]=='W'&&p[3]=='1'?(const int8_t*)(p+4):NULL;
}

// BEGIN pet_rules14h
// Generated by validation/pet_rules14h.py. Bare, garment and mixed textures.
static inline unsigned pet_fabric(unsigned texture){
    switch(texture){
    case 0x03c1be9eu:return 2;
    case 0x05628246u:return 2;
    case 0x06385212u:return 2;
    case 0x06ca3dd6u:return 2;
    case 0x0808cc05u:return 3;
    case 0x0d4477b3u:return 2;
    case 0x0e6c08a3u:return 2;
    case 0x1297157bu:return 3;
    case 0x1a845c4bu:return 2;
    case 0x1d97bb5fu:return 2;
    case 0x1ef3d84fu:return 2;
    case 0x238e0091u:return 2;
    case 0x2603bb5fu:return 2;
    case 0x2720732eu:return 2;
    case 0x2cb53288u:return 2;
    case 0x30dfd665u:return 3;
    case 0x35d5513eu:return 2;
    case 0x3857e856u:return 2;
    case 0x39bcf85fu:return 2;
    case 0x3ccc8ffcu:return 2;
    case 0x3fdb0ddbu:return 2;
    case 0x40b0dda7u:return 2;
    case 0x4328b710u:return 2;
    case 0x432c4890u:return 2;
    case 0x455d0ba5u:return 2;
    case 0x455f0d60u:return 2;
    case 0x4f838cc3u:return 3;
    case 0x4f990ccfu:return 2;
    case 0x54ecdcffu:return 2;
    case 0x581046f4u:return 2;
    case 0x5c8ea7ccu:return 2;
    case 0x5d2f97e1u:return 2;
    case 0x61e2a063u:return 3;
    case 0x62444d1au:return 2;
    case 0x68a6fb74u:return 2;
    case 0x6f97e30bu:return 2;
    case 0x704ddcd3u:return 2;
    case 0x72d073ebu:return 2;
    case 0x74b3e243u:return 3;
    case 0x75f2a4cfu:return 2;
    case 0x7ad7d1b1u:return 2;
    case 0x7dda79fau:return 2;
    case 0x81343da5u:return 2;
    case 0x84d2f275u:return 2;
    case 0x85ea2a1du:return 2;
    case 0x8a4cd4d5u:return 2;
    case 0x8d3f65cfu:return 2;
    case 0x969f6abbu:return 3;
    case 0x99e4305fu:return 3;
    case 0x9dbbabf8u:return 3;
    case 0xa0a2488du:return 2;
    case 0xa73d0d53u:return 2;
    case 0xa89be30bu:return 2;
    case 0xb17923d2u:return 2;
    case 0xb64b5794u:return 2;
    case 0xb99bd955u:return 2;
    case 0xbd308f78u:return 2;
    case 0xbdba8234u:return 2;
    case 0xbed3457eu:return 2;
    case 0xbf4b7e0au:return 2;
    case 0xc0ec54c8u:return 2;
    case 0xc2141c0au:return 2;
    case 0xc41543f8u:return 2;
    case 0xc51052d6u:return 2;
    case 0xd8ecddfdu:return 3;
    case 0xdb6204f8u:return 2;
    case 0xdbe825cdu:return 2;
    case 0xdfa4099bu:return 3;
    case 0xe1130965u:return 3;
    case 0xe11d5821u:return 3;
    case 0xe60eef91u:return 2;
    case 0xe6b082c1u:return 3;
    case 0xeae58b35u:return 3;
    case 0xeb416a29u:return 2;
    case 0xeb8b2fcau:return 2;
    case 0xee48011bu:return 2;
    case 0xeea9f0d3u:return 2;
    case 0xf50617e7u:return 2;
    case 0xf55fac7cu:return 2;
    case 0xf94bd113u:return 2;
    case 0xfb130901u:return 3;
    case 0xff446ccau:return 2;
    case 0xff88de6bu:return 2;
    default:return 1;
    }
}
// END pet_rules14h
// 1 for an undivided body, 2 for a body with clothing and bare layers.
static inline unsigned pet_clothing_rule(const Mesh *m){
    unsigned kinds=0;
    for(unsigned pass=0;pass<m->passes;pass++){
        kinds|=pet_fabric(surfaces(m)[pass].texture);
        if(kinds==3)return 2;
    }
    return 1;
}
static inline void pet_dress(Surface *s,unsigned rule,const uint32_t *paint){
    if(!rule){pet_tint(s->rgba,s->material,paint);return;}
    unsigned kind=rule==2?pet_fabric(s->texture):1;
    // Mixed atlases are handled per texel by the texture upload path.
    if(kind!=3)pet_tint_area(s->rgba,kind==2?0:1,paint);
}
int actor_texture_swap(Surface *s,uint32_t id);
void draw_model(const Draw *draw);
void video_world_done(void);
void video_ground_done(void);
typedef struct {float pos[3],width,height,rgba[4];unsigned frame;} SpriteQuad;
typedef struct {float p[4][3],rgba[4];} EffectFan;
typedef struct {float p[4][3],rgba[4][4];} TrailFan;
typedef struct {float p[3],uv[2],alpha;} ShadowVertex;
typedef struct {ShadowVertex v[3];} ShadowTriangle;
void draw_shadows(const Surface *s,const ShadowTriangle *triangles,unsigned count);
void draw_ribbons(const TrailFan *fans,unsigned count);
void draw_fans(unsigned kind,const Surface *s,const EffectFan *fans,unsigned count);
void draw_quads(unsigned kind,const Surface *s,const SpriteQuad *q,unsigned count,int depth);
void video_flush_textures(unsigned kind);
int media_init(void);
int media_open_world(unsigned world,const float *at);
int media_around(const float *at);
void media_flora(const float *eye,const float *combined);
unsigned media_entry_cost(const float *at,const float *combined,float range);
void media_render(const float *at,const float *combined,float far_value);
int media_room(const float *at,int *zone,uint32_t *flags);
const Special *media_music(const float *at);
const Mesh *media_mesh(unsigned kind,uint32_t offset,uint32_t size);
const Mesh *media_cached_world(unsigned offset,unsigned size);
void media_prepare_world(unsigned offset,unsigned size);
float media_warning_surface(float x,float y,float z);
int media_name_hidden(const float *eye,const float *head,const float *foot,float near_depth);
int media_occluded(const float *lo,const float *hi);
const ActorInfo *media_actor(unsigned id);
int media_actor_p8(const Surface *s,void *palette,void *target,unsigned capacity);
int media_texture(unsigned kind,const Surface *s,void *target,unsigned bytes);
int media_meta(const ActorInfo *m,void *out,unsigned capacity);
const void *media_clip(unsigned offset,unsigned size);
void media_return_title(void);
int media_load(const char *name,void *dest,unsigned bytes);
int media_text(const char *name,char *dest,unsigned capacity);
int media_fetch(const char *name,unsigned at,void *dest,unsigned bytes);
int save_get(const char *name,void *dest,unsigned bytes);
int save_set(const char *name,const void *data,unsigned bytes);
int save_preferences(const FrontLaunch *options);

#ifdef __cplusplus
}
static_assert(sizeof(Surface)==72 && sizeof(Place)==72 && sizeof(ActorInfo)==200 && sizeof(PackedVertex)==28);
static_assert(sizeof(Special)==256);
#endif
