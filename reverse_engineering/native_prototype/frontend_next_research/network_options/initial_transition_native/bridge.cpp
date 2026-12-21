// Host-only allocation and event relay; excluded from the Xbox production unit.
#include "transition.hpp"
#include <new>
namespace a=eqoa::ntgui_animation;namespace t=eqoa::ntgui_initial_transition;
using U=std::uint32_t;using I=std::int32_t;
using Relay=bool(*)(void*,U,U,I*,U);
struct Session {
    a::Storage storage{};a::Pool pool;t::Transition transition;Relay relay;void* user;
    bool call(U kind,U target,I* values=nullptr,U count=0){return relay(user,kind,target,values,count);}
    static Session& self(void* p){return *static_cast<Session*>(p);}
    static bool geometry(void* p,U target,a::Geometry& g){I v[4];if(!self(p).call(1,target,v,4))return false;g={v[0],v[1],v[2],v[3]};return true;}
    static bool properties(void* p,U target,const a::Property* props,U count){I v[18];if(count>9)return false;for(U i=0;i<count;++i){v[i*2]=static_cast<I>(props[i].key);v[i*2+1]=props[i].value;}return self(p).call(2,target,v,count*2);}
    static bool callback(void* p,U id,U target,a::Record& r){return self(p).transition.callback(id,target,r);}
    static bool release(void* p){return self(p).call(3,0);}
    static bool enable(void* p,bool value){I v=value;return self(p).call(4,0,&v,1);}
    static bool reset(void* p){return self(p).call(7,0);}
    static bool shared(void* p,U first,U second){I v[2]={static_cast<I>(first),static_cast<I>(second)};return self(p).call(8,0,v,2);}
    static bool opacity(void* p,U target,I value){return self(p).call(5,target,&value,1);}
    static bool show(void* p,U target){return self(p).call(6,target);}
    static bool config(void* p,U key,I& value){return self(p).call(9,key,&value,1);}
    static bool audio(void* p,I a0,I a1,I a2,I a3){I v[4]={a0,a1,a2,a3};return self(p).call(10,0,v,4);}
    static bool task(void* p,U callback,U& result){I v=0;if(!self(p).call(11,callback,&v,1))return false;result=static_cast<U>(v);return true;}
    static bool device(void* p,I& value){return self(p).call(12,0,&value,1);}
    static bool erase(void* p,U key){return self(p).call(13,key);}
    static bool footer(void* p,U target){return self(p).call(14,target);}
    static bool selection(void* p,U& value){I v=0;if(!self(p).call(15,0,&v,1))return false;value=static_cast<U>(v);return true;}
    bool bind(t::Ids ids,U flags){
        return pool.bind(storage,{geometry,properties,callback,release,enable},this)==a::Status::Ok&&
            transition.bind(pool,ids,{reset,shared,opacity,show,config,audio,task,device,erase,footer,selection},this,flags)==t::Status::Ok;
    }
};
#define API extern "C" __declspec(dllexport)
API void* transition_create(Relay relay,void* user,const t::Ids* ids,U flags){auto* p=new(std::nothrow) Session;if(!p)return nullptr;p->relay=relay;p->user=user;if(!p->bind(*ids,flags)){delete p;return nullptr;}return p;}
API void transition_destroy(void* p){delete static_cast<Session*>(p);}
API U transition_begin(void* p){return static_cast<U>(Session::self(p).transition.begin());}
API U transition_tick(void* p){return static_cast<U>(Session::self(p).transition.tick());}
API const a::Storage* transition_storage(void* p){return &Session::self(p).storage;}
API const t::State* transition_state(void* p){return &Session::self(p).transition.state();}
API U transition_status(void* p){return static_cast<U>(Session::self(p).transition.status());}
API U transition_callback(void* p,U id,U target,a::Record* r){return Session::self(p).transition.callback(id,target,*r);}
