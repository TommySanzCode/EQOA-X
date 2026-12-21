#pragma once
#include "stream_ring.hpp"
#include <cstddef>
#include <cstdint>

namespace eqoa_frontend { namespace battle_stream {
// Dedicated original core1 voices22/23. Value-owned SPU memory and voice state
// permit speculative render into a copy; no file handles or mutable pointers.
// PCM model derives from the pinned PCSX2 SPU2 reference (GPL3-or-later), not a
// captured hardware waveform. Render returns contributions BEFORE core1 clip
// and master gain, for composition with the original UI/XM voice mix.
struct Voice {
    bool key_on=false,key_off=false,decoded=false;
    unsigned phase=0,next_word=1,loop_word=0,fraction=0,read=0,write=0;
    std::int32_t envelope=0,fifo[32]{};
    struct History {std::int32_t recent=0,older=0;} history;
    std::int16_t decoded28[28]{};
};
class Player {
public:
    bool transfer(const std::uint8_t* staged_chunk,std::size_t bytes,const Transfer& request);
    bool set_volume(unsigned value); // Source command15 domain0..0x3fff.
    bool set_pitch(unsigned value); // Read retry writes0; success/initial play0xEB3.
    void key_on();
    void key_off();
    void sample(std::int32_t& core1_left,std::int32_t& core1_right);
    unsigned next_byte(unsigned channel)const; // Local NAX relative to channel's ring.
    bool active()const;
    bool faulted()const{return fault_;}
    const Voice& voice(unsigned channel)const{return voices_[channel<2?channel:0];}
    const std::uint8_t* ring()const{return ring_;}
private:
    std::uint8_t ring_[spu_ring_bytes]{};
    Voice voices_[2]{};
    unsigned volume_=0x3fff;
    unsigned pitch_=0xeb3;
    bool fault_=false;
    std::int32_t voice_sample(unsigned channel);
};
}}
