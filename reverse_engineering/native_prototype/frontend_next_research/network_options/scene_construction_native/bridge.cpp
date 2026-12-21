#include "scene.hpp"
#include <cstring>
using namespace eqoa::ntgui_scene;
struct Capture {uint32_t*words;uint32_t size,used=0,calls=0,nodes=0,fail=0;};
static bool capture(void*context,const Event&e,uint32_t&result){
    auto&c=*static_cast<Capture*>(context);++c.calls;
    if(c.size-c.used<7+e.property_count*8)return false;
    auto*p=c.words+c.used;*p++=uint32_t(e.operation);*p++=e.id;*p++=e.a;*p++=e.b;*p++=e.c;*p++=e.property_count;
    for(uint32_t i=0;i<e.property_count;++i){const auto&v=e.properties[i];*p++=v.key;*p++=v.is_color;*p++=uint32_t(v.value);*p++=uint32_t(v.value>>32);std::memcpy(p,v.color.bytes,16);p+=4;}
    if(e.operation==Operation::Create)result=0x2400000+(c.nodes++)*0x1000;
    if(e.operation==Operation::Dictionary)result=0x3000000+e.a*256;
    *p++=result;c.used=uint32_t(p-c.words);return c.calls!=c.fail;
}
extern "C" __declspec(dllexport) uint32_t native_scene(const Input*input,uint32_t*out,uint32_t size,uint32_t fail){
    if(size<32)return 0xffffffff;
    Workspace workspace;Capture context{out+32,size-32,0,0,0,fail};Services services{&context,capture};
    const auto status=construct(*input,services,workspace);
    out[0]=uint32_t(status);out[1]=context.used;out[2]=context.calls;out[3]=context.nodes;out[4]=workspace.busy;out[5]=workspace.started;
    const auto calls=context.calls;out[6]=uint32_t(construct(*input,services,workspace));out[7]=context.calls-calls;
    std::memcpy(out+8,&workspace.handles,sizeof workspace.handles);return uint32_t(status);
}
