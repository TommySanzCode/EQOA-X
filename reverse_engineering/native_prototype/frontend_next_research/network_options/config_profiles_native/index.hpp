#pragma once
#include "../config_files_native/paths.hpp"
#include "../config_files_native/readers.hpp"
#include "../native_index/index_count.hpp"
namespace eqoa_netcnf_profiles {
using Word=std::uint32_t;using Text=eqoa_netcnf_files::Text;using Destination=eqoa_netcnf_files::Destination;
enum class Boundary:Word {None,Storage,MissingTerminator,NumericRange,Reader};
struct Result{Boundary boundary=Boundary::None;Word value=0;};
// Original 19ac overwrites only mc/pfs suffixes after the first colon.
inline Result normalize_index_path(Destination path){
    std::size_t size;if(!eqoa_netcnf_files::text_size({path.data,path.capacity,path.address},size))return {Boundary::MissingTerminator,0};
    if(!size)return {Boundary::None,0xfffffff7u};
    std::size_t colon=0;while(colon<size&&path.data[colon]!=':')++colon;
    if(colon==size)return {Boundary::None,0xfffffff7u};
    const char* suffix=nullptr;
    if(size>=2&&std::memcmp(path.data,"mc",2)==0)suffix="/BWNETCNF/BWNETCNF";
    else if(size>=3&&std::memcmp(path.data,"pfs",3)==0)suffix="/etc/network/net.db";
    if(!suffix)return {};
    const auto bytes=std::strlen(suffix)+1;if(colon+1+bytes>path.capacity)return {Boundary::Storage,0};
    path.data[colon+1]=0;std::memcpy(path.data+colon+1,suffix,bytes);return {};
}
// Original 1b64: CR ends a copied field; LF/comma/NUL end field traversal.
// Negative ordinals take field zero. Unsupported capacity/aliasing are native.
inline Result field(Text line,std::int32_t ordinal,Destination output){
    std::size_t end;if(!eqoa_netcnf_files::text_size(line,end))return {Boundary::MissingTerminator,0};
    std::size_t at=0;
    while(ordinal>0){
        while(at<end&&line.data[at]!=','&&line.data[at]!='\n')++at;
        if(at==end||line.data[at]!=',')return {Boundary::None,0xffffffffu};
        ++at;--ordinal;
    }
    std::size_t last=at;while(last<end&&line.data[last]!=','&&line.data[last]!='\n'&&line.data[last]!='\r')++last;
    const auto count=last-at+1;
    if(!output.data||!output.address||output.capacity>0xffffffffu||output.address>0xffffffffu-output.capacity||count>output.capacity)return {Boundary::Storage,0};
    if(eqoa_netcnf_storage::overlap(output.address,count,line.address,end+1))return {Boundary::Storage,0};
    std::memcpy(output.data,line.data+at,last-at);output.data[last-at]=0;return {};
}
inline Result next_line(Text line){
    if(!line.data||!line.address||line.capacity>0xffffffffu||line.address>0xffffffffu-line.capacity)return {Boundary::Storage,0};
    std::size_t at=0;while(at<line.capacity&&line.data[at]&&line.data[at]!='\n')++at;
    if(at==line.capacity)return {Boundary::MissingTerminator,0};
    return {Boundary::None,line.address+static_cast<Word>(at)+(line.data[at]=='\n'?1u:0u)};
}
// Original 2110 stores field zero in its caller's shared scratch before strtol.
inline Result matches_type(Text line,std::int32_t requested,Destination scratch){
    auto result=field(line,0,scratch);if(result.boundary!=Boundary::None||result.value)return result;
    const auto size=std::strlen(reinterpret_cast<const char*>(scratch.data));std::int32_t value=0;
    const auto boundary=eqoa_frontend::network_index::decimal32(scratch.data,0,size,value);
    if(boundary!=eqoa_frontend::network_index::Boundary::None)return {Boundary::NumericRange,0};
    return {Boundary::None,value==requested?1u:0u};
}
// Original 2170: only an ordinary absent/open -3 maps to completed zero.
// Reader ownership/native failures remain separate from the original result.
struct LoadedIndex {Result result{};eqoa_netcnf_files::ReaderResult reader{};};
inline LoadedIndex load_index(Word path,const eqoa_netcnf_files::FileServices& services,eqoa_netcnf_files::ReaderWork& work){
    if(!path)return {{Boundary::None,0xfffffff7u},{}};
    const auto r=eqoa_netcnf_files::read_file(path,false,services,work);
    if(r.boundary!=eqoa_netcnf_files::ReaderBoundary::None)return {{Boundary::Reader,0},r};
    return {{Boundary::None,r.value==0xfffffffdu?0u:r.value},r};
}
}
