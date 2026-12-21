// Host test bridge only: allocation here is not part of the Xbox component.
#include "animation.hpp"
#include <new>
#include <cstring>
namespace a=eqoa::ntgui_animation;
struct Session {a::Storage storage{};a::Pool pool;};
#define API extern "C" __declspec(dllexport)
API void* anim_create(a::Services* services,void* user) {
    auto* s=new(std::nothrow) Session;
    if(!s)return nullptr;
    if(s->pool.bind(s->storage,*services,user)!=a::Status::Ok){delete s;return nullptr;}
    return s;
}
API void anim_destroy(void* p){delete static_cast<Session*>(p);}
API unsigned anim_enqueue(void* p,const a::Record* r,std::int32_t* index){return static_cast<unsigned>(static_cast<Session*>(p)->pool.enqueue(*r,*index));}
API unsigned anim_tick(void* p){return static_cast<unsigned>(static_cast<Session*>(p)->pool.tick());}
API unsigned anim_rebind(void* p,a::Services* services,void* user){auto& s=*static_cast<Session*>(p);return static_cast<unsigned>(s.pool.bind(s.storage,*services,user));}
API const void* anim_storage(void* p){return &static_cast<Session*>(p)->storage;}
API unsigned anim_status(void* p){return static_cast<unsigned>(static_cast<Session*>(p)->pool.status());}
API unsigned anim_fade(int elapsed,int duration,int* screen,int* shared){return a::fade(elapsed,duration,*screen,*shared);}
API void anim_make(a::Record* out,unsigned target,unsigned flags,int delay,int duration,int priority,int x,int y,int right,int bottom){*out=a::make_record(target,flags,delay,duration,priority,x,y,right,bottom);}
