// VIParticleSprite and VIParticleSystem. Preserve spawn carry, per-particle
// variation, gradient indexing, emitter space and the eight-frame time filter.
#include "effects.h"
#include "sky.h"
#include "disk.hpp"
#include <cmath>
#include <cstring>
#include <cstdio>
namespace {
struct V {float x,y,z;};
V add(V a,V b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
V sub(V a,V b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
V mul(V a,float f){return {a.x*f,a.y*f,a.z*f};}
bool any(V a){return a.x!=0||a.y!=0||a.z!=0;}
struct Basis {V a,b,c;};
V turn(V v,const Basis &m){return add(add(mul(m.a,v.x),mul(m.b,v.y)),mul(m.c,v.z));}
uint64_t seed=1;
unsigned random31(){seed=seed*6364136223846793005ULL+1;return unsigned(seed>>32)&0x7fffffff;}
float variation(){
    float a=float(random31()),b=float(random31());
    return (a-b)*4.65661287e-10f;
}
Basis rotated(V var){
    float i=var.x*variation(),j=var.y*variation(),h=var.z*variation();
    float si=sinf(i),ci=cosf(i),sj=sinf(j),cj=cosf(j),sh=sinf(h),ch=cosf(h);
    return {{ch*ci+sh*sj*si,sh*cj,-ch*si+sh*sj*ci},
            {-sh*ci+ch*sj*si,ch*cj,sh*si+ch*sj*ci},
            {cj*si,-sj,cj*ci}};
}
struct Def {
    unsigned id,space,config,pattern;
    float friction,birth,birth_var,life,life_var,speed,speed_var,begin,begin_var,
          end,end_var,inherit,delta,repeat,gravity;
    V inner,inner_var,outer,outer_var,nozzle,nozzle_var;
    float gradient[32][4];
};
static_assert(sizeof(Def)==660);
struct Particle {V pos,vel;float age,rate,size,growth,drag,gravity,repeat;unsigned cell;int next;};
struct Emitter {
    EmitterSource source;
    unsigned owner,slot,time,tint;
    float carry;
    V position,prior;
    Basis basis;
    int first,last;
    bool used,burst,relative,recolor;
    float hue[3];
    V attractor;float strength;
    Motif motifs[6];int count;
};
struct Cache {Def d;unsigned kind,at,stamp;};
constexpr int capacity=2000;
client::File files[MEDIA_FILES];
Particle pool[capacity];
int head;
Emitter emitters[160];
Cache cache[128];
SpriteQuad quads[256];
float dt,history[8];
unsigned tick;
const Def *definition(const EmitterSource &s){
    // VIWndFishing::LoadTargetEffect builds this definition at runtime.
    if(s.kind==MEDIA_ACTOR&&s.at==0xffffffffu&&s.id==0x2b6bf329){
        static Def water{};
        if(!water.id){
            water.id=s.id;water.nozzle={0,1,0};water.nozzle_var={.39f,.39f,.39f};
            water.birth=100;water.life=.8f;water.speed=2;water.begin=water.end=.2f;
            water.gravity=-5;water.repeat=1;
            for(unsigned i=0;i<32;i++){
                auto &g=water.gradient[i];g[0]=g[1]=.8f+.2f*(float(i)/32);g[2]=g[3]=1;
            }
        }
        return &water;
    }
    if(s.kind>=MEDIA_FILES||s.size<sizeof(Def))return nullptr;
    auto &cf=files[s.kind];Cache *old=cache;
    for(auto &c:cache){
        if(c.stamp&&c.kind==s.kind&&c.at==s.at&&c.d.id==s.id){c.stamp=tick;return &c.d;}
        if(c.stamp<old->stamp)old=&c;
    }
    old->stamp=0;
    if(!cf.read(s.at,&old->d,sizeof(Def))||old->d.id!=s.id||
       old->d.pattern>(s.size-sizeof(Def))/sizeof(V))return nullptr;
    old->kind=s.kind;old->stamp=tick;old->at=s.at;return &old->d;
}
const Def *mix(const Emitter &e,const Def *base,Def &result){
    if(!base||!e.count)return base;
    const Def original=*base;
    result=original;
    for(int i=0;i<e.count;i++){
        const Motif &m=e.motifs[i];
        if(!(m.factor>0))continue;
        auto ref=e.source;ref.at=m.at;ref.size=m.size;
        const Def *d=definition(ref);if(!d)continue;
        // All words after the four-word header are floating-point attributes.
        // Each motif contributes its difference from the original, not
        // from the result of the preceding motif.
        for(unsigned j=16;j<sizeof(Def);j+=4){
            float a,b,o;
            memcpy(&a,(const char*)&original+j,4);
            memcpy(&b,(const char*)d+j,4);
            memcpy(&o,(const char*)&result+j,4);
            o+=(b-a)*m.factor;
            memcpy((char*)&result+j,&o,4);
        }
    }
    return &result;
}
void spawn(Emitter &e,const Def &a,int once){
    V delta=sub(e.position,e.prior);
    if(e.relative)delta={};
    float n=(a.birth+variation()*a.birth_var)*dt+e.carry;
    if(a.delta)n+=sqrtf(delta.x*delta.x+delta.y*delta.y+delta.z*delta.z)*a.delta;
    int count=int(n);e.carry=n-count;
    if(once)count=int(a.birth);
    if(count<=0||head<0)return;
    V at=e.relative?V{}:e.prior;
    V step=mul(delta,1.f/count);
    for(int i=0;i<count&&head>=0;i++){
        int index=head;auto &p=pool[index];head=p.next;
        if(e.last>=0)pool[e.last].next=index;else e.first=index;
        e.last=index;
        p={};p.next=-1;p.pos=at;
        if(a.pattern){
            V v{};
            unsigned off=e.source.at+sizeof(Def)+sizeof(V)*(random31()%a.pattern);
            if(files[e.source.kind].read(off,&v,sizeof v))p.pos=add(at,e.relative?v:turn(v,e.basis));
        }
        at=add(at,step);
        float life=fminf(1000,fmaxf(0,a.life+variation()*a.life_var));
        p.rate=life>0?1/life:1e6f;
        p.drag=a.friction;p.gravity=a.gravity;p.repeat=a.repeat;
        if(a.config==2)p.cell=5+random31()%2;
        if(a.config==3||a.config==4)p.cell=1+random31()%a.config;
        p.size=(a.begin+variation()*a.begin_var)*.5f;
        p.growth=((a.end+variation()*a.end_var)*.5f-p.size)*p.rate;
        V offset{},dir=a.nozzle;
        if(any(a.nozzle_var))dir=turn(dir,rotated(a.nozzle_var));
        if(any(a.outer)||any(a.outer_var)){
            Basis b=rotated(a.outer_var);offset=turn(a.outer,b);dir=turn(dir,b);
        }
        if(any(a.inner)||any(a.inner_var)){
            Basis b=rotated(a.inner_var);offset=turn(add(offset,a.inner),b);dir=turn(dir,b);
        }
        if(!e.relative){offset=turn(offset,e.basis);dir=turn(dir,e.basis);}
        p.pos=add(p.pos,offset);p.vel=mul(dir,a.speed+variation()*a.speed_var);
        if(a.inherit&&dt>0)p.vel=add(p.vel,mul(delta,a.inherit/dt));
    }
}
void release(Emitter &e){
    if(e.first>=0){pool[e.last].next=head;head=e.first;}
    e.used=false;
}
}
extern "C" void effects_open(unsigned world){
    char name[48];snprintf(name,sizeof name,"data\\w%u.pfx",world);
    files[MEDIA_WORLD].open(name);
    files[MEDIA_ACTOR].open("data\\actors.pfx");
    memset(emitters,0,sizeof emitters);memset(cache,0,sizeof cache);
    head=0;for(int i=0;i<capacity;i++)pool[i].next=i==capacity-1?-1:i+1;
    for(auto &d:history)d=1/30.f;
    dt=0;tick=0;seed=1;
}
extern "C" void effects_begin(){++tick;}
extern "C" void effects_move(const EmitterSource *s,unsigned owner,unsigned slot,const float *m,unsigned tint,int once){
    effects_attached(s,owner,slot,m,tint,once,-2);
}
extern "C" void effects_attached(const EmitterSource *s,unsigned owner,unsigned slot,const float *m,unsigned tint,int once,int relative){
    if(!s)return;
    const Def *a=definition(*s);
    if(!a)return;
    Emitter *e=nullptr,*free_slot=nullptr;
    for(auto &x:emitters){
        if(!x.used){if(!free_slot)free_slot=&x;continue;}
        if(x.owner==owner&&x.slot==slot&&x.source.kind==s->kind&&x.source.at==s->at){e=&x;break;}
    }
    V at{m[12],m[13],m[14]};
    if(!e){
        if(!free_slot)return;
        e=free_slot;*e={};e->first=e->last=-1;e->source=*s;
        e->owner=owner;e->slot=slot;e->used=true;e->position=at;
    }
    if(e->time==tick)return;
    e->time=tick;e->relative=relative<0?a->space!=0:relative!=0;
    e->recolor=relative!=-2&&tint!=0;
    e->tint=relative==-2?tint:0xffffffffu;
    if(e->recolor){
        float r=(tint>>16)&255,g=(tint>>8)&255,b=tint&255;
        float hi=fmaxf(r,fmaxf(g,b)),lo=fminf(r,fminf(g,b));
        float sat=hi?(hi-lo)/hi:0,k=hi?(sat+(1-sat)*hi/255)/hi:0;
        e->hue[0]=r*k;e->hue[1]=g*k;e->hue[2]=b*k;
    }
    e->basis={{m[0],m[1],m[2]},{m[4],m[5],m[6]},{m[8],m[9],m[10]}};
    e->prior=e->position;e->position=at;
    Def local;
    if(!once||!e->burst)spawn(*e,*mix(*e,a,local),once);
    e->burst=once!=0;
}
extern "C" void effects_tune(unsigned owner,unsigned slot,const float *target,float strength,const Motif *sets,int count){
    for(auto &e:emitters)if(e.used&&e.owner==owner&&e.slot==slot&&e.source.kind==MEDIA_ACTOR){
        e.strength=target?strength:0;
        if(target)memcpy(&e.attractor,target,12);
        e.count=count<6?count:6;
        if(e.count)memcpy(e.motifs,sets,sizeof(Motif)*e.count);
        break;
    }
}
extern "C" void effects_emit(const Place *p,const Special *d,unsigned zone,unsigned placement){
    if(!d->extra[1])return;
    EmitterSource src{MEDIA_WORLD,d->id,d->extra[0],d->extra[1],d->params[3],d->params[2],d->surface};
    const float scale=p->scale>0?p->scale:1,c=cosf(p->yaw)*scale,s=sinf(p->yaw)*scale;
    float m[]={c,0,-s,0,0,scale,0,0,s,0,c,0,p->pos[0],p->pos[1],p->pos[2],1};
    effects_move(&src,zone,placement,m,0xffffffff,0);
}
extern "C" void effects_draw(){
    float d=fminf(.1f,lighting.seconds),sum=d;
    for(int j=0;j<7;j++)sum+=history[j];
    for(int j=7;j>0;j--)history[j]=history[j-1];
    history[0]=d;dt=sum*.125f;
    for(auto &e:emitters){
        if(!e.used)continue;
        Def local;
        const Def *a=mix(e,definition(e.source),local);
        if(!a){release(e);continue;}
        const auto &s=e.source;
        int z=(s.ztest?1:0)|(s.zwrite?2:0);
        int prev=-1,n=0;
        for(int i=e.first;i>=0;){
            auto &p=pool[i];int next=p.next;
            auto &q=quads[n++];
            V pos=e.relative?add(turn(p.pos,e.basis),e.position):p.pos;
            memcpy(q.pos,&pos,12);q.width=q.height=p.size;q.frame=p.cell<<2;
            int gi=int(p.age*31*p.repeat)&31;
            for(int j=0;j<4;j++)q.rgba[j]=a->gradient[gi][j]*float((e.tint>>(8*(j==3?3:2-j)))&255)/255;
            if(e.recolor){
                float value=fmaxf(q.rgba[0],fmaxf(q.rgba[1],q.rgba[2]));
                for(int j=0;j<3;j++)q.rgba[j]=e.hue[j]*value;
            }
            if(n==256){draw_quads(s.kind,&s.surface,quads,n,z);n=0;}
            p.pos=add(p.pos,mul(p.vel,dt));
            p.vel=mul(p.vel,1-p.drag*dt);
            if(e.strength){
                V dir=sub(e.attractor,p.pos);float d=dir.x*dir.x+dir.y*dir.y+dir.z*dir.z;
                if(d>0)p.vel=add(p.vel,mul(dir,dt*e.strength/sqrtf(d)));
            }
            p.vel.y+=p.gravity*dt;
            p.age+=dt*p.rate;p.size+=p.growth*dt;
            if(p.age>=1){
                if(prev<0)e.first=next;else pool[prev].next=next;
                if(e.last==i)e.last=prev;
                p.next=head;head=i;
            }else prev=i;
            i=next;
        }
        if(n)draw_quads(s.kind,&s.surface,quads,n,z);
        if(e.time!=tick&&e.first<0)release(e);
    }
}
