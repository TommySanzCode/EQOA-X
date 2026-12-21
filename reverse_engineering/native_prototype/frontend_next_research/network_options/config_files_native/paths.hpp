#pragma once
#include "../config_value_storage_native/storage.hpp"
namespace eqoa_netcnf_files {
using Word=std::uint32_t;
using Environment=eqoa_netcnf_parser::Environment;
using Arena=eqoa_netcnf_parser::Arena;
using Boundary=eqoa_netcnf_parser::Boundary;
using Result=eqoa_netcnf_parser::Result;
struct Text {const std::uint8_t* data=nullptr;std::size_t capacity=0;Word address=0;};
struct Destination {std::uint8_t* data=nullptr;std::size_t capacity=0;Word address=0;};
inline bool text_size(Text text,std::size_t& size){
    size=0;if(!text.data||!text.address||text.capacity>0xffffffffu||text.address>0xffffffffu-text.capacity)return false;
    while(size<text.capacity&&text.data[size])++size;
    return size<text.capacity;
}
// Original NETCNF 8f00: preserve the device prefix or final directory delimiter.
// No slash normalization or separator insertion is performed by this function.
inline Result compose_path(Text base,Text path,Destination output){
    if(!path.address)return {};
    std::size_t path_length;if(!text_size(path,path_length))return {Boundary::MissingTerminator,0};
    if(!path_length)return {};
    for(std::size_t i=0;i<path_length;++i)if(path.data[i]==':')return {Boundary::None,path.address};
    if(!base.address)return {Boundary::None,path.address};
    std::size_t base_length;if(!text_size(base,base_length))return {Boundary::MissingTerminator,0};
    if(!base_length)return {Boundary::None,path.address};
    std::size_t last=base_length-1;
    if(path.data[0]=='/'||path.data[0]=='\\'){
        while(last&&base.data[last]!=':')--last;
    }else{
        while(last&&base.data[last]!=':'&&base.data[last]!='/'&&base.data[last]!='\\')--last;
    }
    const auto delimiter=base.data[last];
    const std::size_t prefix=last+((delimiter==':'||delimiter=='/'||delimiter=='\\')?1:0);
    const std::size_t total=prefix+path_length+1;
    if(!output.data||!output.address||output.capacity>0xffffffffu||output.address>0xffffffffu-output.capacity||total>output.capacity)return {Boundary::InputRange,0};
    if(eqoa_netcnf_storage::overlap(output.address,total,base.address,base_length+1)||eqoa_netcnf_storage::overlap(output.address,total,path.address,path_length+1))return {Boundary::InputRange,0};
    std::memcpy(output.data,base.data,prefix);std::memcpy(output.data+prefix,path.data,path_length+1);
    return {Boundary::None,output.address};
}
struct Lookup {
    void* user=nullptr;
    // Extra caller-owned strings (for example globals or an index buffer).
    // The returned span stays valid until the synchronous reader finishes.
    bool(*borrow)(void*,Word,Text&)=nullptr;
};
inline bool lookup(Environment& env,Arena arena,Word address,const Lookup& extra,Text& text){
    if(!address){text={};return true;}
    const auto own=eqoa_netcnf_storage::resolve(env,arena,address);
    if(own.bytes){text={own.bytes,own.capacity,address};return true;}
    if(!extra.borrow||!extra.borrow(extra.user,address,text)||text.address!=address)return false;
    return true;
}
// Original 63e4: a composed name is copied out of the shared line into arena
// ownership; unchanged names remain borrowed. Allocation failure returns zero.
inline Result resolve_path(Environment& env,Arena arena,Word address,const Lookup& extra={}){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    Text base,path;
    if(!lookup(env,arena,env.word(0),extra,base)||!lookup(env,arena,address,extra,path))return {Boundary::InputRange,0};
    const auto result=compose_path(base,path,{env.bytes+0x40,1024,env.address+0x40});
    if(result.boundary!=Boundary::None||result.value!=env.address+0x40)return result;
    return eqoa_netcnf_storage::duplicate(env,arena,result.value);
}
}
