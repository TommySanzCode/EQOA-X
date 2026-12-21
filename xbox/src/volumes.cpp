// The four card effects and flock actors of a 0xC300 volume. The camera
// supplies a billboard basis, while the volume placement controls the center.
#include "effects.h"
#include "actors.h"
#include "frustum.hpp"
#include "sky.h"
#include <cmath>
#include <cstring>
namespace {
using P=Place;
struct V{float x,y,z;};
V operator+(V a,V b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
V operator-(V a,V b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
V operator*(V a,float k){return {a.x*k,a.y*k,a.z*k};}
float length(V v){return sqrtf(v.x*v.x+v.y*v.y+v.z*v.z);}
V normal(V v){float s=length(v);return s>0?v*(1/s):V{};}
float sat(float x){return fmaxf(0,fminf(1,x));}
V read(const float *p){return {p[0],p[1],p[2]};}
void put(float *p,V v){memcpy(p,&v,12);}
uint64_t seed;
unsigned rnd(){seed=seed*6364136223846793005ULL+1;return (seed>>32)&0x7fffffff;}
float noise(){float a=rnd(),b=rnd();return (a-b)*4.65661287e-10f;}
float rand255(){return float((rnd()*131)&255)/255;}
struct Basis {
    V origin;float c,s,scale;
    explicit Basis(const P &p):origin(read(p.pos)),c(cosf(p.yaw)),s(sinf(p.yaw)),scale(p.scale>0?p.scale:1){}
    V point(V v)const{return origin+V{v.x*c+v.z*s,v.y,v.z*c-v.x*s}*scale;}
};
struct Cards {V leaf[2][30][4],fog[8][4],dust[60][4],past[4];} cards;
float card_extent;
void measure(const V (&v)[4]){
    for(V p:v)card_extent=fmaxf(card_extent,fmaxf(fabsf(p.x),fabsf(p.y)));
}
// Project the maximum billboard half-extents onto the side planes once per
// field. Keep a little room for camera rounding at large world coordinates.
// Leave near clipping to draw_fans and avoid the ill-conditioned far plane.
struct CardBounds {
    float reach[4];
    void set(const frustum::View &view,V right,V up,float width,float height){
        for(int j=0;j<4;j++){
            const auto &p=view.planes[j];
            float x=fabsf(p.x*right.x+p.y*right.y+p.z*right.z);
            float y=fabsf(p.x*up.x+p.y*up.y+p.z*up.z);
            reach[j]=card_extent*(x*width+y*height)+.125f*p.length;
        }
    }
    bool outside(const frustum::View &view,V center)const{
        for(int j=0;j<4;j++){
            const auto &p=view.planes[j];
            if(p.x*center.x+p.y*center.y+p.z*center.z+p.w < -reach[j])return true;
        }
        return false;
    }
};
struct Puff {
    V pos;
    float width,height,life,age,end,rate;
    int base,frame,state;
};
struct Field {
    unsigned zone,slot,id,stamp,now,first,count;
    const P *p;const Special *d;
};
struct Bird {
    V pos,hpr,dir;
    float yaw,turn_rate,vertical;
};
struct Flock {
    unsigned zone,slot,stamp;
    V destination;float time;
    Bird birds[16];
};
constexpr unsigned rooms=192,limit=4096;
Field fields[rooms];Flock flocks[12];
Puff particles[2][limit];
EffectFan fans[128];
unsigned frame,used;
bool loaded;
float daytime(float start,float end){
    float span=fabsf(start-end),h=lighting.hour;
    if(span<=.25f)return start<end?0:1;
    if(span>=23.75f)return start<end?1:0;
    if(end<start){if(h<end)h+=24;end+=24;}
    if(start<=h&&h<=end)return 1;
    const float ramp=1/12.f;
    if(end+ramp<h)h-=24;else if(h<start-ramp)h+=24;
    return h<=start?sat((h-start+ramp)/ramp):sat((end+ramp-h)/ramp);
}
void card(Puff &x,V size,int type,float strength,bool seed,float dt){
    if(x.state){
        if(type==1){
            if(x.state==1)x.pos.y-=x.width*dt;
            if(x.state==1||x.age>=1){x.age+=dt*30;if(x.age>=30)x.age=0;}
            else x.life-=dt*.6f;
            if(x.pos.y<-size.y*.5f)x.state=2;
            if(x.life<0)x.state=0;
        }else{
            x.age+=dt;
            if(type==4)x.frame=(int(x.age/x.life*60*x.rate)+x.base)%60;
            if(x.age>=x.life)x.state=0;
        }
        return;
    }
    x={};x.state=1;
    if(type==1){
        x.pos={size.x*.5f*noise(),size.y*.5f*(seed?noise():1),size.z*.5f*noise()};
        x.width=rand255()*.8f+.5f;x.life=1;x.age=rnd()%30;x.base=rnd()&1;
    }else if(type==2){
        x.pos={size.x*.5f*noise(),size.y*.5f,size.z*.5f*noise()};
        x.width=(rand255()*.4f+1.5f)*.5f;x.height=size.y*(rand255()*.2f+.8f);
        x.life=(1-strength)*60+4+rand255()*((1-strength)*10+2);
    }else if(type==3){
        x.width=(rand255()+2)*2;x.height=size.y*(rand255()*.15f+.85f);
        x.pos={size.x*.5f*noise(),0,size.z*.5f*noise()};
        x.frame=rnd()&7;x.life=rand255()*30+10;x.age=seed?x.life*rand255():0;
    }else{
        x.width=(rand255()+2)*(strength+1);x.height=(rand255()+2)*(strength+1);
        x.pos={-size.x*.5f-size.x*.25f*rand255(),size.y*.5f*noise(),size.z*.5f*noise()};
        x.end=size.x*.5f+size.x*.25f*rand255();
        x.base=x.frame=rnd()&60;x.rate=rand255()*.5f+.5f;
        x.life=(rand255()*.7f+1)*(2-strength);x.age=seed?x.life*rand255():0;
    }
}
void flock(const Field &f,const Basis &m,V size,float dt){
    const auto &par=f.d->volume;
    if(!media_actor(par.body))return;
    unsigned count=unsigned(fmaxf(1,fminf(16,par.density*8+1)));
    Flock *slot=nullptr,*available=nullptr;
    for(auto &s:flocks){
        if(s.stamp&&s.zone==f.zone&&s.slot==f.slot){slot=&s;break;}
        if(!available||s.stamp<available->stamp)available=&s;
    }
    if(!slot){
        if(available->stamp==frame)return;
        slot=available;*slot={};slot->zone=f.zone;slot->slot=f.slot;
        for(unsigned i=0;i<count;i++){
            Bird &b=slot->birds[i];
            b.hpr.z=noise()*.2f;b.hpr.y=noise()*.2f;b.hpr.x=noise()*.2f;
            b.pos.z=noise()*3;b.pos.y=noise()*3;b.pos.x=noise()*3;
            b.dir={0,0,1};b.turn_rate=noise()*.3f+1;b.vertical=noise()*.3f+1;
        }
    }
    Flock &a=*slot;a.stamp=frame;
    if(a.time<=0){
        a.time=(rnd()/131)%9+3;
        a.destination={size.x*.5f*noise(),size.y*.5f*noise(),size.z*.5f*noise()};
    }
    a.time-=dt;
    V force[16]{};
    for(unsigned i=0;i<count;i++){
        Bird &b=a.birds[i];V sep{},align{},center{};int nearby=0;
        for(unsigned j=0;j<count;j++){
            if(i==j)continue;
            auto &c=a.birds[j];V diff=b.pos-c.pos;float dist=length(diff);
            if(dist>=2||dist<=0)continue;
            sep=sep+diff*(1/(dist*dist));align=align+c.dir*(1/dist);center=center+c.pos;++nearby;
        }
        if(nearby){
            center=normal(center*(1.f/nearby)-b.pos);align=align*(1.f/nearby);
            float d=length(align);if(d>0)align=(align*(1/d)-b.dir)*(1/d);
        }
        force[i]=sep+align+center+(a.destination-b.pos);
    }
    for(unsigned i=0;i<count;i++){
        auto &b=a.birds[i];auto &v=b.hpr;
        if(dt>0){
            V h=normal({force[i].x,0,force[i].z});
            float cross=h.z*b.dir.x-h.x*b.dir.z;
            float dot=(1-(h.x*b.dir.x+h.z*b.dir.z))*.00335f;
            if(cross>.05f)b.yaw-=dot;else if(cross<-.05f)b.yaw+=dot;
            b.yaw*=.94f;v.z=-b.yaw*9;
            v.x+=(b.yaw+v.y*.01f)*b.turn_rate*dt*30;
            v.y+=dt*(force[i].y>0?-.25f:.25f)*b.vertical;
            v.y=fmaxf(-.4712389f,fminf(.4712389f,v.y));
            b.pos=b.pos+b.dir*(dt*(v.y*2.4f+5)*.6f);
        }
        float si=sinf(v.x),ci=cosf(v.x),sj=sinf(v.y),cj=cosf(v.y),sh=sinf(v.z),ch=cosf(v.z);
        b.dir={cj*si,-sj,cj*ci};
        float tilt[]={ch*ci+sh*sj*si,sh*cj,-ch*si+sh*sj*ci,0,-sh*ci+ch*sj*si,ch*cj,sh*si+ch*sj*ci,0,
            b.dir.x,b.dir.y,b.dir.z,0,0,0,0,1};
        Creature c{};c.model=par.body;c.instance=0xb0000000|(f.zone<<20)|((f.slot&65535)<<4)|i;
        c.gait=v.y<0;c.scale=m.scale;c.heading=f.p->yaw;put(c.pos,m.point(b.pos));
        actors_flock(&c,tilt);
    }
}
}

extern "C" void volumes_reset(){
    if(!loaded&&media_fetch("data\\weather.bin",6600,&cards,sizeof cards)){
        for(const auto &v:cards.fog)measure(v);
        for(const auto &v:cards.dust)measure(v);
        measure(cards.past);
        loaded=true;
    }
    memset(fields,0,sizeof fields);memset(flocks,0,sizeof flocks);frame=0;seed=1;
}
extern "C" void volumes_begin(){++frame;used=0;}
extern "C" void volumes_add(const P *p,const Special *d,unsigned zone,unsigned placement){
    if(!loaded||d->volume.type<1||d->volume.type>5)return;
    Field *old=fields,*found=nullptr;
    for(auto &f:fields){
        if(f.stamp&&f.zone==zone&&f.slot==placement&&f.id==p->id){found=&f;break;}
        if(f.stamp<old->stamp)old=&f;
    }
    if(!found){
        if(old->stamp==frame)return;
        found=old;*found={};found->slot=placement;found->zone=zone;found->id=p->id;
    }
    if(found->stamp+1!=frame)found->count=0;
    found->p=p;found->d=d;found->stamp=frame;
}
extern "C" void volumes_draw(const RwlFrame *view,unsigned ms){
    V eye=read(view->camera_origin),dir=read(view->camera_direction);
    V right{view->view[0],view->view[4],view->view[8]},up{view->view[1],view->view[5],view->view[9]};
    V across=normal({dir.z,0,-dir.x});
    const auto *clip=view->projection[11]?&frustum::camera(view->combined,!view->portrait):nullptr;
    for(auto &f:fields){
        if(f.stamp!=frame)continue;
        const auto &p=*f.p;
        const auto &a=f.d->volume;
        int type=a.type;
        Basis m(p);
        V size=read(p.high)-read(p.low);
        float dist=length(eye-m.origin);
        if(dist>500||dist>=a.distance||a.distance<=0){f.count=0;continue;}
        float fade=sat(4*(1-dist/a.distance)),day=daytime(a.from,a.to);
        if(day<=0){f.count=0;continue;}
        float dt=fminf(.1f,(ms-f.now)*.001f);
        if(dt>=1/60.f)f.now=ms;else dt=0;
        if(type==5){flock(f,m,size,dt);continue;}
        if(!f.d->surface.bytes)continue;
        float total=(type==1?size.x*size.y*.4f:type==2?size.x*.5f:size.x*20)*a.density;
        unsigned count=unsigned(fminf(limit-used,fmaxf(1,total)));
        if(!count){f.count=0;continue;}
        Puff *src=particles[1-(frame&1)]+f.first,*dst=particles[frame&1]+used;
        unsigned previous=f.count;f.count=count;f.first=used;used+=count;
        float lean=0;
        if(type==2&&(a.flags&2)){
            float h=lighting.hour;lean=fmaxf(-1,fminf(1,(h-9)/3-1));
            day=sat(fminf(h-9,15-h));
        }
        float intensity=(type==1||type==4)?0:1,rgb[3];
        for(int j=0;j<3;j++)rgb[j]=fminf(1,intensity+lighting.ambient[j]+fmaxf(0,lighting.light_dir[1])*lighting.sun[j]);
        CardBounds bounds;
        if(clip&&type>=3){
            // Upper bounds from card() with rand255 in [0,1].
            float width=type==3?6.f:3.f*fabsf(1+a.strength);
            bounds.set(*clip,right,up,width*m.scale,(type==3?fabsf(size.y):width)*m.scale);
        }
        unsigned batch=0;
        for(unsigned i=0;i<count;i++){
            Puff &x=dst[i];x=i<previous?src[i]:Puff{};
            if(dt&&day>0)card(x,size,type,a.strength,i>=previous,dt);
            if(!x.state||(type==1&&i>=unsigned(day*count)))continue;
            EffectFan &out=fans[batch];
            if(type==1){
                auto &v=cards.leaf[x.base][int(x.age)%30];
                for(int j=0;j<4;j++)put(out.p[j],m.point(x.pos+v[j]));
                out.rgba[3]=x.life*fade;
            }else{
                float t=x.age/fmaxf(.0001f,x.life),k=sinf(t*3.1415927f)*(1-.5f*a.density);
                out.rgba[3]=fade*day*k*(type==2?1:a.strength);
                V center=m.point(x.pos);
                if(type==2){
                    for(int j=0;j<4;j++){
                        V side=across*((j==0||j==3?-1:1)*m.scale*x.width);
                        V base=j>=2?V{lean,-1,0}*(m.scale*x.height):V{};
                        put(out.p[j],center+side+base);
                    }
                }else{
                    if(type==3)center.y+=k*1.5f*m.scale;
                    else center=m.point({x.pos.x+(x.end-x.pos.x)*t,x.pos.y,x.pos.z});
                    // Ignore only drawing. All random draws, aging and pool
                    // writes already happened, even when the camera turns.
                    if(clip&&bounds.outside(*clip,center))continue;
                    const V *quad=type==3?cards.fog[x.frame]:x.frame<60?cards.dust[x.frame]:cards.past;
                    for(int j=0;j<4;j++)put(out.p[j],center+right*(quad[j].x*x.width*m.scale)+up*(quad[j].y*x.height*m.scale));
                }
            }
            memcpy(out.rgba,rgb,sizeof rgb);
            if(++batch==128){draw_fans(MEDIA_WORLD,&f.d->surface,fans,batch);batch=0;}
        }
        if(batch)draw_fans(MEDIA_WORLD,&f.d->surface,fans,batch);
    }
}
