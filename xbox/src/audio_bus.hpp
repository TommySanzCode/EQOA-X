#pragma once
#include <cstdint>
#include <cstddef>

namespace frontiers {
// Xbox output adapter. The driver pan setting only affects individual
// voices. A stereo BGM stream can still enter the final two-channel mix.
// Give both physical outputs the same level in the player's Mono mode.
inline void output_channels(std::int16_t* pcm,std::size_t frames,bool stereo) {
    if(stereo)return;
    for(std::size_t i=0;i<frames;++i){
        const int sum=int(pcm[2*i])+int(pcm[2*i+1]);
        pcm[2*i]=pcm[2*i+1]=static_cast<std::int16_t>(sum/2);
    }
}
}
