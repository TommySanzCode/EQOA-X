// Hardware-model portions adapted from PCSX2 SPU2 reference, GPL-3.0-or-later.
// SPDX-FileCopyrightText: 2002-2026 PCSX2 Dev Team
#include "stream_voice.hpp"
#include "../../frontend_iteration6/native/ui_audio_gaussian.hpp"
#include <cstring>

namespace eqoa_frontend { namespace battle_stream {
namespace {
std::int32_t asr(std::int64_t x,unsigned n){return x>=0?std::int32_t(x>>n):-std::int32_t(((-x)+((std::int64_t(1)<<n)-1))>>n);}
std::int32_t gain(std::int32_t x,std::int32_t g){return asr(std::int64_t(x)*g,15);}
bool decode(const std::uint8_t*b,Voice::History&h,std::int16_t*out){
    if((b[0]>>4)>4||h.recent<-32768||h.recent>32767||h.older<-32768||h.older>32767)return false;
    static const int coefficient[5][2]={{0,0},{60,0},{115,-52},{98,-55},{122,-60}};
    const int*c=coefficient[b[0]>>4];const unsigned shift=b[0]&15;
    for(unsigned i=0;i<28;++i){
        int n=(b[2+i/2]>>((i&1)*4))&15;if(n>=8)n-=16;
        std::int32_t value=asr(std::int64_t(n)*4096,shift)+asr(std::int64_t(c[0])*h.recent+std::int64_t(c[1])*h.older+32,6);
        if(value<-32768)value=-32768;else if(value>32767)value=32767;
        out[i]=std::int16_t(value);h.older=h.recent;h.recent=value;
    }
    return true;
}
void envelope_tick(Voice&v){
    if(v.phase==1){v.envelope+=14336;if(v.envelope>=32767){v.envelope=32767;v.phase=2;}}
    else if(v.phase==2){v.envelope+=asr(std::int64_t(-16384)*v.envelope,15);if(v.envelope<=2048)v.phase=3;}
    else if(v.phase==3){v.envelope+=14336;if(v.envelope>32767)v.envelope=32767;}
    else if(v.phase==4){v.envelope-=16384;if(v.envelope<=0){v.envelope=0;v.phase=0;}}
}
}
bool Player::transfer(const std::uint8_t* data,std::size_t bytes,const Transfer&r){
    if(!data||bytes!=stereo_chunk_bytes||r.channel>1||r.bytes!=channel_half_bytes||
       r.source_offset!=r.channel*channel_half_bytes)return false;
    const auto base=r.channel*stereo_chunk_bytes;
    if(r.ring_offset!=base&&r.ring_offset!=base+channel_half_bytes)return false;
    std::memcpy(ring_+r.ring_offset,data+r.source_offset,r.bytes);return true;
}
bool Player::set_volume(unsigned v){if(v>0x3fff)return false;volume_=v;return true;}
bool Player::set_pitch(unsigned v){if(v!=0&&v!=0xeb3)return false;pitch_=v;return true;}
void Player::key_on(){for(auto&v:voices_)v.key_on=true;}
void Player::key_off(){for(auto&v:voices_)v.key_off=true;}
unsigned Player::next_byte(unsigned channel)const{return channel<2?voices_[channel].next_word*2:0;}
bool Player::active()const{for(const auto&v:voices_)if(v.phase||v.key_on)return true;return false;}
std::int32_t Player::voice_sample(unsigned channel){
    Voice&v=voices_[channel];
    if(v.key_off){if(v.phase)v.phase=4;v.key_off=false;}
    if(v.key_on){v=Voice{};v.phase=1;}
    if(!v.phase||fault_)return 0;
    const unsigned block_word=v.next_word&~7u;
    if(block_word>=stereo_chunk_bytes/2||(v.next_word&7u)==0){fault_=true;return 0;}
    const auto*block=ring_+channel*stereo_chunk_bytes+block_word*2;
    // Reference UpdateBlockHeader runs every sample, even with a full FIFO.
    const unsigned flags=block[1];if(flags&4)v.loop_word=block_word;
    if(std::int32_t(v.write-v.read)<=12){
        if(!v.decoded){
            if(!decode(block,v.history,v.decoded28)){fault_=true;return 0;}
            v.decoded=true;
        }
        const unsigned sample_index=((v.next_word&7u)-1u)*4;
        for(unsigned i=0;i<4;++i)v.fifo[(v.write+i)&31]=v.decoded28[sample_index+i];
        v.write+=4;++v.next_word;
        if(!(v.next_word&7u)){
            if(flags&1){v.next_word=v.loop_word;if(!(flags&2)){v.phase=0;v.envelope=0;}}
            ++v.next_word;v.decoded=false;
        }
    }
    std::int32_t value=0;
    if(v.phase){
        const unsigned fraction=(v.fraction&0xff0)>>4;
        for(unsigned i=0;i<4;++i)value+=gain(v.fifo[(v.read+i)&31],ui_audio::gaussian[fraction][i]);
        envelope_tick(v);value=gain(value,v.envelope);
    }
    v.fraction+=pitch_;v.read+=v.fraction>>12;v.fraction&=4095;
    return gain(value,std::int32_t(volume_)*2);
}
void Player::sample(std::int32_t&left,std::int32_t&right){left=voice_sample(0);right=voice_sample(1);}
}}
