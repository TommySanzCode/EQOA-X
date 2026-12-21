#include "startup.hpp"
#include <cstring>
namespace eqoa_frontend { namespace startup {
namespace {
bool complete(const LegalCallbacks& c){return c.now&&c.draw&&c.release_focus;}
std::int32_t delta32(std::int64_t now,std::int64_t then){
    const auto word=std::uint32_t(now)-std::uint32_t(then);std::int32_t result;
    std::memcpy(&result,&word,4);return result;
}
std::int64_t minus7000(std::int64_t now){
    const auto word=std::uint64_t(now)-std::uint64_t(7000);std::int64_t result;
    std::memcpy(&result,&word,8);return result;
}
float fsub(float a,float b){volatile float result=a-b;return result;}
}
bool legal_focus(LegalState&s,const LegalCallbacks&c){
    if(!complete(c))return false;
    s.focus_time=c.now(c.context);s.active=true;return true;
}
bool legal_frame(LegalState&s,const LegalCallbacks&c){
    if(!s.active)return true;
    if(!complete(c))return false;
    const auto dt=delta32(c.now(c.context),s.focus_time);
    volatile float converted=static_cast<float>(dt);
    volatile float seconds=converted*0.001f;
    float opacity=1.0f;
    if(seconds>7.5f){s.active=false;c.release_focus(c.context);}
    else if(seconds>6.0f)opacity=fsub(1.0f,fsub(seconds,6.0f));
    else if(seconds<1.0f)opacity=seconds;
    if(seconds<7.0f){
        c.draw({0x4860c7b6u,0,0,0,3,opacity},c.context);
        c.draw({0xb1b30d9cu,320,0,0,3,opacity},c.context);
    }
    return true;
}
bool legal_key(LegalState&s,int key,const LegalCallbacks&c){
    if(!s.active||key!=0x90)return true;
    if(!complete(c))return false;
    if(delta32(c.now(c.context),s.focus_time)>5000)
        s.focus_time=minus7000(c.now(c.context));
    return true;
}
}}
