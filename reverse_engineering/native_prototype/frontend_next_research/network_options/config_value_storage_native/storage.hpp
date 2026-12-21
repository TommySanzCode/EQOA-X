#pragma once
#include "../config_strings_native/strings.hpp"
namespace eqoa_netcnf_storage {
using eqoa_netcnf_parser::Environment;using eqoa_netcnf_parser::Arena;
using eqoa_netcnf_parser::Boundary;using eqoa_netcnf_parser::Result;
struct View{std::uint8_t* bytes=nullptr;std::size_t capacity=0;};
inline View resolve(Environment& env,Arena arena,std::uint32_t address){
    if(env.valid()&&address>=env.address&&address-env.address<0x870)return {env.bytes+(address-env.address),0x870-(address-env.address)};
    if(arena.bytes&&arena.capacity<=0xffffffffu&&arena.address<=0xffffffffu-arena.capacity&&address>=arena.address&&std::uint64_t(address-arena.address)<arena.capacity)
        return {arena.bytes+(address-arena.address),arena.capacity-(address-arena.address)};
    return {};
}
inline bool length(View view,std::size_t& size){size=0;if(!view.bytes)return false;while(size<view.capacity&&view.bytes[size])++size;return size<view.capacity;}
inline std::uint32_t word(View view,unsigned offset=0){std::uint32_t value;std::memcpy(&value,view.bytes+offset,4);return value;}
inline void word(View view,unsigned offset,std::uint32_t value){std::memcpy(view.bytes+offset,&value,4);}
inline bool overlap(std::uint32_t a,std::size_t na,std::uint32_t b,std::size_t nb){return std::uint64_t(a)<std::uint64_t(b)+nb&&std::uint64_t(b)<std::uint64_t(a)+na;}
// NETCNF 4a58: strlen + original zeroed arena allocation + strcpy.
inline Result duplicate(Environment& env,Arena arena,std::uint32_t address){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    const auto input=resolve(env,arena,address);std::size_t size;
    if(!length(input,size)||size>=1024)return {Boundary::MissingTerminator,0};
    if(overlap(address,size+1,env.word(0xc),size+1))return {Boundary::InputRange,0};
    const auto allocated=eqoa_netcnf_parser::allocate(env,arena,static_cast<unsigned>(size)+1,0);
    if(allocated.boundary!=Boundary::None||!allocated.value)return allocated;
    std::memcpy(resolve(env,arena,allocated.value).bytes,input.bytes,size+1);return allocated;
}
// NETCNF 4abc: decode into shared scratch, then transfer into arena ownership.
inline Result decoded_duplicate(Environment& env,Arena arena,std::uint32_t address,const eqoa_netcnf_strings::Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    const auto input=resolve(env,arena,address);if(!input.bytes)return {Boundary::InputRange,0};
    // Original tokens are in the line or a previously allocated string; scratch
    // cannot simultaneously be its own source for a quoted conversion.
    std::size_t size;if(!length(input,size)||size>=1024)return {Boundary::MissingTerminator,0};
    if(input.bytes[0]=='"'&&overlap(address,size+1,env.address+0x440,1024))return {Boundary::InputRange,0};
    const auto converted=eqoa_netcnf_strings::quoted(env,input.bytes,input.capacity<1024?input.capacity:1024,address,services);
    if(converted.boundary!=Boundary::None||!converted.value)return converted;
    return duplicate(env,arena,converted.value);
}
// NETCNF 5364: preserve an unknown statement in the original doubly linked list.
inline Result unknown_statement(Environment& env,Arena arena,std::uint32_t queue_address){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    const auto queue=resolve(env,arena,queue_address);if(queue.capacity<8)return {Boundary::InputRange,0};
    const auto count=static_cast<std::int32_t>(env.word(0x840));if(count>10)return {Boundary::InputRange,0};
    const auto tail_address=word(queue,4);const auto tail=resolve(env,arena,tail_address);
    if(tail_address&&tail.capacity<8)return {Boundary::InputRange,0};
    std::uint32_t total=8;
    for(int i=0;i<count;++i){std::size_t size;if(!length(resolve(env,arena,env.word(0x844+4*i)),size)||size>=1024)return {Boundary::MissingTerminator,0};total+=static_cast<unsigned>(size)+3;}
    const auto begin=(env.word(0xc)+3)&~3u;
    if(overlap(queue_address,8,begin,total)||(tail_address&&overlap(tail_address,8,begin,total)))return {Boundary::InputRange,0};
    for(int i=0;i<count;++i){const auto address=env.word(0x844+4*i);std::size_t size;length(resolve(env,arena,address),size);if(overlap(address,size+1,begin,total))return {Boundary::InputRange,0};}
    const auto allocated=eqoa_netcnf_parser::allocate(env,arena,total,2);
    if(allocated.boundary!=Boundary::None)return allocated;
    if(!allocated.value)return {Boundary::None,0xffffffffu};
    const auto record=resolve(env,arena,allocated.value);std::size_t at=8;
    for(int i=0;i<count;++i){const auto token=resolve(env,arena,env.word(0x844+4*i));std::size_t size;length(token,size);std::memcpy(record.bytes+at,token.bytes,size);record.bytes[at+size]=i<count-1?' ':0;at+=size+1;}
    word(record,4,tail_address);
    if(tail_address)word(tail,0,allocated.value);else word(queue,0,allocated.value);
    word(record,0,0);word(queue,4,allocated.value);return {};
}
}
