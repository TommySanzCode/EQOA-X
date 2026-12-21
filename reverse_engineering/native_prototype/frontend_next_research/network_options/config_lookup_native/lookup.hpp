#pragma once
#include "../config_profiles_native/index.hpp"
#include "../config_environments/primitives.hpp"
#include "../config_parser_native/parser.hpp"
namespace eqoa_netcnf_lookup {
using eqoa_netcnf_files::Text;using eqoa_netcnf_files::Destination;using Word=std::uint32_t;
using eqoa_netcnf_parser::Environment;using eqoa_netcnf_parser::Arena;
// Owned representation of the original global names, with allocation confined
// to e000..e800. Names retain their original addresses and aliasing/lifetime.
struct alignas(4) Memory {
    std::uint8_t bytes[0x3800]{};
    Destination scratch(){return {bytes+0x60,0x400,0xb060};}
    Destination device(){return {bytes+0xc60,0x400,0xbc60};}
    Destination label(){return {bytes+0x1060,0x400,0xc060};}
    Arena view(){return {bytes,sizeof(bytes),0xb000};}
};
enum class Boundary:Word {None,Storage,MissingTerminator,Canonical,Primitive,ReadService,CleanupService,EnvironmentService,AlreadyStarted,Reentrant};
struct Result {Boundary boundary=Boundary::None;Word value=0;};
struct Services {
    void* user=nullptr;
    // Services retain their own interrupted ownership. The coordinator never
    // supplies a successful read or environment in place of a service failure.
    bool(*read_index)(void*,Word path,Text& document,Word& original_result)=nullptr;
    bool(*free_index)(void*,Text document)=nullptr;
    bool(*environment)(void*,Environment&,Word& original_result)=nullptr;
};
struct Work {bool started=false,busy=false,owns_index=false;Text document{};Result result{};};
inline Text text(Destination d){return {d.data,d.capacity,d.address};}
inline bool cleanup(const Services& s,Work& w){
    if(w.busy)return false;
    if(!w.owns_index)return true;
    w.busy=true;const bool done=s.free_index&&s.free_index(s.user,w.document);w.busy=false;
    if(!done){if(w.result.boundary==Boundary::None)w.result.boundary=Boundary::CleanupService;return false;}
    w.owns_index=false;w.document={};return true;
}
inline Result copy(Text source,Destination target){
    std::size_t n;if(!eqoa_netcnf_files::text_size(source,n))return {Boundary::MissingTerminator,0};
    if(!target.data||n+1>target.capacity||eqoa_netcnf_storage::overlap(source.address,n+1,target.address,n+1))return {Boundary::Storage,0};
    std::memcpy(target.data,source.data,n+1);return {};
}
inline Result canonical(Destination device,Destination label){
    std::size_t n;if(!eqoa_netcnf_files::text_size(text(label),n))return {Boundary::MissingTerminator,0};
    if(n>=256)return {Boundary::Storage,0};
    std::array<std::uint8_t,256> name{};std::memcpy(name.data(),label.data,256);
    const auto r=eqoa_netcnf_research::canonicalize(std::string_view(reinterpret_cast<const char*>(device.data)),name);
    if(r.boundary!=eqoa_netcnf_research::Boundary::None)return {Boundary::Canonical,0};
    std::memcpy(label.data,name.data(),256);return {Boundary::None,static_cast<Word>(r.original_result)};
}
// Original 24c8: select by type and canonical label, copy the filename into the
// shared b060 global, release the index, then hand that same global to 6c80.
inline Result select(Environment& env,Memory& memory,Text device,std::int32_t type,Text label,const Services& services,Work& work){
    if(work.busy)return {Boundary::Reentrant,0};
    if(work.started)return {Boundary::AlreadyStarted,0};
    work.started=true;work.busy=true;
    auto finish=[&](Result result)->Result{work.busy=false;if(work.result.boundary==Boundary::None)work.result=result;return work.result;};
    if(!env.valid()||eqoa_netcnf_storage::overlap(env.address,env.capacity,0xb000,sizeof(memory.bytes)))return finish({Boundary::Storage,0});
    const auto path=memory.device(),wanted=memory.label(),scratch=memory.scratch();
    auto r=copy(device,path);if(r.boundary!=Boundary::None)return finish(r);
    auto primitive=eqoa_netcnf_profiles::normalize_index_path(path);
    if(primitive.boundary!=eqoa_netcnf_profiles::Boundary::None)return finish({Boundary::Primitive,0});
    if(eqoa_netcnf_files::negative(primitive.value))return finish({Boundary::None,primitive.value});
    if(!label.data)return finish({Boundary::None,0xfffffff5u});
    r=copy(label,wanted);if(r.boundary!=Boundary::None)return finish(r);
    if(!type){r=canonical(path,wanted);if(r.boundary!=Boundary::None||eqoa_netcnf_files::negative(r.value))return finish(r);}
    Word loaded=0;
    if(!services.read_index||!services.read_index(services.user,path.address,work.document,loaded))return finish({Boundary::ReadService,0});
    work.owns_index=work.document.data!=nullptr;
    if(eqoa_netcnf_files::negative(loaded)||!loaded){
        // A real zero-byte read can still allocate a buffer. Release that native
        // allocation explicitly; original 24c8 leaves it unfreed on this branch.
        const Word value=eqoa_netcnf_files::negative(loaded)?loaded:0xfffffff8u;
        work.busy=false;if(!cleanup(services,work))return finish(work.result);return finish({Boundary::None,value});
    }
    std::size_t end;if(!eqoa_netcnf_files::text_size(work.document,end))return finish({Boundary::MissingTerminator,0});
    std::size_t at=0;bool found=false;
    while(at<end){
        const Text line{work.document.data+at,work.document.capacity-at,work.document.address+static_cast<Word>(at)};
        primitive=eqoa_netcnf_profiles::matches_type(line,type,scratch);
        if(primitive.boundary!=eqoa_netcnf_profiles::Boundary::None)return finish({Boundary::Primitive,0});
        if(primitive.value==1){
            primitive=eqoa_netcnf_profiles::field(line,3,scratch);
            if(primitive.boundary!=eqoa_netcnf_profiles::Boundary::None)return finish({Boundary::Primitive,0});
            if(!primitive.value&&std::strcmp(reinterpret_cast<const char*>(scratch.data),reinterpret_cast<const char*>(wanted.data))==0){
                primitive=eqoa_netcnf_profiles::field(line,2,scratch);
                if(primitive.boundary!=eqoa_netcnf_profiles::Boundary::None)return finish({Boundary::Primitive,0});
                if(!primitive.value){found=true;break;}
            }
        }
        primitive=eqoa_netcnf_profiles::next_line(line);
        if(primitive.boundary!=eqoa_netcnf_profiles::Boundary::None)return finish({Boundary::Primitive,0});
        at=primitive.value-work.document.address;
    }
    work.busy=false;if(!cleanup(services,work))return finish(work.result);
    if(!found)return finish({Boundary::None,0xfffffff8u});
    env.word(0,path.address);env.word(4,scratch.address);env.word(0x14,type?2:1);
    work.busy=true;
    Word result=0;if(!services.environment||!services.environment(services.user,env,result))return finish({Boundary::EnvironmentService,0});
    return finish({Boundary::None,result});
}
}
