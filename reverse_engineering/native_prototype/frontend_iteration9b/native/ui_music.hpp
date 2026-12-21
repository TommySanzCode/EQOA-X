#pragma once
#include <cstdint>
namespace eqoa_frontend { namespace ui_audio {
struct Resource;
const Resource* music_resource(unsigned instrument);
struct MusicChange {bool write,restart;unsigned instrument;uint16_t pitch,left,right;};
struct MusicChannel {unsigned instrument;int note,period,volume,pan,fade;bool gate,previous_gate;};
// Only the actual source splash_screen event vocabulary is accepted by packing.
// Original 100Hz IOP wake accumulation; caller owns its initial timer phase.
struct Music {
    bool active;uint32_t timer_accumulator,tick_index,order;int row;
    unsigned volume,pan,pitch;uint64_t ticks,loops;MusicChannel channels[9];
    bool established[9]; // Separate playback descriptors survive tracker reset.
    void start(unsigned gain,unsigned pan_value); // Fixed original title pitch4096.
    void stop(){active=false;}
    void reset_song();
    bool timer(MusicChange changes[9]);
    void tick(MusicChange changes[9]);
};
}}
