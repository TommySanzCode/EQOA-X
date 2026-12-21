#pragma once
#include <cstddef>
#include <cstdint>

namespace eqoa_frontend { namespace battle_stream {
constexpr std::size_t channel_half_bytes=0x10000;
constexpr std::size_t stereo_chunk_bytes=0x20000;
constexpr std::size_t spu_ring_bytes=0x40000;

// SNDDRV0xc90/0xe34: source chunk holds left then right; SPU memory holds
// two left halves followed by two right halves. Source flag writes alter the
// private IOP staging buffer, never the file. These are transport loop flags.
struct Transfer {
    unsigned channel=0;
    std::size_t source_offset=0,ring_offset=0,bytes=0;
};
struct State {unsigned half=0,phase=0;};
enum class Poll {Waiting,SubmitRight,Ready,InvalidState};

inline Transfer channel_transfer(unsigned half,unsigned channel){
    return {channel,channel*channel_half_bytes,
            channel*stereo_chunk_bytes+half*channel_half_bytes,channel_half_bytes};
}

// Caller must ensure any preceding right transfer has completed before begin.
// The returned descriptor is a request, not an acknowledged DMA completion.
// Platform submit must retain the original retry-on-busy behavior separately.
inline bool begin(State& state,unsigned half,std::uint8_t* chunk,std::size_t bytes,Transfer& left){
    if(half>1||!chunk||bytes!=stereo_chunk_bytes)return false;
    if(half==0){
        chunk[1]=6;chunk[0x11]=2;chunk[0x10001]=6;chunk[0x10011]=2;
    }else{
        chunk[0xfff1]=3;chunk[0x1fff1]=3;
    }
    state.half=half;state.phase=1;left=channel_transfer(half,0);return true;
}

// Pass the actual completion result of the channel1 DMA API. Only1 counts.
// Left completion schedules the right transfer and still returns not-ready.
// Phase2 stays2 after completion, exactly as the original helper.
inline Poll poll(State& state,int completion,Transfer& right){
    if(state.half>1||state.phase>2)return Poll::InvalidState;
    if(state.phase==0)return Poll::Ready;
    if(completion!=1)return Poll::Waiting;
    if(state.phase==2)return Poll::Ready;
    state.phase=2;right=channel_transfer(state.half,1);return Poll::SubmitRight;
}
}}
