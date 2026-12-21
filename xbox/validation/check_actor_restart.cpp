// Exercise the real actor allocator, metadata reader, playback and skinning.
// Audio output and file delivery are the only test substitutes in this slice.
#include "actors.h"
#include "media.h"
#include "sound.h"
#include "shared_pose.hpp"
#include <cmath>
#include <cstring>
#include <cassert>
#include <cstdio>
#include <vector>
#include <fstream>
#include <iterator>
#include <algorithm>

using Bytes=std::vector<unsigned char>;
static Bytes animations,samples;
static unsigned reads,events;
static bool fail_read;
extern "C" int media_meta(const ActorInfo *m,void *out,unsigned capacity){
    if(!m||!m->anim_size||m->anim_size>capacity)return false;
    ++reads;
    if(fail_read||m->anim>animations.size()||m->anim_size>animations.size()-m->anim)return false;
    memcpy(out,animations.data()+m->anim,m->anim_size);
    return true;
}
extern "C" const void *media_clip(unsigned at,unsigned n){
    return at<=samples.size()&&n<=samples.size()-at?samples.data()+at:nullptr;
}
extern "C" void sound_actor(EqoaPlayer*,const float*,unsigned,unsigned,float){++events;}

namespace {
constexpr unsigned N=48;
float camera[3];
unsigned clock_ms,frame;
namespace sweep { unsigned strips[1]; }
#include "actor_reader.inc"

static FILE *record;
template<class T>static void observe(const T &value){
    assert(fwrite(&value,sizeof value,1,record)==1);
}
static void owned(Player *p){
    assert(p&&p->model&&p->animated);
    const auto *m=p->model;
    assert(!memcmp(p->info,animations.data()+m->anim,m->anim_size));
    assert(p->head==reinterpret_cast<DiskHeader*>(p->info));
    assert(p->player.sprite==&p->sprite&&p->sprite.triggers==p->triggers);
    assert(p->player.context.entries==reinterpret_cast<EqoaPlayEntry*>(p->info+sizeof(DiskHeader)));
    assert(p->player.context.state==&p->player.state&&p->player.context.context==&p->player);
    assert(p->player.clips==p->clips);
    for(unsigned i=0;i<p->head->clips;i++){
        const auto &c=p->clips[i];
        auto start=reinterpret_cast<uintptr_t>(c.markers);
        assert(start>=uintptr_t(p->info)&&start+c.marker_count*sizeof(EqoaMarker)<=uintptr_t(p->info)+m->anim_size);
        assert(c.tracks>=p->tracks&&c.tracks+c.track_count<=p->tracks+2100);
    }
}
static void tick(){
    clock_ms+=33;frame++;shared_poses.reset();
}
static void exercise(const ActorInfo &model){
    actors_clear();tick();
    Creature a{},b{};
    a.model=b.model=model.id;
    a.instance=23;b.instance=44;b.pos[0]=4;b.heading=1.25f;
    a.gait=1;b.gait=2;
    unsigned initial=reads;
    Player *pa=actor(a,&model);owned(pa);
    assert(reads==initial+1&&actor(a,&model)==pa&&reads==initial+1);
    // Run the first member before the second starts. Its modified runtime
    // and trigger state must never be visible in the second instance.
    assert(pa->update(a,clock_ms));tick();
    Player *pb=actor(b,&model);owned(pb);
    assert(pa!=pb&&reads==initial+(REUSE?1:2));
    for(unsigned j=0;j<13;j++){
        tick();
        if(j==2){a.action=7;a.action_number++;}
        if(j==4)b.gait=1;
        if(j==7){b.action=11;b.action_number++;}
        if(j==10)a.gait=14;
        for(auto *c:{&a,&b}){
            Player *p=actor(*c,&model);
            assert(p==(c==&a?pa:pb));
            assert(p->update(*c,clock_ms,j%2));
            if(p->pose_pending)assert(p->resolve_pose());
            owned(p);
            observe(model.id);observe(p->id);observe(p->action);observe(p->world);
            observe(p->sprite.playback);observe(p->sprite.dead);observe(p->player.count);
            observe(p->player.trigger_times);
            for(unsigned k=0;k<p->head->triggers;k++)observe(p->triggers[k]);
            for(int k=0;k<EQOA_PLAYS;k++){
                auto &t=p->player.plays[k].time;
                observe(t.clip);observe(t.mode);observe(t.started);observe(t.frame);observe(t.fraction);
            }
            for(unsigned k=0;k<p->head->bones;k++){
                observe(p->player.bones[k].local);observe(p->skeleton[k].model);
            }
        }
    }
    assert(reads==initial+(REUSE?1:2));
}
static void eviction(const ActorInfo &m,const ActorInfo &other){
    actors_clear();tick();unsigned first=reads;
    Creature c{};
    for(unsigned i=1;i<=N;i++){
        c.instance=i;owned(actor(c,&m));
    }
    assert(reads==first+(REUSE?1:N));
    c.instance=100;
    assert(actor(c,&m)==nullptr);
    tick();owned(actor(c,&other));assert(reads==first+(REUSE?2:N+1));
    for(unsigned i=1;i<N;i++)owned(&pool[i]);
    // Recycle the first slot while it is the only source of this model.
    actors_clear();tick();
    for(unsigned i=0;i<N;i++){
        c.instance=i+1;owned(actor(c,i==N-1?&m:&other));
    }
    assert(pool[0].model==&m);
    tick();first=reads;c.instance=110;
    assert(actor(c,&m)==pool&&reads==first+(REUSE?0:1));
    owned(pool);
    actors_clear();tick();
    fail_read=true;first=reads;
    assert(!actor(c,&m)->animated&&reads==first+1);
    fail_read=false;c.instance++;owned(actor(c,&m));assert(reads==first+2);
    // Never accept a partially parsed table or a length outside the slot.
    for(unsigned bytes:{0u,24577u,16u}){
        ActorInfo bad=m;bad.anim_size=bytes;
        actors_clear();tick();first=reads;
        for(int j=0;j<2;j++){c.instance++;assert(!actor(c,&bad)->animated);}
        assert(reads==first+(bytes==16?2:0));
    }
    actors_clear();tick();first=reads;owned(actor(c,&m));assert(reads==first+1);
}
static Bytes file(const char *path){
    std::ifstream f(path,std::ios::binary);assert(f.good());
    return {std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>()};
}
}
int main(int argc,char **argv){
    static_assert(sizeof(ActorInfo)==200);
    assert(argc==5);
    auto idx=file(argv[1]);animations=file(argv[2]);samples=file(argv[3]);
    assert(idx.size()>=16&&(idx.size()-16)%200==0);
    std::vector<ActorInfo> records((idx.size()-16)/200);
    memcpy(records.data(),idx.data()+16,records.size()*200);
    record=fopen(argv[4],"wb");assert(record);
    std::vector<const ActorInfo*> body;
    for(const auto &m:records)if(m.anim_size){
        exercise(m);body.push_back(&m);
    }
    assert(body.size()>=2);
    assert(events==27*body.size()&&reads==body.size()*(REUSE?1:2));
    printf("%zu animated models, %u updates, %u metadata reads, ",body.size(),events,reads);
    eviction(*body[0],*body[1]);
    assert(!fclose(record));
    puts("eviction and fallback checks passed");
}
