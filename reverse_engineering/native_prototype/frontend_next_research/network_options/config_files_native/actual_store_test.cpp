#include "loader_binding.hpp"
#include "../config_environment_native/environment.hpp"
#include "../config_grammar_native/original_tables.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_files;
static unsigned assertions=0,diagnostics=0;
extern "C" {alignas(16) std::uint8_t cnf_results[3*(0x870+0x800)]{};}
#ifdef EQOA_TARGET_PROBE
extern "C" void cnf_failure(unsigned);
#endif
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);
#ifdef EQOA_TARGET_PROBE
    cnf_failure(assertions);
#else
    std::exit(1);
#endif
}}
struct Name {const char* text;};
static bool borrow(void* p,Word address,Text& out){auto& name=*static_cast<Name*>(p);if(address!=0x570000)return false;out={reinterpret_cast<const std::uint8_t*>(name.text),std::strlen(name.text)+1,address};return true;}
static bool classification(void*,int c,Word& flags){flags=(c>=48&&c<=57?4u:0u)|(c>=97&&c<=122?2u:0u)|(c>=65&&c<=90?1u:0u)|((c>=97&&c<=102)||(c>=65&&c<=70)?0x40u:0u)|((c>=9&&c<=13)||c==32?8u:0u);return true;}
static bool grammar_diagnostic(void*,eqoa_netcnf_grammar::Diagnostic,Environment&,Word,Word,Word& returned){++diagnostics;returned=0xffffffff;return true;}
static bool loader_diagnostic(void*,eqoa_netcnf_loader::Diagnostic,Word,Word){++diagnostics;return true;}
int main(int argc,char** argv){
    if(argc!=2&&argc!=3)return 2;
    std::array<std::uint8_t,0x870> bytes{};std::array<std::uint8_t,0x800> memory{};
    Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};
    auto reset=[&](){bytes.fill(0);memory.fill(0);env.word(8,arena.address);env.word(0xc,arena.address);env.word(0x10,arena.address+arena.capacity);env.word(0x14,1);env.word(4,0x570000);};
    reset();Name name{"mc0:/BWNETCNF/plain.bin"};Lookup names{&name,borrow};
    {NativeStore store(env,arena,argv[1],new_xbox_identity(),names);ReaderWork w;const auto s=store.services();auto r=read_file(0x570000,false,s,w);
        check(r.boundary==ReaderBoundary::None&&r.value==8);check(w.buffer.data[0]=='A'&&w.buffer.data[1]==0&&std::memcmp(w.buffer.data+2,"binary",6)==0&&w.buffer.data[8]==0);check(!store.owns_file()&&store.owns_memory());
        cleanup_reader(s,w);check(!store.owns_memory()&&!store.owns_lock());}
    name.text="mc0:/BWNETCNF/attach.cnf";
    const char expected[]="# <Sony Computer Entertainment Inc.>\ntype 2\ndhcp\naddress \"10.0.2.15\"\n";
    {NativeStore store(env,arena,argv[1],new_xbox_identity(),names);ReaderWork w;const auto s=store.services();auto r=read_file(0x570000,true,s,w);
        check(r.boundary==ReaderBoundary::None&&r.value==sizeof(expected)-1);check(std::memcmp(w.buffer.data,expected,sizeof(expected))==0);check(std::memcmp(w.identity_bytes,"EQOAXBX1",8)==0);cleanup_reader(s,w);check(!store.owns_memory()&&!store.owns_file());}
    {NativeStore store(env,arena,argv[1],{},names);ReaderWork w;const auto r=read_file(0x570000,true,store.services(),w);check(r.boundary==ReaderBoundary::ServiceFailure&&r.action==Action::Identity&&store.fault()==StoreFault::MissingIdentity);check(!store.owns_file()&&!store.owns_memory());}
    name.text="mc0:/BWNETCNF/absent.cnf";
    {NativeStore store(env,arena,argv[1],new_xbox_identity(),names);ReaderWork w;const auto r=read_file(0x570000,false,store.services(),w);check(r.boundary==ReaderBoundary::None&&r.value==0xfffffffd&&store.native_error()!=0);check(!store.owns_file()&&!store.owns_memory());}
    for(const char* bad:{"mc0:/../outside","pfs0:/etc/network/net.db","mc0:/BWNETCNF/a:b","mc0:/BWNETCNF//file"}){
        name.text=bad;NativeStore store(env,arena,argv[1],new_xbox_identity(),names);ReaderWork w;const auto r=read_file(0x570000,false,store.services(),w);check(r.boundary==ReaderBoundary::ServiceFailure&&r.action==Action::Open);check(!store.owns_file()&&!store.owns_memory());}
    name.text="mc0:/BWNETCNF/main.cnf";
    for(unsigned reopen=0;reopen<3;++reopen){
        reset();
        // Stable native caller-name storage is outside the allocator prefix.
        // The sealed environment's address view covers only environment/arena
        // storage, so it cannot inspect the original separate global name pool.
        std::memcpy(memory.data()+0x700,name.text,std::strlen(name.text)+1);
        env.word(4,arena.address+0x700);env.word(0x10,arena.address+0x700);
        NativeStore store(env,arena,argv[1],new_xbox_identity(),names);LoaderBinding binding{env,arena,store,names};auto files=binding.services();files.diagnostic=loader_diagnostic;
        eqoa_netcnf_grammar::Services grammar{nullptr,grammar_diagnostic,classification};
        eqoa_netcnf_environment::Owner owner{env,arena,files,grammar,{eqoa_netcnf_grammar::original::net,eqoa_netcnf_grammar::original::attach,eqoa_netcnf_grammar::original::dial}};
        const auto r=eqoa_netcnf_environment::load_environment(owner);
        if(r.stopped()||r.value||binding.native_stopped)std::fprintf(stderr,"environment boundary=%u loader=%u result=%08x reader=%u/%u/%08x path=%u store=%u error=%u\n",static_cast<unsigned>(r.boundary),static_cast<unsigned>(r.loader),r.value,static_cast<unsigned>(binding.reader_result.boundary),static_cast<unsigned>(binding.reader_result.action),binding.reader_result.value,static_cast<unsigned>(binding.path_result.boundary),static_cast<unsigned>(store.fault()),store.native_error());
        check(!r.stopped()&&r.value==0&&!binding.native_stopped);check(!store.owns_file()&&!store.owns_memory()&&!store.owns_lock());check(env.word(0x2c)==0&&env.word(0x30)==0&&env.word(0x34)==0);
        const auto root=eqoa_netcnf_storage::resolve(env,arena,env.word(0x18));const auto node=eqoa_netcnf_storage::resolve(env,arena,eqoa_netcnf_storage::word(root));const auto attached=eqoa_netcnf_storage::resolve(env,arena,eqoa_netcnf_storage::word(node,0x14));
        check(attached.bytes&&eqoa_netcnf_storage::word(attached)==2&&attached.bytes[0x10]==1);
        const auto address=eqoa_netcnf_storage::resolve(env,arena,eqoa_netcnf_storage::word(attached,0x1c));check(address.bytes&&std::strcmp(reinterpret_cast<const char*>(address.bytes),"10.0.2.15")==0);
        std::memcpy(cnf_results+reopen*(bytes.size()+memory.size()),bytes.data(),bytes.size());
        std::memcpy(cnf_results+reopen*(bytes.size()+memory.size())+bytes.size(),memory.data(),memory.size());
    }
    if(argc==3){auto* output=std::fopen(argv[2],"wb");if(!output)return 3;const auto count=std::fwrite(cnf_results,sizeof(cnf_results),1,output);const auto closed=std::fclose(output);if(count!=1||closed)return 4;}
    check(diagnostics==0);::printf("{\"status\":\"passed\",\"assertions\":%u,\"actual_environment_reopens\":3}\n",assertions);
    return 0;
}
