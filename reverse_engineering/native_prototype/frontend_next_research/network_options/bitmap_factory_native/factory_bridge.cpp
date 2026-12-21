#include "factory.hpp"
#include <cstdlib>
#include <cstring>
#include <new>
using namespace eqoa::ntgui_bitmap_factory;
namespace {
Storage storage;
Factory factory;
uint32_t next_id=0x3000000;
uint64_t events[4096][9];size_t event_count=0;
bool alloc_failure=false;
uint32_t failure_at=0,reenter_at=0,nest_at=0,depth_left=0;
uint32_t old_parent=0;
Object allocations[256];size_t allocated=0;
void emit(uint64_t kind,uint64_t a=0,uint64_t b=0,uint64_t c=0,uint64_t d=0,uint64_t e=0,uint64_t f=0) {
    auto& r=events[event_count++];r[0]=kind;r[1]=a;r[2]=b;r[3]=c;r[4]=d;r[5]=e;r[6]=f;r[7]=r[8]=0;
}
uint32_t get(Object o,size_t at){uint32_t x;std::memcpy(&x,o.data+at,4);return x;}
void put(Object o,size_t at,uint32_t x){std::memcpy(o.data+at,&x,4);}
bool resource(void*,uint32_t e){emit(1,e);return event_count!=failure_at;}
bool allocate(void*,uint32_t n,Object& o){
    emit(2,n);if(alloc_failure){o={};return event_count!=failure_at;}
    auto* p=static_cast<uint8_t*>(std::malloc(n));if(!p)return false;
    for(size_t i=0;i<n;++i)p[i]=uint8_t(i*29+0xa5);
    o={next_id,p,n};next_id+=(n+255)&~255u;allocations[allocated++]=o;return event_count!=failure_at;
}
bool allocation_error(void*,uint32_t e){emit(5,e);return event_count!=failure_at;}
bool hook(void*,Factory& owner,uint32_t entry,Object o,const Request& request){
    emit(3,entry,o.id,request.parent,get(o,8),get(o,0x5ac),request.count);
    auto this_event=event_count;
    put(o,8,entry);put(o,0x5ac,entry);if(entry==0x14d3a4)put(o,0x50,old_parent);
    if(this_event==reenter_at){uint32_t unchanged=0xaabbccdd;owner.construct(request,unchanged);if(unchanged!=0xaabbccdd)std::abort();}
    if((this_event==nest_at||depth_left) && entry==0x14d3a4){
        if(depth_left)--depth_left;
        uint32_t child=0x11223344;Request nested{0x1c28b0,0,request.name,nullptr,0};
        owner.create_child(nested,child);
    }
    return this_event!=failure_at;
}
bool parent_method(void*,uint32_t,uint32_t& method){
    // Controlled fixture parent has the live stShell class, as the original
    // instruction fixture does. It intentionally does not initialize it here.
    method=storage.classes[5].words[0xc0/4];return true;
}
bool attach(void*,uint32_t e,uint32_t p,Object o){emit(4,e,p,o.id,get(o,0x50));return event_count!=failure_at;}
}
extern "C" __declspec(dllexport) uint32_t reset() {
    for(size_t i=0;i<allocated;++i)std::free(allocations[i].data);
    allocated=0;next_id=0x3000000;event_count=0;failure_at=reenter_at=nest_at=depth_left=old_parent=0;alloc_failure=false;
    factory.~Factory();new(&factory)Factory();
    Services s{nullptr,resource,allocate,allocation_error,hook,parent_method,attach};
    return uint32_t(factory.bind(storage,s));
}
extern "C" __declspec(dllexport) uint32_t construct(uint32_t cls,uint32_t parent,const uint8_t* name,size_t name_n,const Property* props,size_t count,uint32_t* result,uint32_t fail) {
    event_count=0;alloc_failure=bool(fail);Request r{cls,parent,{name,name_n},props,count};return uint32_t(factory.construct(r,*result));
}
extern "C" __declspec(dllexport) size_t object_count(){return storage.count;}
extern "C" __declspec(dllexport) size_t object_data(size_t i,void* out,size_t capacity,uint32_t* id){if(i>=storage.count)return 0;auto o=storage.objects[i];if(capacity<o.bytes)return 0;std::memcpy(out,o.data,o.bytes);*id=o.id;return o.bytes;}
extern "C" __declspec(dllexport) size_t class_data(void* out,size_t capacity){if(capacity<sizeof(storage.classes))return 0;std::memcpy(out,storage.classes,sizeof(storage.classes));return sizeof(storage.classes);}
extern "C" __declspec(dllexport) size_t event_data(void* out,size_t capacity){size_t bytes=event_count*sizeof(events[0]);if(capacity<bytes)return 0;std::memcpy(out,events,bytes);return event_count;}
extern "C" __declspec(dllexport) void inject(uint32_t fail,uint32_t reenter,uint32_t nest,uint32_t depth){failure_at=fail;reenter_at=reenter;nest_at=nest;depth_left=depth;}
extern "C" __declspec(dllexport) uint32_t current_fault(){return uint32_t(factory.fault());}
extern "C" __declspec(dllexport) size_t current_depth(){return storage.depth;}
extern "C" __declspec(dllexport) void set_old_parent(uint32_t parent){old_parent=parent;}
