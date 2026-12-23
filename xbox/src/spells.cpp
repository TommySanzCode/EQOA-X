// Native, fixed-capacity adaptation of vi::spell's effect/list/event drivers.
// Data and sound references are original dictionary keys, never desktop handles.
#include "spells.h"
#include "port.h"
#include "session.h"
#include "disk.hpp"
#include "effects.h"
#include "sound.h"
#include "audible.hpp"
#include "sky.h"
#include <cstring>
#include <cmath>
namespace {
constexpr unsigned none=~0u;
struct V{float x,y,z;};
V add(V a,V b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
V sub(V a,V b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
V mul(V a,float k){return {a.x*k,a.y*k,a.z*k};}
float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
float mag(V a){return sqrtf(dot(a,a));}
V unit(V a){float d=mag(a);return d>.000001f?mul(a,1/d):V{};}
V lerp(V a,V b,float f){return add(a,mul(sub(b,a),f));}
V at(const float *p){return {p[0],p[1],p[2]};}
void put(float *p,V a){p[0]=a.x;p[1]=a.y;p[2]=a.z;}
float clamp(float n){return fmaxf(0,fminf(1,n));}
unsigned rng=1;
unsigned next(){rng=rng*0x41c64e6du+12345;return (rng>>16)&32767;}
float jitter(float k){return (next()*(2.f/32767)-1)*k;}
struct Matrix{
    float v[16];
    void basis(V r,V u,V f,V x){put(v,r);put(v+4,u);put(v+8,f);put(v+12,x);v[15]=1;}
    V pos()const{return at(v+12);}
    V rotate(V p)const{return add(add(mul(at(v),p.x),mul(at(v+4),p.y)),mul(at(v+8),p.z));}
    V transpose(V p)const{return {dot(at(v),p),dot(at(v+4),p),dot(at(v+8),p)};}
};
Matrix facing(V p,V dir){
    V f=unit(dir),r=unit(cross({0,1,0},f));
    if(dot(r,r)<.5f)r={1,0,0};
    Matrix m{};m.basis(r,unit(cross(f,r)),f,p);return m;
}
struct Script{unsigned key,offset,count[3];};
struct Event{int op,arg;unsigned id;int flags,duration;float f[6];};
struct Pattern{unsigned id,hash,at,bytes;};
static_assert(sizeof(Script)==20&&sizeof(Event)==44&&sizeof(EmitterSource)==96);
Script index_table[320];
Event events[6144];
EmitterSource sources[512];
Pattern patterns[256];
unsigned nscripts,nevents,nsources,npatterns;
Surface lightning;
bool loaded;
template<typename T,unsigned N>unsigned load(const char *name,T(&out)[N]){
    client::File f{};
    if(!f.open(name))return 0;
    unsigned n=0;
    if(f.bytes<=sizeof out&&f.bytes%sizeof(T)==0&&f.read(0,out,f.bytes))n=f.bytes/sizeof(T);
    f.close();return n;
}
void load_effects(){
    if(loaded)return;
    nscripts=load("data\\spells.idx",index_table);
    nevents=load("data\\spells.bin",events);
    nsources=load("data\\actors.pfi",sources);
    npatterns=load("data\\actors.pfm",patterns);
    media_load("data\\bolt.mat",&lightning,sizeof lightning);
    loaded=true;
}
const EmitterSource *definition(unsigned id){
    unsigned l=0,r=nsources;
    while(l<r){unsigned m=(l+r)/2;if(sources[m].id<id)l=m+1;else r=m;}
    return l<nsources&&sources[l].id==id?sources+l:nullptr;
}
struct Play{
    const Script *script;
    unsigned src,dst,other[8],count,time,duration,tag;
    bool local;
};
struct Wave{
    const Event *event;unsigned at,source;
    V start,center,offset[2],prior[2],noise[2];float phase,radius;
};
struct Driver{
    Play *owner;unsigned actor,action,cursor,end,stamp,wait_at;
    const Event *wait;int markers[4];Wave wave;
};
struct Blend{const Pattern *data;unsigned start,ms;float from,to;};
struct Active{
    Driver *driver;const Event *e;unsigned start,serial;
    float angle,phase,attraction,opacity,first,last;
    unsigned attractor,fade_at,fade_ms;
    Blend layers[6];
};
struct Shake{unsigned owner,speed,sample,start,duration;float amplitude,amount;};
Play plays[32];Driver drivers[80];Active active[160];Shake shake;
unsigned now,frame,serial,seen;
float dt;
const RwlFrame *view;
Link &s=link_state;
bool vibration;
bool location(unsigned id,unsigned node,Matrix &m){
    if(id==none)return false;
    if(actor_slot(id,(int)node,m.v))return true;
    const float *p=nullptr;float h=0;
    if(id==s.player.who.id){p=view->walker;h=view->walker_heading;}
    else for(unsigned i=0;i<s.entity_count;i++)if(s.entities[i].id==id){
        p=s.entities[i].pos;h=s.entities[i].heading;break;
    }
    if(!p)return false;
    m.basis({cosf(h),0,-sinf(h)},{0,1,0},{sinf(h),0,cosf(h)},at(p));
    return true;
}
V node(unsigned id,unsigned slot){
    Matrix m{};location(id,slot,m);return m.pos();
}
bool attachment(const Driver &d,unsigned flags,Matrix &m){
    return location(flags&0x20000?d.owner->dst:flags&0x10000?d.owner->src:d.actor,flags&65535,m);
}
Driver *track(Play &p,unsigned list,unsigned actor){
    unsigned first=p.script->offset/sizeof(Event);
    for(unsigned i=0;i<list;i++)first+=p.script->count[i];
    if(first>nevents||p.script->count[list]>nevents-first)return nullptr;
    for(auto &d:drivers)if(!d.owner){
        d={};d.owner=&p;d.actor=actor;d.action=none;d.cursor=first;d.end=first+p.script->count[list];
        for(auto &a:d.markers)a=-1;
        d.stamp=frame;return &d;
    }
    return nullptr;
}
Active *lookup(Driver &d,int type,int arg){
    for(auto &a:active)if(a.driver==&d&&a.e->op==type&&a.e->arg==arg)return &a;
    return nullptr;
}
void end_event(Active &a){
    if(a.e->op==11)sound_stop_effect(a.serial);
    a.driver=nullptr;
}
void stop(Play &p){
    for(auto &a:active)if(a.driver&&a.driver->owner==&p)end_event(a);
    for(auto &d:drivers)if(d.owner==&p)d.owner=nullptr;
    if(shake.owner==p.tag)shake={};
    p.script=nullptr;
}
bool launch(const Cast &cast){
    const Script *script=nullptr;
    for(unsigned i=0;i<nscripts;i++)if(index_table[i].key==cast.key){script=index_table+i;break;}
    if(!script||!script->count[0])return false;
    Play *slot=nullptr,*old=nullptr;
    unsigned player=s.player.who.id;
    bool local=cast.src==player||cast.dst==player;
    for(unsigned j=0;j<cast.count;j++)if(cast.nearby[j]==player)local=true;
    // Keep the disc's 24-slot limit unless the host has acknowledged
    // the player's opt-in. Existing effects may finish when switching back.
    for(unsigned i=0;i<((s.extras&(1u<<27))?32u:24u);++i){
        auto &p=plays[i];
        if(!p.script){slot=&p;break;}
        if(!p.local&&(!old||now-p.time>now-old->time))old=&p;
    }
    if(!slot){
        if(!local||!old)return false;
        stop(*old);slot=old;
    }
    Play &p=*slot;p={};p.script=script;p.src=cast.src;p.dst=cast.dst;p.tag=++serial;
    p.time=now;p.duration=cast.duration;p.local=local;
    for(unsigned i=0;i<cast.count&&p.count<8;i++)p.other[p.count++]=cast.nearby[i];
    if(cast.count>8&&local)for(unsigned i=8;i<cast.count;i++)if(cast.nearby[i]==player)p.other[7]=player;
    if(auto *d=track(p,0,p.src)){d->stamp=frame-1;return true;}
    p.script=nullptr;return false;
}

float tween(float a,float b,unsigned start,unsigned duration){
    return a+(b-a)*(duration?clamp(float(now-start)/duration):1.f);
}
float factor(const Blend &b){return tween(b.from,b.to,b.start,b.ms);}
void set_motif(Active &a,const Event &e){
    for(unsigned i=0;i<npatterns;i++){
        auto &pattern=patterns[i];
        if(pattern.id!=a.e->id||pattern.hash!=e.id)continue;
        Blend *free_slot=nullptr;
        for(auto &b:a.layers){
            if(b.data==&pattern){free_slot=&b;break;}
            if(!b.data&&!free_slot)free_slot=&b;
        }
        if(free_slot){
            float old=free_slot->data?factor(*free_slot):0;
            *free_slot={&pattern,now,e.flags>0?unsigned(e.flags):0,old,clamp(e.f[0])};
        }
        return;
    }
}
void update_event(Active &a){
    const auto &e=*a.e;
    if(e.duration>0&&now-a.start>unsigned(e.duration)){end_event(a);return;}
    Matrix m{};
    if(!attachment(*a.driver,e.flags,m))return;
    if(e.op==11){
        V p=m.pos();
        if(audible::characters.hears(a.driver->owner->src))
            sound_effect(a.serial,e.id,&p.x,e.f[0],e.flags,now==a.start);
        return;
    }
    if(e.op==9){
        Creature c{};c.instance=0x60000000|a.serial;c.model=e.id;
        if(a.fade_at)a.opacity=tween(a.first,a.last,a.fade_at,a.fade_ms);
        c.color=(unsigned(clamp(a.opacity)*255)<<24)|0xffffff;
        c.scale=1;c.heading=atan2f(m.v[8],m.v[10]);put(c.pos,m.pos());
        actors_submit(&c);return;
    }
    auto *def=definition(e.id);if(!def)return;
    int mode=(e.flags>>20)&3;
    if(mode){
        float radius=e.f[0]+(e.f[1]-e.f[0])*(sinf(a.phase)*.5f+.5f);
        float x=cosf(a.angle)*radius,y=sinf(a.angle)*radius;
        V off=mode==1?V{x,e.f[4],-y}:mode==2?V{y,x,e.f[4]}:V{e.f[4],y,x};
        put(m.v+12,add(m.pos(),m.rotate(off)));
        a.angle+=2*e.f[3]*dt;a.phase+=e.f[2]*dt;
    }
    effects_move(def,a.driver->owner->tag,a.serial,m.v,0xffffffff,0);
    Motif sets[6];unsigned count=0;
    for(auto &b:a.layers)if(b.data){
        float v=factor(b);
        sets[count++]={b.data->at,b.data->bytes,v};
        if(!v&&!b.to&&now-b.start>=b.ms)b.data=nullptr;
    }
    Matrix target{};bool has=a.attractor!=none&&attachment(*a.driver,a.attractor,target);
    effects_tune(a.driver->owner->tag,a.serial,has?target.v+12:nullptr,a.attraction,sets,count);
}
void make(Driver &d,const Event &e){
    for(auto &a:active)if(!a.driver){
        a={};a.driver=&d;a.e=&e;a.start=now;a.serial=++serial;
        a.attractor=none;a.opacity=1;
        if(e.op!=3)update_event(a);
        return;
    }
}
void target(Driver &d,const Event &ev,unsigned actor,unsigned list){
    if(actor==none)return;
    Driver *dst=track(*d.owner,list,actor);if(!dst||ev.op==7)return;
    auto &w=dst->wave;
    w.event=&ev;w.at=now;w.source=d.actor;
    if(ev.op==13)return;
    unsigned slot=ev.flags&255;
    V a=node(d.actor,0),b=node(d.actor,1);
    w.start=w.center=slot==0?a:slot==1?b:lerp(a,b,.5f);
    if(slot==3){
        Matrix m{};location(d.actor,none,m);
        w.offset[0]=w.noise[0]=m.transpose(sub(a,w.start));
        w.offset[1]=w.noise[1]=m.transpose(sub(b,w.start));
    }
    unsigned path=(ev.flags>>8)&15;
    w.phase=path==2?1.f:path==1&&slot!=3?next()/5347.f:0;
}
void fly(Driver &d){
    auto &w=d.wave;const auto &ev=*w.event;
    Matrix end{};
    if(!location(d.actor,4,end)||!(ev.f[0]>0)||now-w.at>30000){w.event=nullptr;return;}
    const V dest=end.pos(),diff=sub(dest,w.center),dir=unit(diff);
    float dist=mag(diff),scale=fminf(dist*.6f,1),total=mag(sub(dest,w.start));
    Matrix m=facing(w.center,diff);
    unsigned mode=(ev.flags>>8)&15;bool two=(ev.flags&255)==3;
    if(mode==2&&w.phase>=1){
        for(int k=0;k<(two?2:1);k++){
            w.prior[k]=w.noise[k];
            w.noise[k]=mul(add(w.offset[k],{jitter(.2f),jitter(.2f),jitter(.05f)}),ev.f[1]);
        }
        w.phase=0;
    }
    if(mode==1&&!two)w.radius=fminf(ev.f[1],w.radius+dt*3.f);
    for(int k=0;k<(two?2:1);k++){
        V v=w.offset[k];
        if(mode==1){
            if(!two)v={w.radius,0,0};
            float cs=cosf(w.phase),sn=sinf(w.phase);
            v={v.x*cs-v.y*sn,v.x*sn+v.y*cs,v.z};
        }
        if(mode==2)v=lerp(w.prior[k],w.noise[k],w.phase);
        V p=add(w.center,m.rotate(mul(v,scale)));
        if(mode==3&&total>.0001f)p.y+=sinf(mag(sub(w.center,w.start))/total*3.14159265f)*total*total/(ev.f[0]*ev.f[0]);
        auto *def=definition(ev.id);
        if(def){
            Matrix projectile=m;put(projectile.v+12,p);
            effects_move(def,d.owner->tag,0x80000000+unsigned(&d-drivers)*2+k,projectile.v,0xffffffff,0);
        }
    }
    if(mode==1)w.phase+=ev.f[2]*5*dt;
    if(mode==2)w.phase+=dt*15;
    w.center=add(w.center,mul(dir,ev.f[0]*dt));
    float after=mag(sub(dest,w.center));
    if((dist<=after&&after<3)||dist<=.001f||dist<ev.f[0]*dt*.5f)w.event=nullptr;
}
// VIBolt uses 17 control points. The three bands are interpolated using
// the VI harmonic rates and sampled relative to the strike axis.
float sample(unsigned seed){
    seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;
    return (float((seed>>4)&255)-127)/128.f;
}
V offset(const Matrix &m,unsigned seed,float time,float rate,float amount){
    float t=time*rate;unsigned k=(unsigned)t;
    float u=.5f-.5f*cosf((t-k)*3.14159265f);
    auto value=[&](unsigned n){return (1-u)*sample(n+7919*k)+u*sample(n+7919*(k+1));};
    return m.rotate({amount*value(seed),amount*value(seed+413),0});
}
void bolt(V start,V finish,const Event &ev,float time,float charge,unsigned seed){
    Matrix m=facing(start,sub(finish,start));
    EffectFan faces[32];
    V pts[17];
    for(int i=0;i<=16;i++)pts[i]=lerp(start,finish,i/16.f);
    for(int k=0;k<2;k++){
        int step=4>>k;
        for(int i=step;i<=16;i+=step){
            if(i<16)pts[i]=add(pts[i],offset(m,seed+193*i+313*k,time,k?10.24f:.64f,k?.15f:.57f));
            for(int j=1;j<step;j++)pts[i-step+j]=lerp(pts[i-step],pts[i],float(j)/step);
        }
    }
    for(int j=1;j<16;j++)pts[j]=add(pts[j],offset(m,seed+571*j,time,44,.08f));
    unsigned n=0;
    for(int k=0;k<2;k++){
        V v=k?mul(at(m.v),.04f):V{0,.04f,0};
        for(int j=0;j<16;j++){
            V a=j?v:V{},b=j==15?V{}:v;
            auto &f=faces[n++];
            put(f.p[0],sub(pts[j],a));put(f.p[1],sub(pts[j+1],b));
            put(f.p[2],add(pts[j+1],b));put(f.p[3],add(pts[j],a));
            for(int q=0;q<3;q++)f.rgba[q]=ev.f[q]*charge;
            f.rgba[3]=1;
        }
    }
    draw_fans(MEDIA_ACTOR,&lightning,faces,n);
}
void strike(Driver &d){
    auto &w=d.wave;const auto &ev=*w.event;
    float time=(now-w.at)*.001f,charge=clamp(1-5*fmaxf(0,time-ev.flags*.001f));
    if(charge<=0){w.event=nullptr;return;}
    if(!lightning.bytes)return;
    V source[2]={node(w.source,0),node(w.source,1)};
    V dest=lerp(node(d.actor,0),node(d.actor,1),.5f);
    unsigned mode=ev.id&255;
    for(unsigned j=0;j<(mode==3?2u:1u);j++){
        V from=mode==2?lerp(source[0],source[1],.5f):source[mode==1?1:j];
        unsigned seed=d.owner->tag*313+j*999;
        bolt(from,dest,ev,time,charge,seed);
        int max=ev.duration>3?3:ev.duration;
        unsigned branches=max>0?((seed+(now-w.at)/131)*7291u)%(max+1):0;
        for(unsigned k=0;k<branches;k++)
            bolt(lerp(from,dest,3*(k+1)/16.f),dest,ev,time,charge*.85f,seed+127*k+1);
    }
}

bool ready(Driver &d){
    const Event &e=*d.wait;int age=now-d.wait_at;
    switch(e.arg){
    case 0:return actor_wait(d.actor,d.action,-2)!=0;
    case 1:return age>int(e.id);
    case 2:return journal_ticks(now-d.owner->time)>d.owner->duration;
    case 3:return age>e.flags||d.actor==none||actor_wait(d.actor,d.action,e.id<4?d.markers[e.id]:-1);
    case 4:return (now-d.owner->time)>10000;
    default:return true;
    }
}
void step(Driver &d){
    if(d.wave.event){
        if(d.wave.event->op==8){fly(d);if(d.wave.event)return;}
        else strike(d);
    }
    if(d.wait&&ready(d))d.wait=nullptr;
    for(auto &a:active)if(a.driver==&d)update_event(a);
    if(d.wait)return;
    if(d.cursor==d.end){
        if(d.wave.event)return;
        for(auto &a:active)if(a.driver==&d)return;
        d.owner=nullptr;return;
    }
    const auto &e=events[d.cursor++];
    switch(e.op){
    case 1:d.wait=&e;d.wait_at=now;break;
    case 2:case 15:d.action=actor_cast(d.actor,e.op,e.arg,e.id,e.f,d.markers);break;
    case 3:case 9:case 11:make(d,e);break;
    case 4:case 10:case 12:
        if(auto *a=lookup(d,e.op-1,e.arg))end_event(*a);
        break;
    case 5:
        if(auto *a=lookup(d,3,e.arg)){a->attractor=e.id;a->attraction=e.f[0];}
        break;
    case 6:if(auto *a=lookup(d,3,e.arg))set_motif(*a,e);break;
    case 7:case 8:case 13:
        if(e.arg&1)target(d,e,d.owner->dst,1);
        if(e.arg&2)for(unsigned i=0;i<d.owner->count;i++)target(d,e,d.owner->other[i],2);
        break;
    case 14:
        if(auto *a=lookup(d,9,e.arg)){
            a->first=a->opacity;a->last=clamp(e.f[0]);a->fade_at=now;a->fade_ms=e.id;
        }
        break;
    case 16:
        if(vibration&&d.actor==s.player.who.id){
            if(e.arg==0)pad_vibrate(e.id&255,e.flags&255,e.duration&255);
            else if(e.arg==1)pad_vibrate(1,80,200);
            else if(e.arg==2)pad_vibrate(1,220,140);
            else pad_vibrate(1,100,0);
        }
        break;
    case 17:
        if(d.actor==s.player.who.id){
            shake.owner=d.owner->tag;
            if((e.arg&0x10000)&&(e.id&255)<4){
                shake.speed=e.id&255;shake.sample=0;
                shake.amount=shake.amplitude=shake.speed?e.f[0]:0;shake.duration=0;
            }
            if(e.arg&0x20000){
                shake.amplitude=shake.amount;shake.amount=e.f[1];
                shake.start=now;shake.duration=unsigned(fmaxf(0,fminf(e.f[2],60))*1000);
            }
        }
        break;
    }
}
}
extern "C" const EmitterSource *effect_source(unsigned id){load_effects();return definition(id);}
extern "C" void spells_reset(){
    for(auto &p:plays)if(p.script)stop(p);
    seen=0;frame=0;shake={};load_effects();
}
extern "C" void spells_frame(const RwlFrame *input,unsigned tick,int rumble){
    now=tick;view=input;vibration=rumble!=0;++frame;
    dt=fmaxf(.001f,fminf(lighting.seconds,.1f));
    if(s.cast_at-seen>32)seen=s.cast_at>32?s.cast_at-32:0;
    while(seen!=s.cast_at){
        auto &cast=s.cast[seen++%32];
        if((!s.dead||cast.src!=s.player.who.id)&&now-cast.when<15000)launch(cast);
    }
    for(auto &p:plays)if(p.script){
        if(now-p.time>120000||(s.dead&&p.src==s.player.who.id)){stop(p);continue;}
        for(unsigned j=0;j<s.entity_count;j++)if(s.entities[j].id==p.src&&s.entities[j].gait==14){stop(p);break;}
    }
    for(auto &d:drivers)if(d.owner&&d.stamp!=frame)step(d);
    for(auto &p:plays)if(p.script){
        bool busy=false;for(auto &d:drivers)if(d.owner==&p){busy=true;break;}
        if(!busy)stop(p);
    }
}
extern "C" void spells_camera(RwlFrame *f){
    if(!shake.speed)return;
    static const float waves[][6]={{},{1,.7f,-.7f,-1,-.7f,.7f},{1,1,-1,-1},{1,-1}};
    const unsigned count[]={0,6,4,2};
    float scale=tween(shake.amplitude,shake.amount,shake.start,shake.duration);
    float delta=scale*waves[shake.speed][shake.sample++%count[shake.speed]];
    V eye=at(f->camera_origin),dir=unit(at(f->camera_direction));
    eye.y+=.025f*delta;dir.y+=.009f*delta;
    dir=unit(dir);camera_look(f,&eye.x,&dir.x,0);
}
