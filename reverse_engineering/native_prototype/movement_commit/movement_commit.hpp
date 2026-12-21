#ifndef EQOA_MOVEMENT_COMMIT_HPP
#define EQOA_MOVEMENT_COMMIT_HPP
#include "../movement_fit/movement_fit.hpp"
#include <cstring>
namespace eqoa_movement_commit {
using namespace eqoa_movement_fit;
// Authored word container for the specifically mapped 0x000..0x19f fields.
// It is not an original C++ class/ABI and contains no dereferenceable PS2 object.
struct WalkWords {
    std::uint32_t words[104]{};
    std::uint32_t u(unsigned off)const{return words[off/4];}
    std::int32_t i(unsigned off)const{std::int32_t n;auto w=u(off);std::memcpy(&n,&w,4);return n;}
    float f(unsigned off)const{float v;auto w=u(off);std::memcpy(&v,&w,4);return v;}
    Vec3 v(unsigned off)const{return {f(off),f(off+4),f(off+8)};}
    void set(unsigned off,std::uint32_t x){words[off/4]=x;}
    void setf(unsigned off,float x){std::uint32_t b;std::memcpy(&b,&x,4);set(off,b);}
    void setv(unsigned off,Vec3 x){setf(off,x.x);setf(off+4,x.y);setf(off+8,x.z);}
};
enum class Stage : std::uint32_t { Body=0,LowerFit=1,UpperFit=2,Stuck=3 };
struct EnvRay {Vec3 start,end,delta;float time;std::uint32_t mask;};
struct EnvFlags {bool supported;std::uint32_t flags;};
struct Outcome {
    Completion completion=Completion::Complete;std::int32_t original_return=0;
    bool body_skipped=false,stuck_fallback=false;
    unsigned body_queries=0,redirects=0,environment_points=0;
    Result fit{};
};
inline void flag(WalkWords& s,std::uint32_t bit,bool set){s.set(0xf8,set?s.u(0xf8)|bit:s.u(0xf8)&~bit);}
template<class Provider>struct FitProvider {
    Provider& provider;State& state;WalkWords& walk;Stage stage=Stage::LowerFit;unsigned count=0;
    void sync(){walk.set(0xf8,state.flags);walk.setv(0x10c,state.floor_normal);}
    Call init(Sphere& q,Vec3 a,Vec3 b,float radius){sync();stage=count++?Stage::UpperFit:Stage::LowerFit;return provider.init(q,a,b,radius,stage);}
    Call query(Sphere& q,Filter& f){sync();return provider.query(q,f,stage);}
};
// Provider supplies explicit scene/environment and bounded math services.
// Ordinary negative Skitter/fallback Init/query returns remain ignored exactly
// where the source ignores them; unsupported services are a separate boundary.
template<class Provider>Outcome move(WalkWords& s,std::int32_t supplied,Provider& provider){
    Outcome out{};
    auto supported=[&](Call c){if(!c.supported)out.completion=Completion::UnsupportedProvider;return c.supported;};
    auto initialized=[&](Call c){
        if(!supported(c))return false;
        if(c.result<0){out.completion=Completion::OriginalInitFailure;out.original_return=-1;return false;}
        return true;
    };
    const unsigned budget=supplied?1:2;
    Vec3 start=s.v(0x138);start.y=start.y+s.f(0x38);
    Vec3 desired=s.v(0xb0);desired.y=desired.y+s.f(0x38);
    if(s.u(0xf8)&0x18fc){
        EnvRay env{};Vec3 upper=desired,lower=desired;
        upper.y=desired.y+s.f(0x54);lower.y=desired.y-s.f(0x54);
        if(!initialized(provider.env_init(env,upper,lower,0xf)))return out;
        const Call c=provider.env_query(env);if(!supported(c))return out;
        if(c.result!=0){
            if(0.5f<env.time)desired={env.delta.x*env.time+env.start.x,env.delta.y*env.time+env.start.y,env.delta.z*env.time+env.start.z};
            const float vy=s.f(0xcc),fy=s.f(0xe4);
            s.setf(0xcc,0.0f<vy?0.0f:vy);s.setf(0xe4,0.0f<fy?0.0f:fy);
        }
    }
    if(supplied){
        const float x=desired.x-start.x,z=desired.z-start.z;
        out.body_skipped=((x*x+0.0f)+z*z)<0.0001f;
    }
    if(!out.body_skipped){
        Sphere q{};if(!initialized(provider.init(q,start,desired,s.f(0x34),Stage::Body)))return out;
        Filter filter{s.i(0x64),-1,-1,-1};
        Call c=provider.query(q,filter,Stage::Body);++out.body_queries;if(!supported(c))return out;
        if(c.result==0){desired=q.ray.end;flag(s,2,false);}
        else{
            flag(s,2,true);const Vec3 bias{0,(s.u(0xf8)&1)?1.0f:0.0f,0};
            bool stuck=true;Vec3 normal_sum{0,0,0};
            for(unsigned n=0;n<budget;++n){
                c=provider.redirect(q,bias);++out.redirects;if(!supported(c))return out;
                c=provider.query(q,filter,Stage::Body);++out.body_queries;if(!supported(c))return out;
                if(c.result==0){stuck=false;break;}
                if(0.001f<q.ray.hit_time)stuck=false;
                else{normal_sum.x=normal_sum.x+q.ray.normal.x;normal_sum.y=normal_sum.y+q.ray.normal.y;normal_sum.z=normal_sum.z+q.ray.normal.z;}
            }
            if(stuck&&(s.u(0xf8)&0x855)==0){
                out.stuck_fallback=true;
                if(!supported(provider.normalize(normal_sum)))return out;
                const float radius=s.f(0x34);
                normal_sum={normal_sum.x*radius,normal_sum.y*radius,normal_sum.z*radius};
                desired={desired.x+normal_sum.x,desired.y+normal_sum.y,desired.z+normal_sum.z};
                s.set(0xe0,0);s.set(0xe8,0);s.set(0xc8,0);s.set(0xd0,0);
                // Source intentionally does not test these ordinary returns.
                if(!supported(provider.init(q,start,desired,radius,Stage::Stuck)))return out;
                c=provider.query(q,filter,Stage::Stuck);++out.body_queries;if(!supported(c))return out;
            }
            desired=hit_point(q.ray);
        }
    }
    State fit_state{s.u(0xf8),s.v(0x10c)};
    FitProvider<Provider> fit_provider{provider,fit_state,s};
    out.fit=calculate(fit_state,{s.f(0x30),s.f(0x3c),s.i(0x64)},supplied,desired,fit_provider);
    s.set(0xf8,fit_state.flags);s.setv(0x10c,fit_state.floor_normal);
    if(out.fit.completion!=Completion::Complete){out.completion=out.fit.completion;out.original_return=out.fit.original_return;return out;}
    ResponseState response{s.u(0xf8),s.u(0x180),s.v(0x10c),desired,s.f(0xfc),s.f(0x184),s.f(0xcc),s.f(0x104)};
    respond(response,{s.f(0x30),s.f(0x38),s.f(0x24),s.f(0x28)},start,out.fit.floor,out.fit.ceiling);
    s.set(0xf8,response.flags);s.setv(0xb0,response.raised_position);
    s.setf(0xfc,response.floor_height);s.setf(0xcc,response.velocity_y);s.setf(0x104,response.vertical_offset);
    auto point=[&](Vec3 p,EnvFlags& e){e=provider.env_flags(p);++out.environment_points;
        if(!e.supported)out.completion=Completion::UnsupportedProvider;
        return e.supported;};
    EnvFlags current{};if(!point(s.v(0xb0),current))return out;
    flag(s,4,current.flags&1);flag(s,0x10,current.flags&4);flag(s,0x40,current.flags&2);flag(s,0x800,current.flags&8);
    Vec3 upper=response.raised_position,lower=response.raised_position;
    upper.y=upper.y+s.f(0x54);lower.y=lower.y-s.f(0x54);
    EnvFlags above{},below{};if(!point(upper,above)||!point(lower,below))return out;
    flag(s,8,!(above.flags&1)&&(below.flags&1));flag(s,0x20,!(above.flags&4)&&(below.flags&4));
    flag(s,0x80,!(above.flags&2)&&(below.flags&2));flag(s,0x1000,!(above.flags&8)&&(below.flags&8));
    s.setf(0xb4,s.f(0xb4)-s.f(0x38));
    EnvFlags anchor{};if(!point(s.v(0xb0),anchor))return out;flag(s,0x2000,anchor.flags&8);
    return out;
}
struct Locomotion {float forward_speed,side_speed;std::uint32_t code;};
inline Locomotion locomotion(WalkWords& s,float dt){
    const Vec3 a=s.v(0xb0),b=s.v(0x138),h=s.v(0x74),side=s.v(0x80);
    const Vec3 d{a.x-b.x,a.y-b.y,a.z-b.z};
    const float forward=((d.x*h.x+d.y*h.y)+d.z*h.z)/dt;
    const float lateral=((d.x*side.x+d.y*side.y)+d.z*side.z)/dt;
    const float threshold=s.f(8);std::uint32_t code;
    if((s.u(0xf8)&0x18fc)==0){
        if(!(s.u(0xf8)&1))code=6;
        else if(s.f(0xc)+(s.f(0x10)-s.f(0xc))*0.1f<forward)code=3;
        else if(threshold<lateral&&std::fabs(forward)<std::fabs(lateral)&&s.u(0x188)!=1&&s.u(0x188)!=2)code=11;
        else if(lateral< -threshold&&std::fabs(forward)<std::fabs(lateral)&&s.u(0x188)!=1&&s.u(0x188)!=2)code=10;
        else if(threshold<lateral&&std::fabs(forward)*1.5f<std::fabs(lateral))code=11;
        else if(lateral< -threshold&&std::fabs(forward)*1.5f<std::fabs(lateral))code=10;
        else if(threshold<forward)code=1;
        else if(forward< -threshold)code=2;
        else if(s.f(0x18)*0.5f<s.f(0xd4))code=4;
        else if(s.f(0xd4)< -(s.f(0x18)*0.5f))code=5;
        else code=0;
    }else{
        const float turn=s.f(0x18)*0.25f;
        code=(turn<std::fabs(s.f(0xd8))||turn<std::fabs(s.f(0xd4))||threshold<forward||threshold<std::fabs(lateral))?12:13;
    }
    s.set(0x100,code);return {forward,lateral,code};
}
} // namespace eqoa_movement_commit
#endif
