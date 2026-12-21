#include "title_animation.hpp"
#include "title_animation_tables.hpp"
#include <cstring>
#include <limits>

namespace eqoa_frontend {
namespace {
using namespace animation_tables;
static_assert(sizeof(float)==4 && std::numeric_limits<float>::is_iec559,
              "The portable animation boundary requires binary32 float.");
float bits(std::uint32_t w) { float f; std::memcpy(&f,&w,4); return f; }
// Force individual source scalar operations; do not compile with fast-math.
float add(float a,float b) { volatile float r=a+b; return r; }
float sub(float a,float b) { volatile float r=a-b; return r; }
float mul(float a,float b) { volatile float r=a*b; return r; }
float divf(float a,float b) { volatile float r=a/b; return r; }
std::int32_t word_signed(std::uint32_t w) {
    return w<=0x7fffffffu ? static_cast<std::int32_t>(w)
                         : -1-static_cast<std::int32_t>(~w);
}
struct Context {
    const AnimationCallbacks& cb;
    AnimationStepResult result;
    explicit Context(const AnimationCallbacks& c):cb(c),result{true,true,0,0,0} {}
    std::int32_t random() { ++result.random_calls; return cb.random(cb.randomContext); }
    float sine(float f) { ++result.sine_calls; return cb.sine(f,cb.sineContext); }
    void draw(std::uint32_t id,std::uint32_t flags,float alpha,float x,float y,
              const Rect& r,bool quad=false) {
        const AnimationDrawCommand d={id,flags,3,alpha,x,y,r.x,r.y,r.w,r.h,quad};
        cb.emit(d,cb.emitContext); ++result.command_count;
    }
};
}

AnimationState animation_cold_start() { AnimationState s={}; return s; }
AnimationResetResult animation_reset(AnimationState& s,const AnimationCallbacks& cb) {
    if (!cb.random) return {false,0,0};
    const std::int32_t delay=(cb.random(cb.randomContext)&255)+150;
    s.ship_count=316; s.ship_direction=0;
    s.atlas4_count=0; s.atlas4_position=0;
    for (int i=0;i<8;++i) s.burst[i].count=0;
    return {true,1,delay};
}

AnimationStepResult animation_step(AnimationState& s,bool draw_enabled,
                                  std::uint32_t loaded_atlas_mask,
                                  const AnimationCallbacks& cb) {
    if ((loaded_atlas_mask&15u)!=15u) return {true,false,0,0,0};
    if (!cb.random || !cb.sine || !cb.emit) return {false,false,0,0,0};
    Context c(cb);
    s.parity^=1u;
    for (int i=0;i<8;++i) {
        AnimationBurst& b=s.burst[i];
        if (b.count!=0) {
            const std::int32_t n=--b.count;
            float a[3]={0,0,0};
            if (n<30) a[0]=n<15 ? divf(float(n),15.0f)
                                      : sub(1.0f,divf(float(n-15),15.0f));
            if (std::uint32_t(n-15)<30u)
                a[1]=n<30 ? divf(float(n-15),15.0f)
                          : sub(1.0f,divf(float(n-30),15.0f));
            if (std::uint32_t(n-30)<30u)
                a[2]=n<45 ? divf(float(n-30),15.0f)
                          : sub(1.0f,divf(float(n-45),15.0f));
            if (draw_enabled) for (int j=0;j<3;++j) if (a[j]>0.0f)
                c.draw(0x7203c226u,4,a[j],float(b.x),float(b.y),kBurst[j]);
        }
    }
    if ((c.random()/17)%30<3) {
        for (int i=0;i<8;++i) if (s.burst[i].count==0) {
            s.burst[i].count=60;
            s.burst[i].x=(c.random()/17)%51+184;
            s.burst[i].y=(c.random()/17)%43+265;
            break;
        }
    }
    std::int32_t ship=s.ship_count-1;
    if (ship<216) {
        if (s.parity!=0) ship=s.ship_count;
        s.ship_count=ship;
        const std::int32_t x=s.ship_direction==0 ? ship+93 : 309-ship;
        if (draw_enabled) {
            const Rect r={0,95,54,33};
            c.draw(0x83917877u,s.ship_direction==0?6u:7u,bits(0x3e4ccccdu),float(x),289.0f,r);
            c.draw(0x83917877u,s.ship_direction==0?4u:5u,1.0f,float(x),269.0f,r);
        }
        if (s.ship_count==0) {
            s.ship_direction^=1u;
            ship=(c.random()/17)%600+516;
        }
    }
    s.ship_count=ship;

    // Both original calls occur outside the draw-enabled guard.
    const Rect static1={0,0,77,99},static2={56,41,72,87};
    c.draw(0x7203c226u,0,1.0f,73.0f,234.0f,static1);
    c.draw(0x83917877u,0,1.0f,293.0f,233.0f,static2);
    for (std::uint32_t i=0;i<3;++i) if (draw_enabled) {
        const std::uint32_t frame=(s.sequence_phase+3u*i)&7u;
        c.draw(0x7203c226u,4,1.0f,float(kSequencePosition[i].x),
               float(kSequencePosition[i].y),kSequence[frame]);
    }
    if (s.parity!=0) s.sequence_phase=(s.sequence_phase+1u)&7u;

    float phase=divf(float(s.island_phase%4000),4000.0f);
    const float x=add(mul(c.sine(mul(add(phase,phase),bits(0x40490fdbu))),17.0f),451.0f);
    phase=divf(float(s.island_phase%340),340.0f);
    const float y=add(mul(c.sine(mul(add(phase,phase),bits(0x40490fdbu))),8.0f),110.0f);
    if (draw_enabled) {
        const Rect island={0,0,64,64};
        c.draw(0xf0e0b4ddu,0,1.0f,x,y,island,true);
    }
    s.island_phase=word_signed(std::uint32_t(s.island_phase)+1u);

    float alpha[4]={0,0,0,0};
    const std::int32_t p=s.crossfade_phase;
    if (p<30) alpha[0]=divf(float(p),30.0f);
    if (std::uint32_t(p-30)<30u) { alpha[0]=1; alpha[1]=divf(float(p-30),30.0f); }
    if (std::uint32_t(p-60)<30u) { alpha[0]=alpha[1]=1; alpha[2]=divf(float(p-60),30.0f); }
    if (std::uint32_t(p-90)<30u) { alpha[0]=alpha[1]=alpha[2]=1; alpha[3]=divf(float(p-90),30.0f); }
    if (draw_enabled) for (int i=0;i<4;++i) if (alpha[i]>0.0f)
        c.draw(0x951f2ec8u,4,alpha[i],171.0f,100.0f,kCrossfade[i%3]);
    ++s.crossfade_phase;
    if (s.crossfade_phase==120) s.crossfade_phase=30;

    if (s.atlas4_count==0) {
        if ((c.random()/17)%100<2) {
            s.atlas4_count=22;
            s.atlas4_position=(c.random()/17)%4;
        }
    } else {
        const int frame=(22-s.atlas4_count)>>1;
        if (s.parity!=0) --s.atlas4_count;
        if (draw_enabled)
            c.draw(0xa6ace519u,4,bits(0x3f333333u),float(kAtlas4Position[s.atlas4_position].x),
                   float(kAtlas4Position[s.atlas4_position].y),kAtlas4[frame]);
    }
    return c.result;
}
}
