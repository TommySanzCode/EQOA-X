#pragma once
#include <cstdint>
#include <cstring>
namespace eqoa_runtime_xbox { namespace checkpoint_record {
constexpr unsigned slot_bytes=4096,header_bytes=16,capacity=slot_bytes-header_bytes;
inline void put(unsigned char*p,std::uint32_t v){for(unsigned i=0;i<4;++i)p[i]=static_cast<unsigned char>(v>>(i*8));}
inline std::uint32_t get(const unsigned char*p){std::uint32_t v=0;for(unsigned i=0;i<4;++i)v|=std::uint32_t(p[i])<<(i*8);return v;}
inline std::uint32_t checksum(const unsigned char*p,unsigned n){std::uint32_t h=2166136261u;for(unsigned i=0;i<n;++i)h=(h^p[i])*16777619u;return h;}
inline bool encode(unsigned char*out,std::uint32_t sequence,const char*text,unsigned n){
    if(!out||!text||!sequence||n>capacity)return false;
    std::memset(out,0,slot_bytes);put(out,0x31535145u);put(out+4,sequence);put(out+8,n);
    std::memcpy(out+header_bytes,text,n);
    // Cover sequence/length as well as payload so torn headers cannot win.
    put(out+12,checksum(out+4,8)^checksum(out+header_bytes,n));return true;
}
inline bool valid(const unsigned char*p,unsigned available){
    if(!p||available<slot_bytes||get(p)!=0x31535145u||!get(p+4)||get(p+8)>capacity)return false;
    return get(p+12)==(checksum(p+4,8)^checksum(p+header_bytes,get(p+8)));
}
}}
