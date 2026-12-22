#pragma once
#include <stdint.h>

// Fixed budgets apply after the host has filtered the world and NPC view.
typedef struct {uint32_t world,instance,kind,key,ms;float center[3],radius,dx,dz,width;} EncounterShape;
typedef struct {EncounterShape shape;uint32_t since;} EncounterRing;
typedef struct {uint32_t id,model,color,glow,aura,source,icon;} SceneLook;
typedef struct {
    uint32_t id,model;
    float pos[3];
    uint32_t color,flags;
    float period,size,bright;
} FestiveBulb;
typedef struct {
    EncounterRing ground[17]; // one Cinder Pool and at most 16 rime shapes
    struct {uint32_t instance,kind,count,since,ms,ids[4];} marks;
    struct {uint32_t instance,since,ms;char line[192];} notice;
    struct {uint32_t instance,id,stacks;} sacrifice;
    uint32_t count,lights;
    SceneLook looks[48];
    FestiveBulb bulbs[96];
} SceneSignals;

#ifdef __cplusplus
#include <cmath>
#include <cstring>
namespace encounter {
static_assert(sizeof(EncounterShape)==48&&sizeof(SceneLook)==28&&sizeof(FestiveBulb)==40);
static_assert(sizeof(SceneSignals)<7000);
inline bool live(unsigned at,unsigned since,unsigned ms){return at-since<ms;}
inline bool update(SceneSignals &state,unsigned world,unsigned now,const void *src,unsigned len){
    if(len!=48)return false;
    EncounterShape t;memcpy(&t,src,sizeof t);
    if(t.kind>4||!t.instance||t.ms>(t.kind==0?120000u:15000u))return false;
    if(t.world!=world)return true;
    if(t.kind>=3){
        if(t.key>(t.kind==3?4u:1u)||(!t.key)!=(!t.ms))return false;
        auto &m=state.marks;
        if(!t.ms&&(t.instance!=m.instance||t.kind!=m.kind))return true;
        m={t.instance,t.kind,t.key,now,t.ms,{}};
        memcpy(m.ids,static_cast<const uint8_t*>(src)+20,t.key*4);
        return true;
    }
    if((t.kind!=0)!=bool(t.key))return false;
    if(t.ms){
        for(auto value:t.center)if(!(std::fabs(value)<=65536))return false;
        if(!(t.radius>0&&t.radius<=64))return false;
        if(t.kind==2){
            float d=t.dx*t.dx+t.dz*t.dz;
            if(!(d>=.98f&&d<=1.021f&&t.width>=.5f&&t.width<=30))return false;
        }
    }
    EncounterRing *slot=nullptr;
    for(unsigned i=t.kind?1:0;i<(t.kind?17u:1u);++i){
        auto &r=state.ground[i];auto &q=r.shape;
        if(q.instance==t.instance&&q.kind==t.kind&&q.key==t.key){slot=&r;continue;}
        if(t.ms&&q.instance!=t.instance)q.ms=0;
        if(!slot&&!live(now,r.since,q.ms))slot=&r;
    }
    if(slot&&(t.ms||slot->shape.instance==t.instance))*slot={t,now};
    return true;
}
inline bool receive(SceneSignals &state,unsigned world,const uint8_t *src,unsigned len){
    if(!len){state.count=state.lights=0;return true;}
    if(len<12)return false;
    unsigned h[3];memcpy(h,src,12);
    if(h[1]>48||h[2]>96||len!=12+28*h[1]+40*h[2])return false;
    if(h[0]!=world)return true;
    state.count=h[1];state.lights=h[2];
    memcpy(state.looks,src+12,28*h[1]);memcpy(state.bulbs,src+12+28*h[1],40*h[2]);
    for(unsigned i=0;i<state.lights;++i){
        auto &b=state.bulbs[i];
        for(float x:b.pos)if(!(std::fabs(x)<=65536))return false;
        if(!(b.size>0&&b.size<=4&&b.period>=.1f&&b.period<=3600&&b.bright>=0&&b.bright<=4))return false;
    }
    return true;
}
inline bool notice(SceneSignals &state,unsigned world,unsigned now,const uint8_t *src,unsigned len){
    if(len!=16&&len!=204)return false;
    unsigned h[4];memcpy(h,src,16);
    if(!h[1])return false;
    if(h[0]!=world)return true;
    if(len==16){
        if(!h[2]||h[3]>255)return false;
        if(h[3]||(h[1]==state.sacrifice.instance&&h[2]==state.sacrifice.id))state.sacrifice={h[1],h[2],h[3]};
    }else{
        if(h[2]>60000)return false;
        state.notice={h[1],now,h[2],{}};
        memcpy(state.notice.line,src+12,191);
    }
    return true;
}
inline const SceneLook *style(const SceneSignals &state,unsigned id,unsigned model){
    for(unsigned j=0;j<state.count;++j){
        const auto &r=state.looks[j];
        if(r.id==id&&r.model==model)return &r;
    }
    return nullptr;
}
}
#endif
