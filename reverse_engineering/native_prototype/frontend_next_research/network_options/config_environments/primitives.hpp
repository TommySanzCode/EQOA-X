#pragma once
// Isolated research helpers from original NETCNF. No file, identity or network IO.
#include <array>
#include <cstdint>
#include <string_view>

namespace eqoa_netcnf_research {
enum class Boundary { None, MissingTerminator, MissingDigit };
struct CanonicalResult { Boundary boundary=Boundary::None; int original_result=0; };

// Original0x15c4 overwrites only the completed canonical name, preserving tails.
inline CanonicalResult canonicalize(std::string_view device, std::array<std::uint8_t,256>& name) {
    std::size_t end=0;while(end<name.size()&&name[end])++end;
    if(end==name.size())return {Boundary::MissingTerminator,0};
    std::size_t first=0;while(first<end&&(name[first]<'0'||name[first]>'9'))++first;
    // Original has no NUL test in its first-digit scan. The owned-input guard
    // is an explicit native boundary, never a fabricated original return.
    if(first==end)return {Boundary::MissingDigit,0};
    std::size_t last=first;unsigned number=0;
    while(last<end&&name[last]>='0'&&name[last]<='9') {
        if(last-first==4)return {Boundary::None,-11};
        number=number*10+name[last++]-'0';
    }
    const unsigned maximum=device.substr(0,2)=="mc"?6:device.substr(0,3)=="pfs"?10:1000;
    if(number==0||number>maximum)return {Boundary::None,-11};
    std::array<std::uint8_t,4> digits{};
    for(std::size_t i=first;i<last;++i)digits[i-first]=name[i];
    constexpr char prefix[]="Combination";
    for(std::size_t i=0;i<sizeof(prefix)-1;++i)name[i]=static_cast<std::uint8_t>(prefix[i]);
    for(std::size_t i=0;i<last-first;++i)name[sizeof(prefix)-1+i]=digits[i];
    name[sizeof(prefix)-1+last-first]=0;
    return {};
}

inline std::array<std::uint8_t,24> identity_rotation_counts(const std::array<std::uint8_t,8>& id) {
    std::array<std::uint8_t,24> result{};
    for(unsigned i=0;i<8;++i) {
        result[3*i]=static_cast<std::uint8_t>((id[i]>>5)+1);
        result[3*i+1]=static_cast<std::uint8_t>(((id[i]>>2)&7)+1);
        result[3*i+2]=static_cast<std::uint8_t>((id[i]&3)+1);
    }
    return result;
}

// Counts0..8 cover the identity-derived domain plus the original zero branch.
inline std::uint32_t rotate_right(std::uint32_t value,unsigned count,unsigned width) {
    const std::uint32_t mask=width==8?0xffu:0xffffu;
    value&=mask;count%=width;
    return count?((value>>count)|(value<<(width-count)))&mask:value;
}
}
