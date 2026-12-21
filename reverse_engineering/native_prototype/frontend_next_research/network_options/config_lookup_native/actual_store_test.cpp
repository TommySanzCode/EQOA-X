#include "binding.hpp"
#include "listing.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <new>
using namespace eqoa_netcnf_lookup;
static unsigned assertions=0,loader_diagnostics=0,grammar_diagnostics=0;
extern "C" {alignas(16) std::uint8_t profile_results[3*(0x870+0x3800)+0x3800+3*0x208+4]{};}
#ifdef EQOA_TARGET_PROBE
extern "C" void profile_failure(unsigned);
#endif
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"assertion %u\n",assertions);
#ifdef EQOA_TARGET_PROBE
    profile_failure(assertions);
#else
    std::exit(1);
#endif
}}
static bool classification(void*,int c,Word& flags){flags=(c>=48&&c<=57?4u:0u)|(c>=97&&c<=122?2u:0u)|(c>=65&&c<=90?1u:0u)|((c>=97&&c<=102)||(c>=65&&c<=70)?0x40u:0u)|((c>=9&&c<=13)||c==32?8u:0u);return true;}
static bool grammar_diag(void*,eqoa_netcnf_grammar::Diagnostic,Environment&,Word,Word,Word& result){++grammar_diagnostics;result=0xffffffff;return true;}
static bool loader_diag(void*,eqoa_netcnf_loader::Diagnostic,Word,Word){++loader_diagnostics;return true;}
static Text input(const char* p,Word address){return {reinterpret_cast<const std::uint8_t*>(p),std::strlen(p)+1,address};}
int main(int argc,char** argv){
    if(argc!=2&&argc!=3)return 2;
    void* storage=std::malloc(sizeof(Memory));if(!storage)return 5;
    auto* memory=::new(storage) Memory{};std::array<std::uint8_t,0x870> bytes{};Environment env{bytes.data(),bytes.size(),0x510000};
    auto reset=[&](){std::memset(memory->bytes,0,sizeof(memory->bytes));bytes.fill(0);env.word(8,0xe000);env.word(0xc,0xe000);env.word(0x10,0xe800);};
    eqoa_netcnf_grammar::Services grammar{nullptr,grammar_diag,classification};
    for(bool output:{false,true}){
        reset();eqoa_netcnf_files::NativeStore store(env,memory->view(),argv[1],eqoa_netcnf_files::new_xbox_identity());eqoa_netcnf_files::ReaderWork reader;
        std::array<std::uint8_t,3*0x208> records;records.fill(0xa5);
        const auto r=list(*memory,input("mc0:",0x541000),0,output?Destination{records.data(),records.size(),0x580000}:Destination{},store.services(),reader);
        check(r.boundary==Boundary::None&&r.value==3&&r.scan.count==3);check(r.scan.completed==(output?3u:0u));check(!store.owns_file()&&!store.owns_memory()&&!store.owns_lock());
        if(output){
            for(unsigned i=0;i<3;++i){Word type=99,slot=99;std::memcpy(&type,records.data()+i*0x208,4);std::memcpy(&slot,records.data()+i*0x208+4,4);check(type==0&&slot==i+1);}
            check(std::strcmp(reinterpret_cast<const char*>(records.data()+8),"main.cnf")==0);check(std::strcmp(reinterpret_cast<const char*>(records.data()+0x108),"Combination1")==0);check(std::strcmp(reinterpret_cast<const char*>(records.data()+2*0x208+0x108),"Combination03")==0);
            const std::size_t offset=3*(0x870+0x3800);std::memcpy(profile_results+offset,memory->bytes,sizeof(memory->bytes));std::memcpy(profile_results+offset+sizeof(memory->bytes),records.data(),records.size());std::memcpy(profile_results+sizeof(profile_results)-4,&r.value,4);
        }
    }
    for(unsigned reopen=0;reopen<3;++reopen){
        reset();eqoa_netcnf_files::NativeStore store(env,memory->view(),argv[1],eqoa_netcnf_files::new_xbox_identity());Binding binding{env,*memory,store,grammar,{nullptr,loader_diag}};Work work;
        const auto r=select(env,*memory,input("mc0:/ignored",0x541000),0,input("Saved profile 1",0x543000),binding.services(),work);
        if(r.boundary!=Boundary::None||r.value)std::fprintf(stderr,"lookup=%u/%08x index=%u reader=%u environment=%u/%u/%08x store=%u error=%u\n",static_cast<unsigned>(r.boundary),r.value,static_cast<unsigned>(binding.index_result.result.boundary),static_cast<unsigned>(binding.index_result.reader.boundary),static_cast<unsigned>(binding.environment_result.boundary),static_cast<unsigned>(binding.environment_result.loader),binding.environment_result.value,static_cast<unsigned>(store.fault()),store.native_error());
        check(r.boundary==Boundary::None&&r.value==0);check(!work.owns_index&&!store.owns_file()&&!store.owns_memory()&&!store.owns_lock());
        check(env.word(0)==0xbc60&&env.word(0x14)==1);check(env.word(0xc)>0xe000&&env.word(0xc)<0xe800);check(env.word(0x2c)==0&&env.word(0x30)==0&&env.word(0x34)==0);
        const auto root=eqoa_netcnf_storage::resolve(env,memory->view(),env.word(0x18));const auto node=eqoa_netcnf_storage::resolve(env,memory->view(),eqoa_netcnf_storage::word(root));const auto attached=eqoa_netcnf_storage::resolve(env,memory->view(),eqoa_netcnf_storage::word(node,0x14));
        check(attached.bytes&&eqoa_netcnf_storage::word(attached)==2&&attached.bytes[0x10]==1);
        const auto address=eqoa_netcnf_storage::resolve(env,memory->view(),eqoa_netcnf_storage::word(attached,0x1c));check(address.bytes&&std::strcmp(reinterpret_cast<const char*>(address.bytes),"10.0.2.15")==0);
        check(std::strcmp(reinterpret_cast<const char*>(memory->label().data),"Combination1")==0);check(std::strcmp(reinterpret_cast<const char*>(memory->scratch().data),"main.cnf")==0);
        std::memcpy(profile_results+reopen*(bytes.size()+sizeof(memory->bytes)),bytes.data(),bytes.size());std::memcpy(profile_results+reopen*(bytes.size()+sizeof(memory->bytes))+bytes.size(),memory->bytes,sizeof(memory->bytes));
        check(binding.rollback(work));
    }
    for(auto entry:{std::pair<int,const char*>{0,"Profile2"},{0,"Profile03"},{0,"Profile4"},{1,"Device"},{2,"Network"}}){
        reset();eqoa_netcnf_files::NativeStore store(env,memory->view(),argv[1],eqoa_netcnf_files::new_xbox_identity());Binding binding{env,*memory,store,grammar,{nullptr,loader_diag}};Work work;
        const auto r=select(env,*memory,input("mc0:",0x541000),entry.first,input(entry.second,0x543000),binding.services(),work);
        // Original 642c maps a negative reader result to -1 after diagnosis.
        const Word expected=entry.first?0u:std::strcmp(entry.second,"Profile2")==0?0xffffffffu:std::strcmp(entry.second,"Profile4")==0?0xfffffff8u:0u;
        if(r.boundary!=Boundary::None||r.value!=expected)std::fprintf(stderr,"selection %s: boundary=%u value=%08x expected=%08x environment=%u/%u/%08x\n",entry.second,static_cast<unsigned>(r.boundary),r.value,expected,static_cast<unsigned>(binding.environment_result.boundary),static_cast<unsigned>(binding.environment_result.loader),binding.environment_result.value);
        check(r.boundary==Boundary::None&&r.value==expected);check(binding.rollback(work));check(!store.owns_file()&&!store.owns_memory()&&!store.owns_lock());
    }
    reset();{
        eqoa_netcnf_files::NativeStore store(env,memory->view(),argv[1],{});Binding binding{env,*memory,store,grammar,{nullptr,loader_diag}};Work work;
        const auto r=select(env,*memory,input("mc0:",0x541000),1,input("Device",0x543000),binding.services(),work);
        check(r.boundary==Boundary::EnvironmentService&&binding.loader.native_stopped&&store.fault()==eqoa_netcnf_files::StoreFault::MissingIdentity);check(binding.rollback(work));check(!store.owns_memory()&&!store.owns_file());
    }
    check(loader_diagnostics>0&&grammar_diagnostics==0);memory->~Memory();std::free(storage);
    if(argc==3){auto* f=std::fopen(argv[2],"wb");if(!f)return 3;const auto wrote=std::fwrite(profile_results,sizeof(profile_results),1,f);const auto closed=std::fclose(f);if(wrote!=1||closed)return 4;}
    ::printf("{\"status\":\"passed\",\"assertions\":%u,\"actual_reopens\":3,\"other_selections\":6,\"index_lists\":2,\"bytes\":%u}\n",assertions,static_cast<unsigned>(sizeof(profile_results)));
    return 0;
}
