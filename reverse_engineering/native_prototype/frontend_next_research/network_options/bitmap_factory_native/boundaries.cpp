#include "factory.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <initializer_list>
using namespace eqoa::ntgui_bitmap_factory;
namespace {
size_t checks=0,cases=0;
void check(bool b){++checks;if(!b){std::fprintf(stderr,"check %zu failed\n",checks);std::exit(1);}}
struct Test {
    Storage s;Factory f;Services services;
    uint8_t buffers[object_capacity+1][24320];size_t allocations=0,resources=0,hooks=0;
    int mode=0;Property props[2]{};uint8_t name[64]{};uint32_t output=0xc0ffee;
    Request request{};
    static bool resource(void* p,uint32_t){auto& t=*static_cast<Test*>(p);++t.resources;if(t.mode==1)return false;if(t.mode==2)t.f.construct(t.request,t.output);return true;}
    static bool allocate(void* p,uint32_t n,Object& out){auto& t=*static_cast<Test*>(p);
        if(t.mode==3){out={};return true;}
        auto i=t.allocations++;std::memset(t.buffers[i],0xa5,n);out={uint32_t(0x3000000+i*0x10000),t.buffers[i],n};
        if(t.mode==4)out.data=reinterpret_cast<uint8_t*>(t.props);
        if(t.mode==5)out.id=0x3000000;
        if(t.mode==6)out.bytes=n-1;
        if(t.mode==7)out.id=0xfffffff0u;
        if(t.mode==8)return false;
        return true;
    }
    static bool diagnostic(void*,uint32_t e){return e==0x4fcc08;}
    static bool hook(void* p,Factory& f,uint32_t entry,Object o,const Request& r){auto& t=*static_cast<Test*>(p);++t.hooks;
        if(entry==0x14d3a4){uint32_t zero=0;std::memcpy(o.data+0x50,&zero,4);
            if(t.mode==9||t.mode==10){Request child{0x1c28b0,0,{t.name,5},nullptr,0};
                auto* result=t.mode==9?&const_cast<Property*>(r.properties)[0].key:reinterpret_cast<uint32_t*>(const_cast<uint8_t*>(r.name.data));
                f.create_child(child,*result);
            }
            if(t.mode==11)f.construct(r,t.output);
        }
        return true;
    }
    static bool parent_method(void* p,uint32_t,uint32_t& method){auto& t=*static_cast<Test*>(p);method=0x150bf0;
        if(t.mode==12){Request child{0x1c28b0,0,{t.name,5},nullptr,0};uint32_t out=99;t.f.create_child(child,out);check(out==99);}return true;
    }
    static bool attach(void*,uint32_t,uint32_t,Object){return true;}
    void reset(int m=0){f.~Factory();new(&f)Factory();allocations=resources=hooks=0;mode=m;output=0xc0ffee;
        std::memset(name,0,sizeof(name));std::memcpy(name,"name",4);props[0]={8,17,nullptr,0};props[1]={0x12,0,nullptr,0};
        request={0x1c28b0,0,{name,5},props,1};services={this,resource,allocate,diagnostic,hook,parent_method,attach};
        check(f.bind(s,services)==Fault::Ok);++cases;
    }
    void rejects(Fault want){check(f.construct(request,output)==want);check(output==0xc0ffee);check(s.depth==0);auto n=allocations;check(f.construct(request,output)==want);check(allocations==n);}
} t;
}
int main(){
    t.reset();t.request.class_id=1;t.rejects(Fault::UnknownClass);check(t.allocations==0);
    t.reset();t.request.count=257;t.rejects(Fault::InvalidOwnedInput);check(t.resources==0);
    t.reset();t.request.properties=nullptr;t.rejects(Fault::InvalidOwnedInput);
    t.reset();t.request.name={t.name,4};t.rejects(Fault::InvalidOwnedInput);
    t.reset();t.request.name={reinterpret_cast<const uint8_t*>(~uintptr_t(0)-1),8};t.rejects(Fault::InvalidOwnedInput);
    t.reset();t.request.name={nullptr,1};t.rejects(Fault::InvalidOwnedInput);
    t.reset();t.props[0].indirect=reinterpret_cast<const uint8_t*>(~uintptr_t(0)-1);t.props[0].indirect_bytes=8;t.rejects(Fault::InvalidOwnedInput);
    t.reset();auto props_before=t.props[0];check(t.f.construct(t.request,t.props[0].key)==Fault::InvalidOwnedInput);check(std::memcmp(&props_before,&t.props[0],sizeof(Property))==0);check(t.resources==0);
    t.reset(1);t.rejects(Fault::ServiceFailure);check(t.allocations==0);check(t.s.classes[0].words[0x50/4]==0);
    t.reset(2);t.rejects(Fault::Reentrant);check(t.allocations==0);
    t.reset(3);check(t.f.construct(t.request,t.output)==Fault::Ok);check(t.output==0);check(t.s.count==0);check(t.s.classes[0].words[0x50/4]==1);
    for(int m: {4,6,7}){t.reset(m);t.rejects(Fault::InvalidOwnedInput);check(t.s.count==0);check(t.allocations==1);}
    t.reset(8);t.rejects(Fault::ServiceFailure);check(t.s.count==1);check(t.hooks==0);check(t.buffers[0][0x4c]==0xa5);
    for(int m: {9,10}){t.reset(m);uint8_t before[sizeof(t.props)+sizeof(t.name)];std::memcpy(before,t.props,sizeof(t.props));std::memcpy(before+sizeof(t.props),t.name,sizeof(t.name));
        t.rejects(Fault::InvalidOwnedInput);check(t.s.count==1);check(t.allocations==1);check(std::memcmp(before,t.props,sizeof(t.props))==0);check(std::memcmp(before+sizeof(t.props),t.name,sizeof(t.name))==0);}
    t.reset(11);t.rejects(Fault::Reentrant);check(t.s.count==1);
    t.reset(12);t.request.parent=0x5555000;t.rejects(Fault::Reentrant);check(t.s.count==1);
    t.reset();t.props[0]={2,123,nullptr,0};t.rejects(Fault::UnsupportedProperty);check(t.s.count==1);check(t.hooks==1);
    t.reset();check(t.f.create_child(t.request,t.output)==Fault::Reentrant);check(t.output==0xc0ffee);check(t.allocations==0);
    t.reset();check(t.f.bind(t.s,t.services)==Fault::AlreadyBound);check(t.allocations==0);
    t.reset();check(t.f.construct(t.request,t.output)==Fault::Ok);auto first=t.s.objects[0];uint8_t before[1568];std::memcpy(before,first.data,sizeof(before));t.mode=5;t.output=0xc0ffee;t.rejects(Fault::InvalidOwnedInput);check(t.s.count==1);check(std::memcmp(before,first.data,sizeof(before))==0);
    t.reset();for(size_t i=0;i<object_capacity;++i){check(t.f.construct(t.request,t.output)==Fault::Ok);check(t.output==0x3000000+i*0x10000);}t.output=0xc0ffee;t.rejects(Fault::RegistryFull);check(t.allocations==object_capacity);check(t.s.count==object_capacity);
    std::printf("{\"status\":\"passed\",\"cases\":%zu,\"checks\":%zu}\n",cases,checks);
}
