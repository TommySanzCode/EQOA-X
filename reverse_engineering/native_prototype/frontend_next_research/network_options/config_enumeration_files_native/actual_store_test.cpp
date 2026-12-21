#include "owner.hpp"
#include <cstdio>
#include <new>
using namespace eqoa_eznetcnf_files;
static unsigned assertions=0,loader_messages=0,grammar_messages=0;
extern "C" {alignas(16) std::uint8_t enumeration_results[3*0x440]{};}
#ifdef EQOA_TARGET_PROBE
extern "C" void enumeration_failure(unsigned);
#endif
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"assertion %u\n",assertions);
#ifdef EQOA_TARGET_PROBE
    enumeration_failure(assertions);
#else
    std::exit(1);
#endif
}}
static bool classification(void*,int c,Word& flags){flags=(c>=48&&c<=57?4u:0u)|(c>=97&&c<=122?2u:0u)|(c>=65&&c<=90?1u:0u)|((c>=97&&c<=102)||(c>=65&&c<=70)?0x40u:0u)|((c>=9&&c<=13)||c==32?8u:0u);return true;}
static bool grammar_diagnostic(void*,eqoa_netcnf_grammar::Diagnostic,Environment&,Word,Word,Word& value){++grammar_messages;value=0xffffffff;return true;}
static bool loader_diagnostic(void*,eqoa_netcnf_loader::Diagnostic,Word,Word){++loader_messages;return true;}
struct Receiver {
    bool accept=true;unsigned count=0;
    Services services(){return {this,[](void* p,Buffer b,Word dest){auto& r=*static_cast<Receiver*>(p);check(b.capacity==0x440&&dest==0x560000);++r.count;return r.accept;},[](void*,eqoa_eznetcnf::Diagnostic,Word,Word){return true;}};}
};
int main(int argc,char** argv){
    if(argc!=2&&argc!=3)return 2;
    void* storage=std::malloc(sizeof(Memory));if(!storage)return 5;auto* memory=::new(storage)Memory{};
    std::array<std::uint8_t,0x870> bytes{};Environment env{bytes.data(),bytes.size(),0x510000};eqoa_netcnf_grammar::Services grammar{nullptr,grammar_diagnostic,classification};
    const std::uint8_t device[]="mc0:";Text path{device,sizeof(device),0x541004};
    for(unsigned reopen=0;reopen<3;++reopen){
        Receiver receiver;Owner owner{env,*memory,argv[1],eqoa_netcnf_files::new_xbox_identity(),grammar,{nullptr,loader_diagnostic},receiver.services()};eqoa_eznetcnf::Work work;
        const auto result=eqoa_eznetcnf::enumerate(path,0x560000,owner.services(),work);
        if(result.boundary!=eqoa_eznetcnf::Boundary::None||result.value!=6)std::fprintf(stderr,"enumeration=%u/%08x owner=%u profile=%u/%08x store=%u/%u\n",static_cast<unsigned>(result.boundary),result.value,static_cast<unsigned>(owner.fault()),static_cast<unsigned>(owner.profile_result().boundary),owner.profile_result().value,static_cast<unsigned>(owner.store().fault()),owner.store().native_error());
        check(result.boundary==eqoa_eznetcnf::Boundary::None&&result.value==6);check(owner.fault()==Fault::None&&owner.published()&&receiver.count==1);
        const auto& publication=owner.publication();Buffer output{const_cast<std::uint8_t*>(publication.data()),publication.size(),0x22000000};
        check(eqoa_eznetcnf::word(output,0)==6&&eqoa_eznetcnf::word(output,4)==1);check(eqoa_eznetcnf::word(output,8)==1&&eqoa_eznetcnf::word(output,12)==2&&eqoa_eznetcnf::word(output,16)==1);
        check(eqoa_eznetcnf::word(output,0x30)==1&&eqoa_eznetcnf::word(output,0x34)==1);check(std::strcmp(reinterpret_cast<const char*>(output.data+0x38),"Combination01")==0);
        check(eqoa_eznetcnf::word(output,0x98)==0&&eqoa_eznetcnf::word(output,0x9c)==0);check(std::strcmp(reinterpret_cast<const char*>(output.data+0xc0),"Missing device")==0);
        check(std::strcmp(reinterpret_cast<const char*>(output.data+0x78),"Network label")==0);check(!work.owns_records&&!work.owns_output&&!work.owns_lock&&!work.cleanup_pending);
        check(owner.rollback(work));std::memcpy(enumeration_results+reopen*0x440,output.data,0x440);
    }
    {Receiver r;Owner owner{env,*memory,argv[1],{},grammar,{nullptr,loader_diagnostic},r.services()};eqoa_eznetcnf::Work w;const auto result=eqoa_eznetcnf::enumerate(path,0x560000,owner.services(),w);
        check(result.boundary==eqoa_eznetcnf::Boundary::ProfileService&&owner.fault()==Fault::ProfileLookup);check(!owner.published()&&!r.count);check(owner.rollback(w));}
    {Receiver r;r.accept=false;Owner owner{env,*memory,argv[1],eqoa_netcnf_files::new_xbox_identity(),grammar,{nullptr,loader_diagnostic},r.services()};eqoa_eznetcnf::Work w;const auto result=eqoa_eznetcnf::enumerate(path,0x560000,owner.services(),w);
        check(result.boundary==eqoa_eznetcnf::Boundary::PublishService&&owner.fault()==Fault::Publication);check(!owner.published()&&r.count==1);check(owner.rollback(w));}
    {Receiver r;Owner owner{env,*memory,"invalid",eqoa_netcnf_files::new_xbox_identity(),grammar,{nullptr,loader_diagnostic},r.services()};eqoa_eznetcnf::Work w;const auto result=eqoa_eznetcnf::enumerate(path,0x560000,owner.services(),w);
        check(result.boundary==eqoa_eznetcnf::Boundary::CountService&&owner.fault()==Fault::IndexCount);check(!owner.published()&&!r.count);check(owner.rollback(w));}
    {Receiver r;auto identity=eqoa_netcnf_files::new_xbox_identity();identity.kind=eqoa_netcnf_files::IdentityKind::ImportedPs2;identity.bytes[0]^=0x80;
        Owner owner{env,*memory,argv[1],identity,grammar,{nullptr,loader_diagnostic},r.services()};eqoa_eznetcnf::Work w;const auto result=eqoa_eznetcnf::enumerate(path,0x560000,owner.services(),w);
        check(result.boundary==eqoa_eznetcnf::Boundary::None&&result.value==0xfffffff1u&&owner.fault()==Fault::None);check(!owner.published()&&!r.count);check(owner.rollback(w));}
    check(loader_messages>0&&grammar_messages>0);memory->~Memory();std::free(storage);
    if(argc==3){auto* f=std::fopen(argv[2],"wb");if(!f)return 3;const auto written=std::fwrite(enumeration_results,sizeof(enumeration_results),1,f);const auto closed=std::fclose(f);if(written!=1||closed)return 4;}
    ::printf("{\"status\":\"passed\",\"assertions\":%u,\"actual_reopens\":3,\"failure_scenarios\":4,\"bytes\":%u}\n",assertions,static_cast<unsigned>(sizeof(enumeration_results)));return 0;
}
