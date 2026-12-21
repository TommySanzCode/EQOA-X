#ifndef EQOA_ROOM_WALK_PROCESS_HPP
#define EQOA_ROOM_WALK_PROCESS_HPP
#include "../movement_commit/movement_commit.hpp"
#include <limits>
namespace eqoa_room_update {
using Walk=eqoa_movement_commit::WalkWords;
using Call=eqoa_movement_fit::Call;
enum class Stage:unsigned {Physics=0,Pitch=1,Move=2,Directions=3,Locomotion=4,Commit=5,ClockSkip=6,Clear=7,Transition=8};
inline std::int64_t time(const Walk& w,unsigned off){std::uint64_t u=w.u(off)|(std::uint64_t(w.u(off+4))<<32);std::int64_t n;std::memcpy(&n,&u,8);return n;}
inline void set_time(Walk& w,unsigned off,std::int64_t t){std::uint64_t u;std::memcpy(&u,&t,8);w.set(off,std::uint32_t(u));w.set(off+4,std::uint32_t(u>>32));}
inline void commit(Walk& w){std::memcpy(w.words+0x130/4,w.words+0xa8/4,112);}
inline void clear(Walk& w){for(unsigned off=0xe0;off<0xf8;off+=4)w.set(off,0);}
struct ProcessResult {bool supported=false;const char* boundary=nullptr;unsigned steps=0,commits=0;std::int64_t skipped_ms=0;std::int32_t original_return=0;};
// Original Process 0x8a10b8: work return values are ignored. A provider's
// unsupported transport status is separate and stops this bounded adapter.
// Scene time is supplied at the original GetTime seam; parameters remain fixed
// during this call. Observer must not mutate state or reenter the coordinator.
template<class Work,class Observer>ProcessResult process(Walk& w,std::int64_t scene,std::int32_t supplied,Work& work,Observer& observe){
    ProcessResult out{};const auto old_flags=w.u(0xf8);const auto previous=time(w,0x130);
    const auto maximum=w.i(4),step=supplied?maximum:w.i(0);
    if(maximum<=0||step<=0){out.boundary="unsupported timing configuration";return out;}
    if((previous>0&&scene<std::numeric_limits<std::int64_t>::min()+previous)||(previous<0&&scene>std::numeric_limits<std::int64_t>::max()+previous)){
        out.boundary="unsupported elapsed overflow";return out;
    }
    auto remaining=scene-previous;
    const auto retained=remaining>maximum?maximum:remaining;
    if(retained>0&&(retained+std::int64_t(step)-1)/step>4096){out.boundary="bounded substep limit";return out;}
    while(remaining>0){
        const bool skip=maximum<remaining;
        const std::int64_t consumed=skip?remaining-maximum:(remaining<step?remaining:step);
        const auto prior=time(w,0x130);
        if(prior>std::numeric_limits<std::int64_t>::max()-consumed){out.boundary="unsupported clock overflow";return out;}
        set_time(w,0xa8,prior+consumed);
        if(skip){out.skipped_ms+=consumed;observe(Stage::ClockSkip,w,0.0f);}
        else{
            ++out.steps;const float dt=static_cast<float>(static_cast<std::int32_t>(consumed))*0.001f;
            for(unsigned n=0;n<5;++n){const auto stage=static_cast<Stage>(n);observe(stage,w,dt);
                if(!work(stage,w,dt,supplied).supported){out.boundary="unsupported work service";return out;}}
        }
        remaining-=consumed;observe(Stage::Commit,w,0.0f);commit(w);++out.commits;
    }
    if(supplied==0){observe(Stage::Clear,w,0.0f);clear(w);}
    observe(Stage::Transition,w,0.0f);w.set(0x118,0);
    if(!(old_flags&1)&&(w.u(0xf8)&1)&&!(old_flags&0x854)&&!(w.u(0xf8)&0x854))w.set(0x118,0x10);
    out.supported=true;return out;
}
struct IgnoreEvents {void operator()(Stage,const Walk&,float)const{}};
}
#endif
