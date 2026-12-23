// Native VI time-of-day and atmosphere adaptation, using the extracted
// regional profile grid, palette layers and 24 hourly keyframes.
#include "sky.h"
#include "disk.hpp"
#include <cmath>
#include <cstring>
#include <cstdio>
SceneWeather lighting{};
int sky_gradient;
namespace {
float lower_sky[3],upper_sky[3];
struct Ref {unsigned at,size;};
struct Profile {float near_z,far_z,overcast,lava,color[4];int sky,music;};
struct Hour {float ambient[2][3],sun[2][3],sky[2][3],direction[3];};
struct Archive {char magic[4];Ref mesh[5];Surface textures[8];Profile profile[22];Hour hour[24];} table;
static_assert(sizeof(Archive)==44+8*72+22*40+24*84);
Surface shadow;
struct Grid {unsigned width,height,subdiv;float cell,x,z;} grid;
struct Tile {unsigned index;unsigned char id[1024];} tiles[4];
client::File map{};
unsigned world=~0u,weather_world=~0u,last,turn;
bool ready;
struct Transition {unsigned from,to,type,target;float t;bool active;};
Transition wx;
float personal,angle,shelter;
int plane;
float sat(float a){return a<0?0:a>1?1:a;}
// VIAtmosphere's clap clock is independent of the render rate. The
// lightning burst leads the matching thunder by up to 4.8 seconds.
struct StormClock {float left,lead,distance,age,duration;unsigned patches;};
StormClock storm;
unsigned storm_seed=0x58425;
unsigned random_storm(){storm_seed=1664525u*storm_seed+1013904223u;return storm_seed>>8;}
float storm_unit(){return float(random_storm()&255)/255.f;}
void next_clap(){
    storm.left=8;storm.distance=fmaxf(.1f,fminf(.8f,storm_unit()));
    storm.lead=storm.distance*6;storm.duration=.6f+.6f*storm_unit();
    ++storm.patches;
}
void lightning(float dt,bool reset){
    auto &a=lighting;
    a.flash=a.thunder=0;
    if(reset||a.rain<=0){storm.left=storm.age=0;if(a.rain<=0)return;}
    if(storm.left<=0)next_clap();
    if(storm.left<storm.lead){storm.lead=0;storm.age=.00001f;}
    storm.left-=dt;
    if(storm.left<=0){
        a.thunder=(1-storm.distance)*a.rain*.9f;
        next_clap();
    }
    if(a.storm<.99f)storm.age=0;
    if(storm.age>0){
        float old=storm.age;
        storm.age+=dt;
        float x;
        if(storm.age<.2f)x=storm.age*5+storm_unit()*.2f;
        else{
            x=(storm.age-.2f)/(storm.duration-.2f)+storm_unit()*.3f;
            if((random_storm()&15)<2)x=.8f+storm_unit()*.2f;
        }
        if(storm.age>=storm.duration)storm.age=0;
        if(old<=storm.duration*.5f&&storm.age>storm.duration*.5f&&(random_storm()&15)<6)++storm.patches;
        a.flash=sat(x)*(1-storm.distance)*.8f;
    }
    a.patches=storm.patches;
}
float blend(float a,float b,float t){return a+(b-a)*t;}
float sky_mix(float a,float b){return blend(a,b,wx.t);}
unsigned byte(float a){return unsigned(sat(a)*255+.5f);}
unsigned rgb(const float *c){return 0xff000000u|(byte(c[0])<<16)|(byte(c[1])<<8)|byte(c[2]);}
unsigned profile(unsigned i){
    if(!map.handle||i>=map.bytes-sizeof(Grid))return 0;
    unsigned key=i/1024;
    for(auto &t:tiles)if(t.index==key)return t.id[i&1023]<22?t.id[i&1023]:0;
    Tile &t=tiles[turn++%4];
    unsigned at=sizeof(Grid)+key*1024,n=map.bytes-at;
    t.index=~0u;
    if(!map.read(at,t.id,n<1024?n:1024))return 0;
    t.index=key;
    return t.id[i&1023]<22?t.id[i&1023]:0;
}
void load_grid(unsigned id){
    char path[48];snprintf(path,sizeof path,"data\\w%u.grid",id);
    if(!map.open(path)||!map.read(0,&grid,sizeof grid)||!grid.width||!grid.height||
        grid.width>65536||grid.height>65536||!grid.subdiv||!(grid.cell>0)){
        map.close();grid={1,1,1,1,0,0};
    }
    world=id;
    for(auto &t:tiles)t.index=~0u;
    personal=0;
}
// VIWorld::GetProfileBlend samples four cell centers. The strongest weight
// picks the dome. Linear properties are summed independently.
Profile at(const float *v){
    float s=grid.subdiv/grid.cell,cell=1/s;
    float x=v[0]-grid.x+grid.cell*.5f-cell*.5f,z=v[2]-grid.z+grid.cell*.5f-cell*.5f;
    unsigned c=(unsigned)fminf(grid.width-1,fmaxf(0,x*s)),r=(unsigned)fminf(grid.height-1,fmaxf(0,z*s));
    float fx=sat((x-c*cell)*s),fz=sat((z-r*cell)*s);
    unsigned i=r*grid.width+c,j=i+(c+1<grid.width),down=(r+1<grid.height?grid.width:0);
    unsigned p[]={profile(i),profile(j),profile(i+down),profile(j+down)};
    float w[]={(1-fx)*(1-fz),fx*(1-fz),(1-fx)*fz,fx*fz};
    Profile o{};int k=0;
    for(int l=0;l<4;l++){
        if(w[l]>w[k])k=l;
        auto &a=table.profile[p[l]];
        o.near_z+=a.near_z*w[l];o.far_z+=a.far_z*w[l];
        o.overcast+=a.overcast*w[l];o.lava+=a.lava*w[l];
        for(int q=0;q<3;q++)o.color[q]+=a.color[q]*w[l];
    }
    lighting.profile=p[k];
    o.sky=table.profile[p[k]].sky;o.music=table.profile[p[k]].music;
    plane=p[k]==20;
    return o;
}
void clouds(unsigned type,unsigned sky,float seconds,bool jump,float hour){
    auto &a=lighting;
    if(type>6)type=0;
    if(type)sky=2;
    if(sky>2)sky=0;
    if(jump)wx={sky,sky,type,type,1,false};
    if(!wx.active&&(sky!=wx.to||type!=wx.target))wx={wx.to,sky,wx.target,type,.00001f,true};
    if(wx.active){
        wx.t=sat(wx.t+seconds/30);
        if(wx.t>=1)wx={wx.to,wx.to,wx.target,wx.target,1,false};
    }
    const float levels[]={0,.15f,.5f,1,.15f,.5f,1};
    float strength=sky_mix(levels[wx.type],levels[wx.target]);
    float snow=wx.type>=4?(wx.target>0&&wx.target<4?1-wx.t:1):
               wx.type?(wx.target>=4?wx.t:0):(wx.target>=4?1:0);
    a.rain=strength*(1-snow);a.snow=strength*snow;
    a.storm=sky_mix(wx.from==2,wx.to==2);
    a.stars=(hour<6?1-hour/6:hour>18?(hour-18)/6:0)*(1-a.storm);
}
void liquid(unsigned flags){
    auto &a=lighting;
    a.submerged=flags&15;
    if(!a.submerged)return;
    a.near_z=0;
    float t[3]={0,.5f,1};float cap=20;
    if(!(flags&1)){
        if(flags&4){a.fog[0]=1;a.fog[1]=a.fog[2]=0;a.far_z=fminf(20,a.far_z);return;}
        if(flags&2){t[0]=.18f;t[1]=.56f;t[2]=.313f;}
        else{t[0]=70/255.f;t[1]=65/255.f;t[2]=50/255.f;cap=5;}
    }
    for(int k=0;k<3;k++)a.fog[k]=fmaxf(.4f,a.sun[k])*t[k];
    a.far_z=fminf(cap,a.far_z);
}
bool select_grid(unsigned id){
    if(!ready){
        ready=media_load("data\\sky.idx",&table,sizeof table)&&!memcmp(table.magic,"XS01",4);
        // Older XS01 packs end after the hourly profile. A missing shadow
        // material is the same as the PS2 dictionary lookup failing.
        if(ready&&(!media_fetch("data\\sky.idx",sizeof table,&shadow,sizeof shadow)||
           shadow.texture!=0x69466b58u||shadow.width!=64||shadow.height!=64||
           shadow.mips!=1||shadow.bytes!=5120||shadow.blend!=3))shadow={};
    }
    if(ready&&id!=world)load_grid(id);
    return ready;
}
}
// VIScene::CalcFarPlane uses the four terrain profiles even indoors.
// Environment flags can shorten the fog independently of this projection.
extern "C" float sky_distance(unsigned id,const float *eye){
    if(!select_grid(id))return 900;
    const float z=at(eye).far_z;
    return z>1&&z<1050?z:900;
}
extern "C" unsigned sky_prepare(const RwlFrame *v,unsigned id,unsigned ticks,float hour,unsigned weather,const Regional *regional){
    auto &a=lighting;
    a={};
    if(!select_grid(id)){a.far_z=200;a.near_z=160;for(float &x:a.ambient)x=.78f;return 0xff839eb8;}
    const bool changed=weather_world!=id;
    weather_world=id;
    float dt=changed?0:fminf(1,(ticks-last)*.001f);last=ticks;
    a.seconds=dt;
    Profile p=at(v->camera_origin);
    hour=fminf(23.99999f,fmaxf(0,hour));angle=hour*.2617993f;
    a.hour=hour;
    const bool local=regional&&regional->world==id&&regional->look>0;
    clouds(weather,local?2:p.sky,dt,changed,hour);
    if(changed)shelter=0;
    shelter=sat(shelter+(weather_sheltered(v->walker,id)?dt:-dt));
    a.roof=shelter;
    if(local){
        a.rain=sat(regional->rain);a.snow=sat(regional->snow);
        a.whiteout=sat(regional->whiteout);a.sand=sat(regional->sand);
        float gust=sat(regional->gust);
        for(int j=0;j<2;j++)a.wind[j]=fminf(50,fmaxf(-50,regional->wind[j]))*gust;
        a.wind_volume=sat(regional->volume)*(1-.86f*shelter);
        a.storm=fmaxf(a.storm,sat(regional->look));a.stars*=1-a.storm;
    }
    lightning(dt,changed);
    a.near_z=p.near_z;a.far_z=fminf(900,p.far_z);a.lava=p.lava;a.music=p.music;
    const int h=int(hour);
    const Hour &l=table.hour[h],&r=table.hour[(h+1)%24];
    const float f=hour-h,k=a.storm*p.overcast;
    float d=0;
    for(int j=0;j<3;j++){
        auto mix=[&](const float b[2][3],const float c[2][3],float t){
            return blend(blend(b[0][j],c[0][j],f),blend(b[1][j],c[1][j],f),t);};
        a.ambient[j]=mix(l.ambient,r.ambient,k);
        a.sun[j]=mix(l.sun,r.sun,k);
        a.fog[j]=mix(l.sky,r.sky,a.storm)*p.color[j];
        float q=-blend(l.direction[j],r.direction[j],f);
        a.light_dir[j]=q;d+=q*q;
    }
    if(d>0){float inv=1/sqrtf(d);for(auto &x:a.light_dir)x*=inv;}
    if(a.flash>0){
        // 00884088: a flash whitens the sun and uses hour ten's direction.
        // Shelter is our proxy for the scene soundtrack's outdoor fraction.
        for(int j=0;j<3;j++){
            a.sun[j]+=(1-a.sun[j])*a.flash*(j==2?1.f:.9f)*(1-shelter);
            a.light_dir[j]=-table.hour[10].direction[j];
        }
    }
    a.tint=rgb(a.fog);
    if(local){
        const float weight=sat(regional->look);
        const float near_z=fmaxf(0,regional->near_z),far_z=fmaxf(1,regional->far_z);
        a.near_z=blend(a.near_z,blend(near_z,fmaxf(near_z,6),shelter),weight);
        a.far_z=fminf(a.far_z,blend(a.far_z,far_z*(1+3*shelter),weight));
        a.near_z=fminf(a.near_z,a.far_z-.1f);
        // The host sends two different strengths. The first determines
        // visibility on the ground. Only snow, sand and whiteout tint the zenith.
        const float top=fminf(weight,sat(regional->sky));
        float zenith[3];
        for(int j=0;j<3;j++){
            const float storm_color=sat(regional->color[j]);
            zenith[j]=blend(a.fog[j],storm_color,top*(1-a.flash));
            a.fog[j]=blend(a.fog[j],storm_color,weight*(1-a.flash));
        }
        a.tint=rgb(zenith);
    }
    unsigned flags=0;media_room(v->camera_origin,nullptr,&flags);
    liquid(flags);
    bool dark=hour<6||hour>16||((a.rain+a.snow)>0&&1-shelter>.05f&&a.storm>.5f);
    personal=fminf(20,fmaxf(0,personal+(dark?2:-2)*dt));
    if(!v->portrait&&personal>.01f){
        a.point[a.lights++]={{v->walker[0],v->walker[1]+3,v->walker[2]},1/personal,{1,.69f,.36f}};
    }
    // VIRaster::MaxPointLights at 00821fc8 returns one. The placed-light
    // query requires two slots and the first is reserved for the player.
    return rgb(a.fog);
}
extern "C" const Surface *sky_texture(unsigned n){return ready&&n<8?table.textures+n:nullptr;}
extern "C" const Surface *sky_shadow(){return ready&&shadow.bytes?&shadow:nullptr;}
extern "C" int sky_more(unsigned sprite,const Surface *base){
    return sprite==0&&!base->layer&&wx.active&&wx.t<.5f&&wx.from!=wx.to;
}
extern "C" int sky_pass(unsigned sprite,const Surface *base,Surface *dest,int overlay){
    *dest=*base;
    if(sprite>=2){
        float value=sprite==3?1-2*lighting.storm:1-lighting.storm;
        dest->rgba[3]=byte(value);
        return dest->rgba[3]!=0;
    }
    if(lighting.haze>0){dest->alpha=0;dest->blend=3;}
    for(int i=0;i<3;i++)dest->rgba[i]=sky_gradient?255:uint8_t(lighting.tint>>(16-i*8));
    if(sprite==1||base->layer>1)return 1;
    unsigned choice=wx.to;float alpha=base->layer?64:255;
    if(wx.active&&wx.to!=wx.from){
        if(wx.t<.5f){
            if(!overlay)choice=wx.from;
            if(overlay)alpha=wx.t*510;
            if(base->layer)alpha=64*(1-2*wx.t);
        }else if(base->layer)alpha=64*(2*wx.t-1);
    }
    const auto &t=table.textures[choice];
    if(t.bytes){
        dest->texture=t.texture;dest->offset=t.offset;dest->bytes=t.bytes;
        dest->width=t.width;dest->height=t.height;dest->mips=t.mips;
    }
    dest->blend=3;dest->rgba[3]=uint8_t(alpha);
    return dest->rgba[3]!=0;
}
// Keep the original cloudy sky overhead in rain. Regional storm colours
// meet the world fog at the horizon. The elevation band follows the host
// reference client's storm_sky_share, evaluated on the original dome.
extern "C" void sky_vertex_tint(const float p[3],float color[3]){
    float y=p[1],yy=y*y,rr=p[0]*p[0]+yy+p[2]*p[2];
    if(y<=0||yy<=.34f*.34f*rr){__builtin_memcpy(color,lower_sky,12);return;}
    if(yy>=.57f*.57f*rr){__builtin_memcpy(color,upper_sky,12);return;}
    float u=(y/sqrtf(rr)-.34f)*(1.f/.23f);
    u=u*u*(3.f-2.f*u);
    for(int j=0;j<3;j++)color[j]=blend(lower_sky[j],upper_sky[j],u);
}
extern "C" void sky_draw(const RwlFrame *v){
    if(!ready||lighting.submerged)return;
    const unsigned low=rgb(lighting.fog);
    sky_gradient=low!=lighting.tint;
    if(sky_gradient)for(int i=0;i<3;i++){
        lower_sky[i]=uint8_t(low>>(16-i*8))/255.f;
        upper_sky[i]=uint8_t(lighting.tint>>(16-i*8))/255.f;
    }
    Place p{};p.scale=1;memset(p.color,255,4);memcpy(p.pos,v->camera_origin,12);
    for(unsigned k=plane;k<5;k++){
        if((k<2&&k!=unsigned(plane))||(k>=2&&(plane||lighting.storm>=1)))continue;
        auto &ref=table.mesh[k];
        auto m=media_mesh(MEDIA_SKY,ref.at,ref.size);
        if(!m)continue;
        p.slot=k;
        float w=angle+(k==4?3.14159274f:0),s=sinf(w),c=cosf(w),z=k==3?1-lighting.storm:1;
        float body[]={c*z,s*z,0,0, -s*z,c*z,0,0, 0,0,z,0, s*35,-c*35,0,1};
        Draw call{MEDIA_SKY,m,&p,nullptr,0,k>=2?body:nullptr,0xffffffffu,nullptr,0,0,0,0,ref.at,0,nullptr,nullptr,0};
        draw_model(&call);
    }
}
