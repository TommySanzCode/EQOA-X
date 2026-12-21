// CPU comparison. Only the Xbox uploads, texture binding and rasterizer are mocked.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#include "interface.hpp"
#include "sky.h"
#include "eqoa_skin.h"
#include "flora.hpp"
#define XBOX
#include "combat_view.hpp"
#undef XBOX

static FILE *sheet;
extern "C" int media_fetch(const char *name,unsigned at,void *dest,unsigned n){
    return !strcmp(name,"data\\ui.pix")&&!fseek(sheet,at,SEEK_SET)&&fread(dest,1,n,sheet)==n;
}
static unsigned expected[480*640],actual[480*640],scratch[480*640];
static void paint(ui::Canvas &c,unsigned step){
    if(step%10==9)return;
    c.part(32,20,32,78,26);
    c.box(76,45,62,4,0xff442200);
    c.text(25,360,"Target");
    c.window(24,379,174,30);
    c.text(48,385,"rabid bat");
    c.box(432,38,191,21,0x39000000);
    c.box(574,40,54,150,0x30000000);
    c.text(91+(step*31)%500,91,"Waysender Skyquill");
    c.draw_pad(474,32,PAD_ICON_A);
    c.dot(639,479,0x00123456);
    c.dot(-1,-1,0xff010203);
    if(step%3==0){
        combat_view::Ring r{};
        r.advance(9,1,.1f,false);
        r.draw(c,{float(step*83%660),float(step*49%495)},{60,60},561);
    }
    if(step%5==0)c.box(-12,462,692,44,0x77ffcc44);
}
static void overlays(){
    HudTiles state{};
    unsigned sum=0;
    memset(actual,0xfa,sizeof actual);
    for(unsigned step=0;step<100;step++){
        memset(scratch,0x99,sizeof scratch);
        memset(expected,0,sizeof expected);
        state.partial=step%33!=32;
        memset(state.current,0,sizeof state.current);
        if(state.partial){
            ui::Canvas old{expected,640},next{scratch,640,state.current};
            paint(old,step);paint(next,step);
        }else{
            memset(expected,0x66,sizeof expected);
            memcpy(scratch,expected,sizeof expected);
        }
        sum+=hud_transfer(&state,actual,scratch);
        assert(!memcmp(expected,actual,sizeof expected));
    }
    printf("100 HUD and transition frames identical, %u of %zu bytes copied\n",sum,100*sizeof actual);
}
SceneWeather lighting{};
int sky_gradient=0;
void sky_vertex_tint(const float*,float*){abort();}
struct Vertex{float pos[3],normal[4],texcoord[2];};
static Vertex model[4096],gpu[256];
static float m_view[16],near_plane=.1f,shade_ratio[384];
static unsigned frame_index_words[768],gpu_next,vertex_limit=256,scene_stats[17],drawing_mesh;
static inline float shade_floor(float low,float x){return fmaxf(low,x);}
static inline float shade_root(float x){return sqrtf(x);}
#include "renderer.inc"
struct Result {Vertex v;unsigned texture;};
static std::vector<Result> list;
static unsigned checked,texture,uploads,binds;
static void vertex_stride(unsigned stride){assert(stride==36);}
static void vertex_page(){uploads++;}
static void wait_and_wrap(){gpu_next=5;}
static void material(unsigned kind,const Surface *s,const Place*,unsigned tint,const CostumeLayer*){
    assert(kind==MEDIA_FLORA&&tint==~0u&&drawing_mesh==1);texture=s->texture;binds++;
}
static void draw_index_range(unsigned first,unsigned count){
    assert(count&&first+count<=768);
    for(unsigned i=first;i<first+count;i++){
        unsigned k=frame_index_words[i];
        assert(k<gpu_next&&checked<list.size());
        auto &r=list[checked++];
        assert(r.texture==texture&&!memcmp(&r.v,gpu+k,sizeof(Vertex)));
    }
}
#include "ground_stream.inc"
struct File {
    FILE *f;unsigned bytes;
    File(const char *name){f=fopen(name,"rb");assert(f);fseek(f,0,SEEK_END);bytes=ftell(f);}
    bool read(unsigned at,void *p,unsigned n){return !fseek(f,at,SEEK_SET)&&fread(p,1,n,f)==n;}
    ~File(){fclose(f);}
};
static flora::Grid grid;
static void plants(){
    for(int k=-128;k<256;k++)shade_ratio[k+128]=k/127.f;
    lighting.ambient[0]=.21f;lighting.light_dir[1]=1;lighting.sun[2]=.88f;
    lighting.lights=1;lighting.point[0]={{13050,59,4301},.05f,{.7f,.6f,.4f}};
    m_view[14]=8;
    unsigned models=0,plants=0;
    for(unsigned w=0;w<6;w++){
        char path[48];sprintf(path,"g%u.flr",w);File flr(path);assert(grid.load(flr));
        sprintf(path,"g%u.geo",w);File geo(path);
        std::vector<unsigned> data((geo.bytes+3)/4);assert(geo.read(0,data.data(),geo.bytes));
        auto one=[&](unsigned id,float *matrix,unsigned alpha){
            const auto &a=grid.models[id];
            assert(a.at%4==0&&a.at+a.bytes<=geo.bytes);
            const auto *m=(const Mesh*)(data.data()+a.at/4);
            auto s=surfaces(m);
            Place p{};p.scale=1;memset(p.color,255,4);
            Draw d{};d.kind=MEDIA_FLORA;d.place=&p;d.mount=matrix;d.mesh=m;d.tint=(alpha<<24)|0xffffff;
            const auto *ix=mesh_indices(m);
            for(unsigned j=0;j<s->indices;j++){
                auto in=packed_at(m,ix[j]);Vertex v{};
                vertex_pose(&v,in,&d);vertex_light(&v,in,&d);
                v.normal[3]=s->rgba[3]/255.f*(alpha/255.f);
                for(int k=0;k<2;k++)v.texcoord[k]=in->uv[0]*s->uv[k]+in->uv[1]*s->uv[k+2]+s->uv[k+4];
                list.push_back({v,s->texture});
            }
            assert(queue_plant(&d));plants++;
            if(plants%29==0){
                m_view[14]=.01f;
                assert(!queue_plant(&d));video_ground_done();m_view[14]=8;
            }
        };
        float matrix[16]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
        for(unsigned i=0;i<grid.h.models;i++){
            for(unsigned alpha:{1u,128u,255u})one(i,matrix,alpha);
            models++;
        }
        video_ground_done();
        if(w==0){
            const unsigned before=plants,old=uploads,prior=binds;
            for(unsigned j=0;j<10;j++){
                float eye[]={13046.39f+4*j,56.f,4300.55f};
                int x=int(eye[0]/40),z=int(eye[2]/40);
                assert(grid.update(flr,x,z));
                grid.gather(x,z,eye,frustum::View{});
                for(unsigned i=0;i<grid.used;i++){
                    auto &p=grid.visible[i];p.p->matrix(matrix);
                    if(auto alpha=flora::opacity(p.distance2))one(p.p->model,matrix,alpha);
                }
                video_ground_done();
            }
            assert(plants>before&&uploads-old<plants-before);
            printf("10 Halas all-direction samples: %u plants in %u batches, %u material runs\n",plants-before,uploads-old,binds-prior);
        }
    }
    assert(checked==list.size()&&scene_stats[15]==plants);
    printf("%u models in six worlds, %u ordered indices with matching positions, UV, lighting and opacity\n",models,checked);
}
int main(int argc,char **argv){
    assert(argc==2);sheet=fopen(argv[1],"rb");assert(sheet);
    overlays();plants();fclose(sheet);
}
