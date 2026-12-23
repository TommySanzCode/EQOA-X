// Atmosphere particles from vi::atmosphere, with a small moving height
// buffer to avoid repeating a scene traversal for each individual raindrop.
#include "sky.h"
#include "region.hpp"
#include <cmath>
#include <cstring>
namespace {
struct Seed {float p[3],size;};
struct Motion {float wave[3],fall[3],size,w,h;};
struct Setup {
    Seed stars[128];unsigned char phase[128];float twinkle[32];
    Seed drops[200],noise[64];Motion motion[2];
} data;
static_assert(sizeof(Setup)==6600);
bool loaded,wet;
float star_phase,drift,timer,shoot,from,to;
float center[3],last[3];
unsigned world=~0u;
Seed drops[200];
SpriteQuad quads[200],splash[200];
uint64_t seed=1;
unsigned next(){seed=seed*6364136223846793005ULL+1;return (seed>>32)&0x7fffffff;}
float unit(){return float((next()/131)&255)/255.f;}
bool prepare(){
    if(!loaded)loaded=media_load("data\\weather.bin",&data,sizeof data);
    return loaded;
}
void set(SpriteQuad &q,const float *x,float w,float h,float b,float alpha,unsigned f=0){
    memcpy(q.pos,x,12);q.width=w;q.height=h;q.frame=f;
    q.rgba[0]=q.rgba[1]=q.rgba[2]=b;q.rgba[3]=alpha;
}
constexpr int extent=36;
float height[extent][extent];
unsigned char liquid[extent][extent];
float x0,z0,grid_top;
constexpr unsigned char unchecked=2;
void heights(){
    using namespace region;
    constexpr unsigned capacity=4096;
    static eqoa_sphere::Triangle tris[capacity];
    x0=floorf(center[0])-9;z0=floorf(center[2])-9;
    size_t n=region::select(x0,center[1]-120,z0,x0+18,center[1]+120,z0+18,0,tris,capacity,false);
    if(n>capacity)n=capacity;
    // Keep the original vertical ray for this snapshot. Most of the
    // 1,296 cells have no drop on the frame when the grid is rebuilt.
    grid_top=center[1]+125;
    memset(liquid,unchecked,sizeof liquid);
    for(auto &row:height)for(float &y:row)y=center[1]-5000;
    for(unsigned i=0;i<n;i++){
        auto &t=tris[i];
        auto a=t.a,b=t.b,c=t.c;
        float ux=b.x-a.x,uz=b.z-a.z,vx=c.x-a.x,vz=c.z-a.z;
        float det=ux*vz-uz*vx;
        if(fabsf(det)<1e-6f)continue;
        int left=int(fmaxf(0,ceilf((fminf(a.x,fminf(b.x,c.x))-x0)*2)));
        int right=int(fminf(extent-1,floorf((fmaxf(a.x,fmaxf(b.x,c.x))-x0)*2)));
        int near_z=int(fmaxf(0,ceilf((fminf(a.z,fminf(b.z,c.z))-z0)*2)));
        int far_z=int(fminf(extent-1,floorf((fmaxf(a.z,fmaxf(b.z,c.z))-z0)*2)));
        for(int r=near_z;r<=far_z;r++)for(int col=left;col<=right;col++){
            float x=x0+col*.5f-a.x,z=z0+r*.5f-a.z;
            float u=(x*vz-z*vx)/det,v=(ux*z-uz*x)/det;
            if(u<0||v<0||u+v>1)continue;
            float h=a.y+u*(b.y-a.y)+v*(c.y-a.y);
            height[r][col]=fmaxf(height[r][col],h);
        }
    }
}
inline void resolve_water(int r,int col){
    if(liquid[r][col]!=unchecked)return;
    liquid[r][col]=0;
    const float x=x0+col*.5f,z=z0+r*.5f,top=grid_top;
    eqoa_environment::Ray ray{};
    if(!eqoa_environment::initialize(ray,{x,top,z},{x,top-250,z},15))return;
    const auto hit=eqoa_environment::collide(region::world,ray);
    if(hit.supported&&hit.transition){
        const float h=top-ray.time*250;
        if(h>height[r][col]){height[r][col]=h;liquid[r][col]=1;}
    }
}
float wrap(float v){return v-10*floorf((v+5)*.1f);}
}
extern "C" void night_draw(const RwlFrame *v){
    if(!lighting.submerged&&lighting.flash>0){
        static float offsets[14][4];static unsigned patch_seed;
        if(lighting.patches!=patch_seed){
            patch_seed=lighting.patches;
            for(auto &p:offsets){
                auto tilt=[](){return (128-int((next()/137)&255))*(3.14159274f/128);};
                float h=tilt()*.45f,t=tilt()*.32f,r=tilt()*.32f;
                float x=-sinf(r)*100,z=sinf(t)*cosf(r)*100;
                p[0]=cosf(h)*x+sinf(h)*z;p[1]=cosf(t)*cosf(r)*100;p[2]=cosf(h)*z-sinf(h)*x;
                p[3]=70+20*unit();
            }
        }
        for(int i=0;i<14;i++){
            auto &p=offsets[i];
            float pos[3];for(int k=0;k<3;k++)pos[k]=v->camera_origin[k]+p[k];
            set(quads[i],pos,p[3],p[3],lighting.flash,1);
        }
        draw_quads(MEDIA_SKY,sky_texture(7),quads,14,0);
    }
    if(lighting.submerged||lighting.profile==20||lighting.stars<=0||!prepare())return;
    float dt=lighting.seconds;
    unsigned n=0;
    if(timer<=0){
        if(!shoot){from=unit()*12.25221f;to=unit()*12.25221f;shoot=1e-5f;}
        shoot+=.2f*dt;
        float b=(.7f+.3f*unit())*(shoot<.2f?shoot*5:1-(shoot-.2f)*1.25f);
        float p[]={v->camera_origin[0]+100*(sinf(from)*(1-shoot)+sinf(to)*shoot),
            v->camera_origin[1]+100*(1-shoot),v->camera_origin[2]+100*(cosf(from)*(1-shoot)+cosf(to)*shoot)};
        set(quads[n++],p,.5f,.5f,fmaxf(0,b)*sky_visibility(p),1);
        if(shoot>=1){shoot=0;timer=10+(next()&15);}
    }else timer-=dt;
    unsigned phase=unsigned(star_phase);star_phase+=dt*15;if(star_phase>=32)star_phase-=32;
    for(unsigned i=0;i<128;i++){
        auto &a=data.stars[i];float p[3];
        for(int k=0;k<3;k++)p[k]=v->camera_origin[k]+a.p[k];
        const float visibility=sky_visibility(a.p);
        if(visibility>0)set(quads[n++],p,a.size,a.size,data.twinkle[(phase+data.phase[i])&31]*lighting.stars*visibility,1);
    }
    if(n)draw_quads(MEDIA_SKY,sky_texture(6),quads,n,0);
}
extern "C" int weather_sheltered(const float *at,unsigned id){
    if(!wet||world!=id)return 0;
    int col=int((at[0]-x0)*2+.5f),row=int((at[2]-z0)*2+.5f);
    if(unsigned(row)>=extent||unsigned(col)>=extent)return 0;
    resolve_water(row,col);
    return !liquid[row][col]&&height[row][col]>at[1]+1.8f;
}
extern "C" void weather_draw(const RwlFrame *v,unsigned id){
    float flakes=lighting.snow+lighting.whiteout+lighting.sand;
    if(!(lighting.rain+flakes>0)||lighting.submerged||!prepare()){wet=false;return;}
    float delta[3];bool reset=!wet||world!=id;
    for(int k=0;k<3;k++){
        last[k]=center[k];
        center[k]=v->camera_origin[k]+5*v->camera_direction[k];
        delta[k]=center[k]-last[k];
        if(fabsf(delta[k])>10)reset=true;
    }
    if(reset){
        memcpy(drops,data.drops,sizeof drops);
        memset(splash,0,sizeof splash);
        memset(delta,0,sizeof delta);
    }
    wet=true;world=id;
    if(reset||fabsf(center[0]-x0-9)>3||fabsf(center[2]-z0-9)>3)heights();
    unsigned n=unsigned(fminf(200,(lighting.rain+flakes)*200));
    unsigned snow=unsigned(fminf(n,flakes*200));
    unsigned sand=unsigned(fminf(snow,lighting.sand*200));
    float dt=lighting.seconds,rate=dt*60;
    unsigned phase=unsigned(drift);drift+=dt*10;if(drift>64)drift-=64;
    float aspect=1-sqrtf(fmaxf(0,1-v->camera_direction[1]*v->camera_direction[1]));
    for(unsigned i=0;i<200;i++){
        auto &d=drops[i];
        const Motion &m=data.motion[i<snow];
        const Seed &wave=data.noise[(phase+30*i)&63];
        float p[3];
        for(int k=0;k<3;k++){
            float speed=m.wave[k]*wave.p[k]+m.fall[k]*(k==1?data.noise[i&63].size:1);
            if(k!=1)speed+=lighting.wind[k/2]/60.f;
            else if(i<sand)speed*=.25f;
            d.p[k]=wrap(d.p[k]-delta[k]+speed*rate);
            p[k]=d.p[k]+center[k];
        }
        int col=int((p[0]-x0)*2+.5f),r=int((p[2]-z0)*2+.5f);
        if(unsigned(r)<extent&&unsigned(col)<extent){
            resolve_water(r,col);
            float ground=height[r][col];
            if(p[1]<ground){
                if(i>=snow&&i<n&&ground<center[1]+5&&!splash[i].frame){
                    float b=.282f+.2f*unit();p[1]=ground+.08f;
                    set(splash[i],p,.08f,.08f,b,b,4);
                }
                if(liquid[r][col]){d.p[0]=unit()*10-5;d.p[2]=unit()*10-5;}
                d.p[1]=5;
                if(ground>center[1]+5){quads[i].width=0;continue;}
                p[1]=center[1]+5;
            }
        }
        if(i>=n)continue;
        float depth=0;for(int k=0;k<3;k++)depth+=(p[k]-v->camera_origin[k])*v->camera_direction[k];
        if(depth<v->near_value+1.5f){quads[i].width=0;continue;}
        set(quads[i],p,m.size*(1-m.w*aspect),m.size*(1-m.h*aspect),1,d.size);
        if(i<sand){
            quads[i].rgba[0]=.78f;quads[i].rgba[1]=.55f;quads[i].rgba[2]=.31f;
            quads[i].width*=.7f;quads[i].height*=.46f;
        }
    }
    draw_quads(MEDIA_SKY,sky_texture(4),quads,snow,1);
    draw_quads(MEDIA_SKY,sky_texture(3),quads+snow,n-snow,1);
    n=0;
    for(auto &s:splash)if(s.frame){
        quads[n++]=s;s.frame=s.frame<16?s.frame+4:0;
    }
    draw_quads(MEDIA_SKY,sky_texture(5),quads,n,1);
}
