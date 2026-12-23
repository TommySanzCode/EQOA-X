// Host recorder for the actual scenery cache and draw code. Simulate only
// the allocation and pushbuffer boundary. No Xbox drivers or shaders run.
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
SceneWeather lighting;
// No sky draws belong in this isolated world and actor recorder.
int sky_gradient;
void sky_vertex_tint(const float xyz[3],float out[3]){abort();}
static float m_view[16],near_plane=.1f;
#include "renderer.inc"

static float checked_translation(const Surface *s,unsigned axis){
    // check_scroll compares this translation with the original EE packet.
    float d[2];
    scroll_phase(s->scroll,ticks,d,d+1);
    return s->uv[axis+4]+d[axis];
}
#define MEM_RESERVE 1
#define MEM_COMMIT 2
#define PAGE_READWRITE 4
enum {NV097_ARRAY_ELEMENT16=0x1800,NV097_ARRAY_ELEMENT32=0x1808,NV097_SET_BEGIN_END=0x17fc,
      TRIANGLES=5,NV097_SET_BEGIN_END_OP_END=0};
static unsigned available,vertex_limit=65536,gpu_next,scene_stats[17];
static Vertex buffer[65536];
static uint32_t commands[129],data[65536];
static unsigned writes,materials,flushes;
static unsigned recording_groups,inside_group,tag,tags[65536];
static unsigned free_kib(void){return available;}
static void *VirtualAlloc(void *p,unsigned n,unsigned bits,unsigned flags){return malloc(n);}
static void wait_and_wrap(void){video_world_done();gpu_next=stream_first(sizeof(LitVertex));flushes++;}
static unsigned emit(const Vertex *v){
    assert(gpu_next<vertex_limit);
    buffer[gpu_next]=*v;
    return gpu_next++;
}
static void material(unsigned kind,const Surface *s,const Place *o,unsigned tint,void *paint){
    assert(kind==MEDIA_WORLD&&s->indices&&o&&tint==0xffffffffu&&!paint);
    if(recording_groups){assert(!inside_group);tag=s->rgba[1];}
    materials++;
}
static uint32_t *pb_begin(void){return commands;}
static void pb_push(uint32_t *p,uint32_t op,unsigned n){*p=op|(n<<18);}
static uint32_t *pb_push1(uint32_t *p,uint32_t op,unsigned v){
    pb_push(p,op,1);p[1]=v;return p+2;
}
static void pb_end(uint32_t *end){
    assert(end<=commands+128);
    unsigned before=writes;
    for(uint32_t *p=commands;p<end;){
        uint32_t code=*p++,n=(code>>18)&2047u,op=code&0x1fffu;
        assert(n&&p+n<=end);
        for(unsigned i=0;i<n;i++){
            uint32_t x=*p++;
            if(recording_groups){
                if(op==NV097_SET_BEGIN_END){
                    assert((x==TRIANGLES&&!inside_group)||(!x&&inside_group));
                    inside_group=x!=0;
                }else{
                    assert(inside_group&&writes+2<=65536);
                    tags[writes]=tags[writes+1]=tag;
                }
            }
            if(op==NV097_ARRAY_ELEMENT16){
                assert(code&0x40000000u);
                data[writes++]=x&0xffff;
                data[writes++]=x>>16;
            }else if(op==NV097_ARRAY_ELEMENT32)data[writes++]=x;
            else assert(op==NV097_SET_BEGIN_END);
        }
    }
    assert(writes>before&&(writes-before)%3==0);
}
static int field_last_block(void){return (writes&2047)>1700;}
#define field_begin(reserve) (assert((reserve)<=128),pb_begin())
#define field_end pb_end
static unsigned bulk_calls;
static void upload_scenery(const LitVertex *vertices,unsigned count){
    assert(gpu_next+count<=vertex_limit);
    bulk_calls++;
    for(unsigned i=0;i<count;i++){
        Vertex *v=buffer+gpu_next++;
        memcpy(v->pos,vertices[i].pos,12);memcpy(v->normal,vertices[i].light,12);
        v->normal[3]=1;memcpy(v->texcoord,vertices[i].uv,8);
    }
}
// The independent host oracle emits every vertex. check_scenery_pages.c
// separately checks the skipping policy against simulated GPU memory.
static inline uint32_t placed_lit_version(void){return 1;}
static inline unsigned upload_fixed_vertices(const LitVertex *stream,unsigned count,uint32_t version){
    unsigned start=gpu_next;
    assert(version);
    upload_scenery(stream,count);
    return start;
}
#define POSE_CACHE 4096
static union {Vertex clip[POSE_CACHE];LitVertex packed[POSE_CACHE];} vertex_work;
static Vertex *const work=vertex_work.clip;
static float depths[POSE_CACHE];
static uint32_t remap[POSE_CACHE],frame_index_words[768];
static unsigned triangle_writes;
static void submit(unsigned n){
    assert(n<=768&&n%3==0&&writes+n<=65536);
    triangle_writes+=n;
    for(unsigned i=0;i<n;++i){
        assert(frame_index_words[i]<gpu_next);
        data[writes++]=frame_index_words[i];
    }
}
#define model work
#ifdef TEST_NEAR_LAYERS
#include <near_texture.h>
#endif
#include "clip_triangles.h"
#include "scenery.inc"
#undef model

// Independent scalar reference for Xbox-side skinning. Execute both forms
// with rigid weights, four influences, bad indices, and equipment matrices.
static void scalar_transform(Vertex *v,const float *m){
    const float x=v->pos[0],y=v->pos[1],z=v->pos[2];
    const float a=v->normal[0],b=v->normal[1],c=v->normal[2];
    for(int j=0;j<3;j++){
        v->pos[j]=x*m[j]+y*m[4+j]+z*m[8+j]+m[12+j];
        v->normal[j]=a*m[j]+b*m[4+j]+c*m[8+j];
    }
}
static void scalar_pose(Vertex *v,const PackedVertex *src,const Draw *call){
    for(int k=0;k<3;k++){v->pos[k]=src->p[k];v->normal[k]=shade_ratio[128+src->n[k]];}
    if(call->pose&&call->mesh->skinned){
        const unsigned char *bones=(const unsigned char*)(src+1);
        const unsigned char *weight=bones+4;
        const EqoaSkinNode *skin=(const EqoaSkinNode*)call->pose;
        if(weight[0]==127&&!(weight[1]|weight[2]|weight[3])&&bones[0]<call->bones){
            scalar_transform(v,&skin[bones[0]].blend.m[0][0]);
        }else{
            float p[3]={0},n[3]={0};int used=0;
            for(int k=0;k<4;k++){
                if(!weight[k]||bones[k]>=call->bones)continue;
                float w=shade_ratio[128+weight[k]];
                Vertex tmp;
                for(int j=0;j<3;j++){tmp.pos[j]=v->pos[j];tmp.normal[j]=v->normal[j];}
                scalar_transform(&tmp,&skin[bones[k]].blend.m[0][0]);
                for(int j=0;j<3;j++){p[j]+=tmp.pos[j]*w;n[j]+=tmp.normal[j]*w;}
                used++;
            }
            if(used)for(int j=0;j<3;j++){v->pos[j]=p[j];v->normal[j]=n[j];}
        }
    }
    if(call->mount)scalar_transform(v,call->mount);
}

static unsigned seed=127;
static unsigned random_byte(void){
    seed=seed*1664525u+1013904223u;
    return seed>>24;
}
static float random_value(void){return ((int)random_byte()-128)*.0123f;}
static void verify_skin(void){
    struct {PackedVertex raw;uint8_t bone[4],weight[4];} in;
    Mesh m={.vertices=1,.skinned=1};
    EqoaSkinNode bones[8]={0};
    float attachment[16],place[16];
    for(unsigned i=0;i<8;i++)for(unsigned x=0;x<4;x++)for(unsigned y=0;y<4;y++)
        bones[i].blend.m[x][y]=random_value();
    for(unsigned j=0;j<16;j++){
        attachment[j]=random_value();place[j]=random_value();
    }
    for(unsigned i=0;i<65536;i++){
        Draw d={.mesh=&m,.pose=i%7?bones:NULL,.bones=8,.mount=i&1?attachment:NULL};
        for(unsigned j=0;j<3;j++){
            in.raw.p[j]=random_value()*10;
            in.raw.n[j]=(int8_t)random_byte();
        }
        for(unsigned j=0,remaining=127;j<4;j++){
            in.bone[j]=random_byte()%(i%11?8:16);
            in.weight[j]=i%5?(j==3?remaining:random_byte()%(remaining+1)):j?0:127;
            remaining-=in.weight[j];
        }
        if(!(i%13))memset(in.weight,0,sizeof in.weight);
        Vertex want={0},got={0};want.normal[3]=got.normal[3]=.712f;
        scalar_pose(&want,&in.raw,&d);
        if(i%31==0){
            d.kind=MEDIA_ACTOR;d.pose_slot=1;
            reset_poses();
            SkinRange *range=pose_range(&d);
            assert((range!=NULL)==(d.pose!=NULL&&d.mount==NULL));
            pose_vertex(&got,&in.raw,&d,range,0);
            assert(!memcmp(&got,&want,sizeof want));
            memset(&got,0,sizeof got);got.normal[3]=.712f;
            pose_vertex(&got,&in.raw,&d,range,0);
            if(range){d.geometry_offset=4;assert(!pose_range(&d));}
        }else vertex_pose(&got,&in.raw,&d);
        assert(!memcmp(&got,&want,sizeof want));
        scalar_transform(&want,place);transform(&got,place);
        assert(!memcmp(&got,&want,sizeof want));
    }
    puts("65,536 rigid, weighted and equipment transforms matched the scalar Xbox calculations.");
}

enum {N=513,I=1539};
static struct {Mesh mesh;PackedVertex raw[N];Surface passes[2];uint16_t ix[I];} model;
static Place positions[250];
static float matrices[250][16];
static Draw draw;
#if __has_include("clip_sides.h")
static void verify_side_rejection(void){
    static struct {Mesh mesh;PackedVertex raw[102];Surface pass[2];uint16_t ix[102];} sample;
    sample.mesh=(Mesh){102,102,2,0};
    sample.pass[0]=(Surface){.first=0,.indices=96,.uv={1,0,0,1,0,0}};
    sample.pass[1]=(Surface){.first=96,.indices=6,.uv={1,0,0,1,0,0}};
    lighting.lights=0;
    Place place={.scale=1};
    Draw model_draw={.kind=MEDIA_WORLD,.mesh=&sample.mesh,.place=&place,.tint=0xffffffff};
    RwlFrame frame={0};
    frame.combined[0]=frame.combined[5]=frame.combined[11]=1;
    for(unsigned k=0;k<102;k++){
        sample.ix[k]=k;
        PackedVertex *v=sample.raw+k;
        v->p[0]=(k<96?0:50)+(k%3==0?-.25f:.25f);
        // Include triangles that occupy only the upper 16-line margin.
        v->p[1]=k<96?10.1f+(k%3==2?.5f:0):0;
        v->p[2]=10;v->n[1]=127;
    }
    for(unsigned crossing=0;crossing<2;crossing++){
        clear_scenery();
        if(crossing)sample.raw[0].p[2]=-1;
        for(unsigned visit=0;visit<4;visit++){
            const float offsets[]={0,-50,110,0};
            const unsigned expected[]={96+3*crossing,6,0,96+3*crossing};
            frame.combined[12]=offsets[visit];
            start_world_groups(&frame);
            writes=materials=0;
            gpu_next=stream_first(sizeof(LitVertex));
            assert(draw_scenery(&model_draw,NULL));
            video_world_done();
            assert(writes==expected[visit]&&materials==(writes!=0));
            for(unsigned j=0;j<writes;j++)
                assert((buffer[data[j]].pos[0]>30)==(visit==1));
        }
    }
    clear_scenery();
    schedule.enabled=0;
    puts("PASS offscreen materials, shared-side triangle rejection, both paths and overscan.");
}
#endif
static unsigned tested;
static void verify(unsigned n){
    const Place *o=draw.place=positions+n;
    const float *m=matrices[n];
    writes=materials=0;
    assert(draw_scenery(&draw,m));
    assert(writes==I&&materials==2);
    for(unsigned i=0;i<I;i++){
        Vertex want;
        const Surface *s=model.passes+(i>=model.passes[0].indices);
        unsigned within=i-(s==model.passes?0:model.passes[0].indices);
        const PackedVertex *raw=&model.raw[model.ix[s->first+within]];
        vertex_pose(&want,raw,&draw);
        if(o->kind)transform(&want,m);
        want.normal[3]=1;
        vertex_light(&want,raw,&draw);
        const float *uv=s->uv;
        for(unsigned c=0;c<2;c++)want.texcoord[c]=raw->uv[0]*uv[c]+raw->uv[1]*uv[c+2]+checked_translation(s,c);
        assert(data[i]<gpu_next);
        const Vertex *got=&buffer[data[i]];
        for(unsigned j=0;j<3;j++)assert(want.pos[j]==got->pos[j]);
        for(unsigned j=0;j<4;j++)assert(want.normal[j]==got->normal[j]);
        for(unsigned j=0;j<2;j++)assert(want.texcoord[j]==got->texcoord[j]);
        tested++;
    }
}
// Force exact repeats, overwritten hash buckets and the two extreme byte
// values. A repeated lighting value is never an alias for position or UVs.
static void verify_daylight(void){
    RawLightIndex recent[512]={0};
    unsigned displaced=0,duplicates=0;
    for(unsigned i=0;i<511;i++)assert(daylight_add[i]==i*(1.f/255.f));
    for(unsigned i=0;i<N;i++){
        PackedVertex *p=model.raw+i;
        memset(p->n,0,sizeof p->n);
        p->n[0]=91;p->n[1]=112;
        memset(p->light,255,4);
        p->light[0]=i&255;p->light[1]=i>>8;
        assert(lighting_source(recent,&model.mesh,i,p,i)==i);
        assert(lighting_source(recent,&model.mesh,i,p,i+1)==i);
    }
    // 513 distinct inputs in a table with only 512 slots.
    for(unsigned i=0;i<N;i++){
        unsigned j=lighting_source(recent,&model.mesh,i,model.raw+i,N);
        assert(j==i||j==N);
        displaced+=j==N;
    }
    assert(displaced>0);
    for(unsigned i=0;i<N;i++){
        PackedVertex *p=model.raw+i;
        memset(p->light,(i%3)?255:0,4);
        p->n[0]=(i%5)?91:-91;
    }
    memset(positions[11].color,255,4);
    clear_scenery();
    // Keep the two mappings distinct so references span layers as well.
    for(unsigned i=0;i<64;i++){
        float angle=i*.1f;
        lighting.lights=i%9;
        lighting.light_dir[0]=cosf(angle);lighting.light_dir[1]=sinf(angle);
        lighting.ambient[1]=.25f-.15f*cosf(angle);
        lighting.sun[0]=.5f+.2f*sinf(angle);
        lighting.point[1].pos[0]=2*cosf(angle);
        ticks+=71;
        verify(11);
        lighting.lights=0;
        verify(11);
    }
    FixedObject *obj=prepare_scenery(&draw,matrices[11]);
    const LitVertex *stream=(const LitVertex*)obj->data;
    const FixedLight *inputs=(const FixedLight*)(stream+obj->count);
    for(unsigned i=0;i<obj->count;i++)if(inputs[i].sun==LIGHT_REFERENCE){
        unsigned src=inputs[i].add[0];
        assert(src<i&&inputs[src].sun!=LIGHT_REFERENCE);
        assert(!memcmp(stream[i].light,stream[src].light,12));
        duplicates++;
    }
    assert(duplicates>obj->count/2);
    printf("Daylight test passed with %u evictions and %u/%u lighting references.\n",displaced,duplicates,obj->count);
}

static void verify_stream(void){
    assert(stream_first(32)==5&&stream_first(36)==4);
    for(unsigned size=262144;size<=2097152;size*=2){
        for(unsigned bytes=144;bytes<=size;bytes+=4){
            for(unsigned stride=32;stride<=36;stride+=4){
                unsigned next=stream_index(bytes,stride);
                assert(next*stride>=bytes&&next*stride<bytes+stride);
                if(next+6<=size/stride){
                    assert((next+6)*stride<=size);
                    assert(next+5<65536);
                }
            }
        }
    }
    Vertex v={{1,-1,3.5},{.2,.8,1,1},{.33,-.75}};
    LitVertex lit;
    store_lit(&lit,&v);
    assert(!memcmp(lit.pos,v.pos,12)&&!memcmp(lit.light,v.normal,12)&&!memcmp(lit.uv,v.texcoord,8));
}
#include "check_spans.inc"
#include "check_edges.inc"
#include "check_crossing.inc"
#include "check_groups.inc"
#ifdef TEST_DRAW_RUNS
#include "check_runs.inc"
#endif
#ifdef CHECK_QUEUE_LIFETIME
#include "check_indices.inc"
#endif
int main(int argc,char **argv){
    verify_stream();verify_edges();verify_groups();
    for(int n=-128;n<256;n++)shade_ratio[128+n]=n/127.f;
    verify_skin();
    verify_actor_collisions();verify_actor_aliases();
    if(argc==3)for(int lights=0;lights<=2;lights+=2)verify_actor_spans(argv[1],argv[2],lights);
    model.mesh=(Mesh){N,I,2,0};
    assert(model.ix==mesh_indices(&model.mesh));
    for(int i=0;i<N;i++){
        PackedVertex *v=model.raw+i;
        v->p[0]=(int)(i%9)-4;v->p[1]=i%11;v->p[2]=i%13+10;
        v->n[0]=i*3;v->n[1]=i*11;v->n[2]=i*7;
        v->uv[0]=i*.02f;v->uv[1]=1-v->uv[0]*.5f;
        for(int j=0;j<4;j++)v->light[j]=(unsigned char)(i*(j+11));
    }
    for(int i=0;i<I;i++)model.ix[i]=(i*241+89)%N;
    Surface *s=model.passes;
    s[0]=(Surface){.indices=759,.uv={.75f,.02f,-.4f,1,.15f,.123f}};
    s[1]=s[0];s[1].first=s[0].indices;s[1].indices=I-s[0].indices;
    draw.kind=MEDIA_WORLD;draw.mesh=&model.mesh;draw.tint=0xffffffffu;
    for(int i=0;i<250;i++){
        Place *place=positions+i;
        place->kind=(i%3)!=0;
        place->pos[2]=i*.01f;
        place->offset=i*1024u;place->id=i;
        for(int j=0;j<4;j++)place->color[j]=i+j*13;
        float *m=matrices[i];
        float a=.01f*i;
        m[0]=m[5]=cosf(a);m[1]=-sinf(a);m[4]=sinf(a);
        m[10]=m[15]=1;m[14]=place->pos[2];
    }
    lighting.lights=8;lighting.sun[0]=.67f;lighting.sun[1]=.11f;lighting.sun[2]=.48f;
    for(int i=0;i<8;i++)lighting.point[i]=(SceneLight){{.5f,4.1f,13.5f*i},1.f/(6+i),{.3f,.15f,.25f}};
    m_view[10]=1;
    draw.place=positions;
    assert(!draw_scenery(&draw,matrices[0]));
    assert(!fixed_data);
    available=11500;fixed_checked=0;
    gpu_next=65536-N;
    for(unsigned n=0;n<250;n++){
        verify(n);
        lighting.ambient[0]+=.0002f;
        lighting.light_dir[1]+=.003f;
        lighting.point[1].pos[0]+=1;
        verify(n);
        if(n>4)verify(n-5);
        if(n>120)verify(n-120);
    }
    assert(fixed_generation>=3&&flushes>4);
    positions[12].color[2]^=128;
    verify(12);
    // One placement can change meshes without moving. A cached high-detail
    // vertex must not survive into its cheaper distance level or back.
    float original=model.raw[0].p[0];
    draw.geometry_offset=17280;model.raw[0].p[0]=original+7;
    verify(12);
    draw.geometry_offset=0;model.raw[0].p[0]=original;
    verify(12);
    unsigned generation=fixed_generation;
    clear_scenery();assert(!fixed_cursor&&fixed_data);
    verify(12);
    lighting.lights=0;
    unsigned calls=bulk_calls;
    verify(12);verify(12);
    lighting.sun[2]+=.1f;verify(12);
    lighting.ambient[0]+=.2f;verify(12);
    lighting.light_dir[0]-=.1f;verify(12);
    assert(bulk_calls==calls+5);
    lighting.lights=8;verify(12);lighting.lights=0;verify(12);
#ifdef CHECK_QUEUE_LIFETIME
    verify_queued_indices();
#endif
    verify_crossing();
    clear_scenery();s[1].scroll[0]=.5f;s[1].scroll[1]=-.2f;
    ticks=2385;verify(12);
    ticks=8291;verify(12);
    clear_scenery();s[1].scroll[0]=0;s[1].uv[2]+=.1f;
    verify(12);
    // Two layers referencing the same source indices with distinct matrices.
    clear_scenery();s[1].first=0;
    for(unsigned i=0;i<20;i++){
        ticks+=231;lighting.lights=i%9;
        verify(12);
    }
    verify_daylight();
    clear_scenery();s[1].first=I;
    assert(!draw_scenery(&draw,matrices[12]));
    clear_scenery();s[1].first=0;
    model.ix[1]=N;
    assert(!draw_scenery(&draw,matrices[12]));
    printf("%u vertex references matched, %u cache generations, %u buffer wraps. Low memory, near plane, animated and shared UV tests passed.\n",tested,generation,flushes);
#if __has_include("clip_sides.h")
    verify_side_rejection();
#endif
#ifdef TEST_DRAW_RUNS
    verify_draw_runs();
#endif
    free(fixed_data);
}
