#include "lookup.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_lookup;
static unsigned assertions=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"assertion %u\n",assertions);std::exit(1);}}
struct Fixture {
    Memory memory;std::array<std::uint8_t,0x870> bytes{};Environment env{bytes.data(),bytes.size(),0x510000};Work work;
    const char* line="0,1,main.cnf,Combination1\n";bool read_ok=true,free_ok=true,env_ok=true,reenter_read=false,reenter_free=false;unsigned reads=0,frees=0,loads=0;Word loaded=26;
    Boundary recursive=Boundary::None;bool recursive_cleanup=true;
    static Text input(const char* p,Word address){return {reinterpret_cast<const std::uint8_t*>(p),std::strlen(p)+1,address};}
    Services services(){return {this,
        [](void* p,Word,Text& out,Word& value){auto& f=*static_cast<Fixture*>(p);++f.reads;if(f.reenter_read){auto s=f.services();f.recursive=select(f.env,f.memory,input("mc0:",0x541000),0,input("Profile1",0x543000),s,f.work).boundary;}if(!f.read_ok)return false;out=input(f.line,0x590000);value=f.loaded;return true;},
        [](void* p,Text){auto& f=*static_cast<Fixture*>(p);++f.frees;if(f.reenter_free)f.recursive_cleanup=cleanup(f.services(),f.work);return f.free_ok;},
        [](void* p,Environment& env,Word& value){auto& f=*static_cast<Fixture*>(p);++f.loads;check(!f.work.owns_index&&env.word(0)==0xbc60&&env.word(4)==0xb060&&env.word(0x14)==1);value=0;return f.env_ok;}};}
    Result run(Text label=input("Profile1",0x543000)){return select(env,memory,input("mc0:",0x541000),0,label,services(),work);}
};
int main(){
    {Fixture f;f.env.capacity=0;check(f.run().boundary==Boundary::Storage);check(!f.reads);}
    {Fixture f;f.env.address=0xbc60;check(f.run().boundary==Boundary::Storage);}
    {Fixture f;auto s=f.services();const std::uint8_t bad[]={'m','c'};check(select(f.env,f.memory,{bad,2,0x541000},0,Fixture::input("Profile1",0x543000),s,f.work).boundary==Boundary::MissingTerminator);}
    {Fixture f;std::memcpy(f.memory.device().data,"mc0:",5);auto s=f.services();check(select(f.env,f.memory,text(f.memory.device()),0,Fixture::input("Profile1",0x543000),s,f.work).boundary==Boundary::Storage);}
    {Fixture f;check(f.run(Fixture::input("NoNumber",0x543000)).boundary==Boundary::Canonical);check(!f.reads);}
    {Fixture f;std::array<char,257> name;name.fill('1');name.back()=0;check(f.run(Fixture::input(name.data(),0x543000)).boundary==Boundary::Storage);}
    {Fixture f;auto s=f.services();s.read_index=nullptr;check(select(f.env,f.memory,Fixture::input("mc0:",0x541000),0,Fixture::input("Profile1",0x543000),s,f.work).boundary==Boundary::ReadService);}
    {Fixture f;f.read_ok=false;check(f.run().boundary==Boundary::ReadService);check(!f.work.owns_index&&!f.frees&&!f.loads);}
    {Fixture f;auto s=f.services();s.free_index=nullptr;check(select(f.env,f.memory,Fixture::input("mc0:",0x541000),0,Fixture::input("Profile1",0x543000),s,f.work).boundary==Boundary::CleanupService);check(f.work.owns_index&&!f.loads);check(cleanup(f.services(),f.work));check(!f.work.owns_index);}
    {Fixture f;f.free_ok=false;check(f.run().boundary==Boundary::CleanupService);check(f.work.owns_index&&!f.loads);f.free_ok=true;check(cleanup(f.services(),f.work));check(f.work.result.boundary==Boundary::CleanupService&&!f.work.owns_index);check(cleanup(f.services(),f.work)&&f.frees==2);}
    {Fixture f;auto s=f.services();s.environment=nullptr;check(select(f.env,f.memory,Fixture::input("mc0:",0x541000),0,Fixture::input("Profile1",0x543000),s,f.work).boundary==Boundary::EnvironmentService);check(f.frees==1&&!f.work.owns_index);}
    {Fixture f;f.env_ok=false;check(f.run().boundary==Boundary::EnvironmentService);check(f.frees==1&&!f.work.owns_index);}
    {Fixture f;f.reenter_read=true;check(f.run().boundary==Boundary::None);check(f.recursive==Boundary::Reentrant);check(f.run().boundary==Boundary::AlreadyStarted&&f.reads==1);}
    {Fixture f;f.reenter_free=true;check(f.run().boundary==Boundary::None);check(!f.recursive_cleanup&&f.frees==1);}
    {Fixture f;f.loaded=0;f.line="";auto r=f.run();check(r.boundary==Boundary::None&&r.value==0xfffffff8u);check(f.frees==1&&!f.loads&&!f.work.owns_index);}
    {Fixture f;f.line="2147483648,1,main.cnf,Combination1\n";check(f.run().boundary==Boundary::Primitive);check(f.work.owns_index&&!f.loads);check(cleanup(f.services(),f.work)&&!f.work.owns_index);check(f.work.result.boundary==Boundary::Primitive);}
    {Fixture f;auto r=f.run({});check(r.boundary==Boundary::None&&r.value==0xfffffff5u&&!f.reads);}
    std::printf("{\"status\":\"passed\",\"assertions\":%u}\n",assertions);
}
