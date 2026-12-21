#include "scene.hpp"
#include <cstring>
using namespace eqoa::ntgui_scene;
struct Fixture { Input input;Services services;Workspace workspace;uint32_t calls=0,mode=0; };
static bool call(void*p,const Event&,uint32_t&result){auto&f=*static_cast<Fixture*>(p);++f.calls;result=f.calls;if(f.mode==1)construct(f.input,f.services,f.workspace);if(f.mode==2)result=0;return true;}
static void setup(Fixture&f){f.input.root=1;f.services={&f,call};}
extern "C" __declspec(dllexport) uint32_t boundary(uint32_t which){
    Fixture f;setup(f);
    if(which==0){f.mode=1;const auto s=construct(f.input,f.services,f.workspace);return s==Status::Reentrant&&f.calls==1&&!f.workspace.busy&&construct(f.input,f.services,f.workspace)==s&&f.calls==1;}
    if(which==1){f.mode=2;const auto s=construct(f.input,f.services,f.workspace);return s==Status::InvalidHandle&&f.calls==2&&!f.workspace.busy&&construct(f.input,f.services,f.workspace)==s&&f.calls==2;}
    if(which==2||which==3){if(which==2)f.input.root=0;else f.services.call=nullptr;Workspace before=f.workspace;const auto s=construct(f.input,f.services,f.workspace);return s==Status::InvalidService&&!f.calls&&std::memcmp(&before,&f.workspace,sizeof before)==0;}
    if(which==4){f.workspace.status=Status::ServiceFailure;Workspace before=f.workspace;return construct(f.input,f.services,f.workspace)==Status::ServiceFailure&&!f.calls&&std::memcmp(&before,&f.workspace,sizeof before)==0;}
    if(which==5){f.workspace.started=true;Workspace before=f.workspace;return construct(f.input,f.services,f.workspace)==Status::AlreadyStarted&&!f.calls&&std::memcmp(&before,&f.workspace,sizeof before)==0;}
    if(which==6||which==7){alignas(Workspace) uint8_t raw[sizeof(Workspace)+sizeof(Input)+sizeof(Services)];std::memset(raw,0x5a,sizeof raw);uint8_t before[sizeof raw];std::memcpy(before,raw,sizeof raw);auto&w=*reinterpret_cast<Workspace*>(raw);
        const auto s=which==6?construct(*reinterpret_cast<Input*>(raw),f.services,w):construct(f.input,*reinterpret_cast<Services*>(raw),w);return s==Status::InvalidOwnedInput&&!f.calls&&std::memcmp(before,raw,sizeof raw)==0;}
    return 0;
}
