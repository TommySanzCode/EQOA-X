#include "pss_packet.hpp"
#include <cstring>
namespace eqoa_movie {
namespace {
bool timestamp(const std::uint8_t* p,unsigned prefix,std::uint64_t& out){
    if((p[0]>>4)!=prefix || !(p[0]&1) || !(p[2]&1) || !(p[4]&1))return false;
    out=(std::uint64_t((p[0]>>1)&7)<<30)|(std::uint64_t(p[1])<<22)|
        (std::uint64_t(p[2]>>1)<<15)|(std::uint64_t(p[3])<<7)|(p[4]>>1);
    return true;
}
std::uint32_t le32(const std::uint8_t* p){return p[0]|(std::uint32_t(p[1])<<8)|(std::uint32_t(p[2])<<16)|(std::uint32_t(p[3])<<24);}
}
Parse parse_packet(const std::uint8_t* p,std::size_t size,Packet& output){
    if(!p)return size?Parse::Invalid:Parse::NeedMore;
    if(size<4)return Parse::NeedMore;
    if(p[0]||p[1]||p[2]!=1)return Parse::Invalid;
    Packet v;v.stream=p[3];
    if(v.stream==0xb9){v.bytes=4;output=v;return Parse::Ready;}
    if(v.stream==0xba){
        if(size<14)return Parse::NeedMore;
        if((p[4]&0xc0)!=0x40)return Parse::Unsupported;
        v.bytes=14+(p[13]&7);
        if(size<v.bytes)return Parse::NeedMore;
        output=v;return Parse::Ready;
    }
    if(size<6)return Parse::NeedMore;
    const auto length=(unsigned(p[4])<<8)|p[5];
    if(!length)return Parse::Unsupported;
    v.bytes=6+length;
    if(size<v.bytes)return Parse::NeedMore;
    if(v.stream==0xbb||v.stream==0xbe){output=v;return Parse::Ready;}
    if(v.stream!=0xe0&&v.stream!=0xbd)return Parse::Unsupported;
    if(v.bytes<9 || (p[6]&0xc0)!=0x80)return Parse::Invalid;
    v.payload_offset=9+p[8];
    if(v.payload_offset>v.bytes)return Parse::Invalid;
    const unsigned timing=p[7]>>6;
    if(timing==1)return Parse::Invalid;
    if(timing==2||timing==3){
        if(p[8]<(timing==3?10:5)||!timestamp(p+9,timing==3?3:2,v.pts90k))return Parse::Invalid;
        v.has_pts=true;
    }
    if(timing==3){if(!timestamp(p+14,1,v.dts90k))return Parse::Invalid;v.has_dts=true;}
    if(v.stream==0xbd){
        if(v.bytes-v.payload_offset<4)return Parse::Invalid;
        const std::uint8_t subheader[4]={0xff,0xa0,0,0};
        if(std::memcmp(p+v.payload_offset,subheader,4))return Parse::Unsupported;
        // SUPPORT0x8dcd48 subtracts four before audioDecBeginPut/EndPut.
        v.payload_offset+=4;
    }
    v.payload_bytes=v.bytes-v.payload_offset;output=v;return Parse::Ready;
}
Parse parse_audio_header(const std::uint8_t* p,std::size_t bytes,AudioHeader& output){
    if(!p)return bytes?Parse::Invalid:Parse::NeedMore;
    if(bytes<40)return Parse::NeedMore;
    if(std::memcmp(p,"SShd",4)||std::memcmp(p+32,"SSbd",4))return Parse::Invalid;
    if(le32(p+4)!=24||le32(p+8)!=1)return Parse::Unsupported;
    AudioHeader h{le32(p+12),le32(p+16),le32(p+20),le32(p+36),le32(p+24),le32(p+28)};
    if(h.sample_rate!=48000||h.channels!=2||h.interleave_bytes!=512)return Parse::Unsupported;
    if(h.data_bytes%1024)return Parse::Invalid;
    output=h;return Parse::Ready;
}
bool reorder_pcm_block(const std::uint8_t* p,std::size_t bytes,std::uint8_t* out,std::size_t capacity){
    if(!p||!out||bytes!=1024||capacity<1024)return false;
    // Caller supplies distinct input/output blocks, allowing streaming reuse.
    for(unsigned i=0;i<256;++i){out[4*i]=p[2*i];out[4*i+1]=p[2*i+1];out[4*i+2]=p[512+2*i];out[4*i+3]=p[513+2*i];}
    return true;
}
}
