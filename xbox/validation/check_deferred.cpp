// Exercise the actual client submission, model-space matrices and joint consumers
// with stock XA06 models. File I/O, GPU/audio destinations and particles are mocked.
#include <cassert>
#include <cstddef>
#include <cstring>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <vector>
#include <algorithm>
#include <string>
#include <actors.cpp>

using Binary=std::vector<unsigned char>;
static Binary clips,headers,meshes;
static std::vector<ActorInfo> library;
static FILE *out;
static unsigned draws,sounds,slots,pending,immediate,lazy,skips,aura,mounts,deferrals,action_tests;
static void log_bytes(const void *ptr,size_t bytes){assert(std::fwrite(ptr,1,bytes,out)==bytes);}
static void mark(unsigned i){log_bytes(&i,4);}
static unsigned word(const unsigned char *s){unsigned v;std::memcpy(&v,s,4);return v;}
static Binary read_all(const std::string &path){
    auto f=std::fopen(path.c_str(),"rb");assert(f);
    std::fseek(f,0,SEEK_END);long n=std::ftell(f);assert(n>0);std::rewind(f);
    Binary b(n);assert(std::fread(b.data(),1,n,f)==(size_t)n);std::fclose(f);return b;
}
extern "C" const ActorInfo *media_actor(unsigned id){
    auto pos=std::lower_bound(library.begin(),library.end(),id,
        [](const ActorInfo &a,unsigned i){return a.id<i;});
    return pos!=library.end()&&pos->id==id?&*pos:nullptr;
}
extern "C" const void *media_clip(unsigned pos,unsigned n){
    return pos<=clips.size()&&n<=clips.size()-pos?clips.data()+pos:nullptr;
}
extern "C" int media_meta(const ActorInfo *p,void *dst,unsigned limit){
    if(!p||p->anim_size>limit||p->anim>headers.size()||p->anim_size>headers.size()-p->anim)return 0;
    std::memcpy(dst,headers.data()+p->anim,p->anim_size);return 1;
}
extern "C" const Mesh *media_mesh(unsigned kind,unsigned pos,unsigned bytes){
    assert(kind==MEDIA_ACTOR&&pos<=meshes.size()&&bytes<=meshes.size()-pos);
    return (const Mesh*)(meshes.data()+pos);
}
extern "C" int media_occluded(const float*,const float*){return 0;}
extern "C" void draw_model(const Draw *d){
    draws++;mark(1);mark(d->geometry_offset);mark(d->tint);mark(d->lod);mark(d->bones);
    auto q=(const EqoaSkinNode*)d->pose;
    for(int i=0;i<d->bones;i++){
        log_bytes(&q[i].model,64);
        log_bytes(&q[i].blend,64);
    }
    if(d->mount){mounts++;log_bytes(d->mount,64);}
    if(d->low){log_bytes(d->low,12);log_bytes(d->high,12);}
}
extern "C" void sound_actor(EqoaPlayer *p,const float *pos,unsigned id,unsigned s,float gain){
    mark(2);mark(id);mark(p->now);mark(s);log_bytes(pos,12);log_bytes(&gain,4);sounds++;
}
extern "C" const EmitterSource *effect_source(unsigned id){
    return reinterpret_cast<const EmitterSource*>(uintptr_t(id)|1);
}
extern "C" void effects_attached(const EmitterSource*,unsigned id,unsigned slot,const float *m,
                                unsigned color,int once,int rel){
    mark(3);mark(id);mark(slot);log_bytes(m,64);mark(color);mark(once);mark(rel);aura++;
}
extern "C" void draw_ribbons(const TrailFan *f,unsigned n){mark(4);mark(n);log_bytes(f,n*sizeof(*f));}
extern "C" const Surface *sky_shadow(){return nullptr;}
unsigned shadow::receive(const shadow::Footprint&,ShadowTriangle*){std::abort();}
extern "C" void draw_shadows(const Surface*,const ShadowTriangle*,unsigned){std::abort();}

static void record(Creature &c,unsigned frame_num,bool exercise){
    Player *p=current(c.instance);
    if(!p)return;
    unsigned n=p->head->bones;
    mark(5);mark(c.instance);mark(p->action);mark(n);
    for(unsigned i=0;i<n;i++)log_bytes(&p->player.bones[i].local,sizeof(EqoaPose));
    for(unsigned i=0;i<p->head->triggers;i++)log_bytes(&p->triggers[i],sizeof(EqoaTrigger));
#ifdef CHECK_DELAYED
    bool was=p->pose_pending;
    if(was){
        assert(!c.local&&!c.details&&!on_screen(c,*p->model,c.scale>0?c.scale:p->model->scale));
        for(unsigned id:c.equipped)assert(!id);
        assert(can_defer_pose(c));
        pending++;
    }else immediate++;
#endif
    if(!exercise){skips++;return;}
    if(frame_num%7==1){
        int events[4];float rgb[3]={1,1,1};
        unsigned h=actor_cast(c.instance,2,4,0,rgb,events);
        mark(h);log_bytes(events,sizeof events);mark(actor_wait(c.instance,h,-2));action_tests++;
    }
    for(int k=-1;k<11;k++){
        float m[16]{};
        int result=actor_slot(c.instance,k,m);
        assert(result==1||result==2);
        mark(result);log_bytes(m,sizeof m);
        float next[16]{};
        assert(actor_slot(c.instance,k,next)==result&&!std::memcmp(m,next,64));
        if(result==2){
            slots++;
#ifdef CHECK_DELAYED
            assert(!p->pose_pending);
            if(was){lazy++;was=false;}
#endif
        }
    }
}

static void sample(const Binary &raw,unsigned ordinal){
    assert(raw.size()==22808&&word(raw.data())==0x31464358&&word(raw.data()+12)<=64);
    static_assert(sizeof(Costume)==52&&sizeof(Appearance)==204);
    float mat[16],eye[3];
    std::memcpy(mat,raw.data()+24+128,64);
    std::memcpy(eye,raw.data()+24+192,12);
    actors_clear();
    for(unsigned cycle=0;cycle<26;cycle++){
        unsigned now=word(raw.data()+20)+33*cycle;
        // Alternate real views, hidden actors, forced visibility and the
        // original view again. Re-submit selected actors to test invalidation.
        float other[3]={eye[0]+3000,eye[1],eye[2]+3000};
        actors_begin(now,cycle%8==3?other:eye,cycle%8==4?nullptr:mat);
        for(unsigned i=0;i<word(raw.data()+12);i++){
            const auto *b=raw.data()+788+i*344;
            Creature c{};
            static_assert(offsetof(Creature,details)==128);
            std::memcpy(&c,b,128);
            c.local=word(b+132);
            Appearance detail{};std::memcpy(&detail,b+140,204);
            c.details=word(b+136)?&detail:nullptr;
            if(cycle==5||cycle==13){
                c.details=&detail;detail.aura[0].kind=3;detail.aura[0].nodes=1;
            }
            if(cycle==15){c.gait=14;c.action_number++;}
            if(cycle==18){c.action=4;c.action_number+=2;}
            if(cycle==21)c.equipped[0]=weapons::edges[0].id;
            mark(6);mark(ordinal);mark(cycle);mark(i);
            actors_submit(&c);
            record(c,cycle,(cycle+i)%4==0||cycle%8==3);
            if(cycle==12&&i%3==0){
                actors_submit(&c);record(c,cycle,true);deferrals++;
            }
            if(cycle==19&&i%2==0){actors_pose(&c);record(c,cycle,true);}
        }
        actors_trails();
    }
}

int main(int argc,char**argv){
    assert(argc>=4);
    std::string dir=std::string(argv[1])+"/actors.";
    auto idx=read_all(dir+"idx");
    assert(!std::memcmp(idx.data(),"XA06",4));
    library.resize(word(idx.data()+4));
    assert(idx.size()>=16+sizeof(ActorInfo)*library.size());
    std::memcpy(library.data(),idx.data()+16,sizeof(ActorInfo)*library.size());
    clips=read_all(dir+"frm");headers=read_all(dir+"ani");meshes=read_all(dir+"geo");
    out=std::fopen(argv[2],"wb");assert(out);
    for(int i=3;i<argc;i++)sample(read_all(argv[i]),i-3);
    assert(std::fclose(out)==0);
    assert(draws&&sounds&&slots&&skips&&aura&&action_tests&&deferrals);
#ifdef CHECK_DELAYED
    assert(pending&&lazy&&immediate);
#endif
    std::printf("%d poses, %u draws, %u audio calls, %u attachments, %u mounts, %u joint queries, %u action tests, %u resubmits, %u pending, %u resolved on demand\n",
        argc-3,draws,sounds,aura,mounts,slots,action_tests,deferrals,pending,lazy);
}
