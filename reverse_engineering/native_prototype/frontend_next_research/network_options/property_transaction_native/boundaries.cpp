#include "transaction.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
using namespace eqoa::ntgui_property_transaction;
static unsigned assertions=0;
static void check(bool yes){++assertions;if(!yes){std::fprintf(stderr,"assertion %u\n",assertions);std::exit(1);}}
struct Fixture {
    std::array<std::uint8_t,0x100> live{};std::array<std::uint8_t,0x200> temporary{};Property property{0x39,7,nullptr,0};State state;Result result{0x1122334455667788ull};
    bool fail_free=false;Word class_size=0x100,method=0x3000000;unsigned frees=0;
    Object object(){return {0x2100000,live.data(),live.size()};}
    Services services(){return {this,
        [](void* p,Id,Word slot,Word& value){auto& f=*static_cast<Fixture*>(p);value=slot==0x44?f.class_size:f.method;return true;},
        [](void* p,Word n,Object& o){auto& f=*static_cast<Fixture*>(p);o={0x2600000,f.temporary.data(),n};return true;},
        [](void*,Word){return true;},
        [](void*,Id,Object,const Property*,std::size_t){return true;},
        [](void*,Id,Object,Object,Object,const Property*,std::size_t,std::uint64_t& value){value=9;return true;},
        [](void* p,Object){auto& f=*static_cast<Fixture*>(p);++f.frees;return !f.fail_free;}};}
    Status run(const Services& s){return update(state,s,object(),&property,1,result);}
};
int main(){
    {Fixture f;auto s=f.services();s.method=nullptr;check(f.run(s)==Status::MissingService);check(!f.state.allocation_live&&f.result.value==0x1122334455667788ull);}
    {Fixture f;f.class_size=0;check(f.run(f.services())==Status::InvalidClass);check(!f.state.allocation_live);}
    {Fixture f;f.class_size=0x101;check(f.run(f.services())==Status::InvalidClass);}
    {Fixture f;auto s=f.services();s.allocate=nullptr;check(f.run(s)==Status::MissingService);}
    {Fixture f;auto s=f.services();s.allocate=[](void*,Word,Object& o){o={};return true;};s.allocation_error=nullptr;check(f.run(s)==Status::MissingService);check(!f.state.allocation_live);}
    {Fixture f;auto s=f.services();s.allocate=[](void* p,Word,Object& o){auto& f=*static_cast<Fixture*>(p);o={0x2100000,f.live.data(),f.live.size()};return true;};check(f.run(s)==Status::InvalidAllocation);check(f.state.allocation_live&&f.result.value==0x1122334455667788ull);check(teardown(f.state,f.services())==Status::InvalidAllocation);check(!f.state.allocation_live&&!f.state.release_attempted&&f.frees==1);}
    {Fixture f;auto s=f.services();s.apply=nullptr;check(f.run(s)==Status::MissingService);check(f.state.allocation_live);check(teardown(f.state,f.services())==Status::MissingService);check(!f.state.allocation_live&&!f.state.release_attempted);}
    {Fixture f;f.method=0;check(f.run(f.services())==Status::MissingMethod);check(f.state.allocation_live);teardown(f.state,f.services());check(f.frees==1);}
    {Fixture f;auto s=f.services();s.notify=nullptr;check(f.run(s)==Status::MissingService);check(f.result.value==0x1122334455667788ull);teardown(f.state,f.services());}
    {Fixture f;f.fail_free=true;check(f.run(f.services())==Status::ServiceFailure);check(f.state.release_attempted&&f.state.allocation_live&&f.result.value==0x1122334455667788ull);check(teardown(f.state,f.services())==Status::ServiceFailure&&f.state.allocation_live);f.fail_free=false;check(teardown(f.state,f.services())==Status::ServiceFailure&&!f.state.allocation_live);check(f.frees==3);teardown(f.state,f.services());check(f.frees==3);}
    {Fixture f;auto s=f.services();s.release=nullptr;check(f.run(s)==Status::MissingService);check(!f.state.release_attempted&&f.state.allocation_live);teardown(f.state,f.services());check(!f.state.allocation_live);}
    {Fixture f;check(update(f.state,f.services(),{0,f.live.data(),f.live.size()},&f.property,1,f.result)==Status::InvalidInput);}
    {Fixture f;f.state.busy=true;check(teardown(f.state,f.services())==Status::Reentrant);check(!f.frees);}
    {Fixture f;check(update(f.state,f.services(),f.object(),nullptr,0,f.result)==Status::Ok);check(f.result.value==9&&f.frees==1&&!f.state.allocation_live);}
    ::printf("{\"status\":\"passed\",\"assertions\":%u}\n",assertions);
}
