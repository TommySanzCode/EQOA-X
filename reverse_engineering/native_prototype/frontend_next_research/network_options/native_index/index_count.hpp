#pragma once
#include <cstddef>
#include <cstdint>
#include <limits>

namespace eqoa_frontend { namespace network_index {
// NETCNF0x2344 count-only path, with0x2110/0x1b64/0x1b18 byte rules.
// The loader supplies its actual bytes plus an owned terminating NUL. Native
// ownership/numeric limits below are boundaries, never an original result0.
enum class Boundary { None, MissingBuffer, MissingTerminator, FieldLimit, NumericRange, CountRange };
struct Result { Boundary boundary=Boundary::None;std::int32_t count=0;std::size_t offset=0; };
constexpr std::size_t maximum_type_field=255;
inline bool decimal_space(std::uint8_t c){return c==' '||(c>='\t'&&c<='\r');}

inline Boundary decimal32(const std::uint8_t* bytes,std::size_t begin,std::size_t end,std::int32_t& value){
    while(begin<end&&decimal_space(bytes[begin]))++begin;
    bool negative=false;
    if(begin<end&&(bytes[begin]=='+'||bytes[begin]=='-'))negative=bytes[begin++]=='-';
    const std::uint32_t limit=negative?0x80000000u:0x7fffffffu;
    std::uint32_t magnitude=0;
    // Representable decimal prefix matches strtol(field,nullptr,10). No
    // digits (including an empty field) returns0; trailing bytes are ignored.
    while(begin<end&&bytes[begin]>='0'&&bytes[begin]<='9'){
        const std::uint32_t digit=bytes[begin++]-'0';
        if(magnitude>(limit-digit)/10u)return Boundary::NumericRange;
        magnitude=magnitude*10u+digit;
    }
    if(negative)value=magnitude==0x80000000u?std::numeric_limits<std::int32_t>::min():-static_cast<std::int32_t>(magnitude);
    else value=static_cast<std::int32_t>(magnitude);
    return Boundary::None;
}

inline Result count(const std::uint8_t* bytes,std::size_t owned_bytes,std::int32_t requested_type){
    if(!bytes||!owned_bytes)return {Boundary::MissingBuffer,0,0};
    std::size_t end=0;
    while(end<owned_bytes&&bytes[end])++end;
    if(end==owned_bytes)return {Boundary::MissingTerminator,0,end};
    Result result;
    for(std::size_t line=0;line<end;){
        std::size_t field_end=line;
        while(field_end<end&&bytes[field_end]!=','&&bytes[field_end]!='\n'&&bytes[field_end]!='\r')++field_end;
        if(field_end-line>maximum_type_field)return {Boundary::FieldLimit,result.count,line};
        std::int32_t type=0;
        const auto boundary=decimal32(bytes,line,field_end,type);
        if(boundary!=Boundary::None)return {boundary,result.count,line};
        if(type==requested_type){
            if(result.count==std::numeric_limits<std::int32_t>::max())return {Boundary::CountRange,result.count,line};
            ++result.count;
        }
        // A CR ends field extraction but does not advance the source line.
        // Only LF advances0x1b18, including empty lines between two LFs.
        while(line<end&&bytes[line]!='\n')++line;
        if(line<end)++line;
    }
    return result;
}
}}
