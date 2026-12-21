#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace eqoa_frontend { namespace network_scan {
constexpr std::size_t list_bytes=0x440, header_bytes=0x30, descriptor_bytes=0x68;
constexpr std::size_t row_bytes=0x26c, memory_card_slots=6;
struct Snapshot { int original_result=0; std::array<std::uint8_t,list_bytes> bytes{}; };
struct State {
    std::uint32_t selected=0,count=0;
    std::array<std::array<std::uint8_t,row_bytes>,memory_card_slots> rows{};
};
enum class Boundary { None,MissingService,NoCompletedReply,UnsupportedSlotCount,UnterminatedRecord };
struct Result { Boundary boundary=Boundary::None;int original_result=0; };
// A true return must mean an actually completed synchronous source-format
// query. There is deliberately no native implementation or built-in profile.
using GetCompletedList=bool(*)(const char* source_device,Snapshot&,void*);
inline std::uint32_t word(const std::uint8_t* p){
    return std::uint32_t(p[0])|(std::uint32_t(p[1])<<8)|(std::uint32_t(p[2])<<16)|(std::uint32_t(p[3])<<24);
}
inline void put_word(std::uint8_t*p,std::uint32_t v){for(unsigned i=0;i<4;++i)p[i]=std::uint8_t(v>>(i*8));}
inline std::size_t field_length(const std::uint8_t* p){
    std::size_t n=0;while(n<32&&p[n])++n;return n;
}
inline Result scan(State&s,GetCompletedList query,void*context=nullptr){
    // SETUP 0x4155d8/0x4155e0 reset these fields BEFORE the external query.
    s.selected=0;s.count=0;
    if(!query)return {Boundary::MissingService,0};
    Snapshot input;
    if(!query("mc0:",input,context))return {Boundary::NoCompletedReply,0};
    if(input.original_result<=0)return {Boundary::None,input.original_result};
    const auto count=word(input.bytes.data());
    // Source signed count<=0 skips its loop and returns -1. >6 cannot be
    // authored by this mc0: service and exceeds the original six-row object.
    if(count==0||(count&0x80000000u))return {Boundary::None,-1};
    if(count>memory_card_slots)return {Boundary::UnsupportedSlotCount,0};
    const auto default_number=word(input.bytes.data()+4);
    // Validate only enabled records. Rejection is a native scope boundary,
    // never an original NETCNF error code or a fabricated successful scan.
    for(std::uint32_t i=0;i<count;++i){
        const auto*p=input.bytes.data()+header_bytes+i*descriptor_bytes;
        if(word(p)&&(field_length(p+8)==32||field_length(p+0x28)==32||field_length(p+0x48)==32))
            return {Boundary::UnterminatedRecord,0};
    }
    for(std::uint32_t i=0;i<count;++i){
        const auto*p=input.bytes.data()+header_bytes+i*descriptor_bytes;
        if(!word(p))continue;
        // GetDefault/GetCombination compare actual source-record identity.
        // A default of zero or beyond count never identifies an accepted row.
        if(default_number==i+1)s.selected=s.count;
        auto&row=s.rows[s.count];
        std::memcpy(row.data()+0x204,p,descriptor_bytes);
        const auto n=field_length(p+8);
        const auto last=p[n+7]; // Source also reads byte+7 for an empty name.
        const int signed_byte=last<128?int(last):int(last)-256;
        put_word(row.data(),std::uint32_t(signed_byte-0x30));
        std::memcpy(row.data()+4,p+0x28,field_length(p+0x28)+1);
        std::memcpy(row.data()+0x104,p+0x48,field_length(p+0x48)+1);
        ++s.count;
    }
    return {Boundary::None,s.count?1:-1};
}
}}
