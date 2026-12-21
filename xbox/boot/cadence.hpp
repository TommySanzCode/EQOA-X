#pragma once
#include <cstdint>
#include "flip.h"

// EQOA.PSS is 30000/1001 progressive frames/s with stereo PCM at 48000 Hz.
// Work to an absolute deadline. The old wait restarted after each completed
// flip, adding the buffer copy and another vblank to every picture.
namespace frontiers {
// This is a one-shot call on the movie player's own thread. The GPU has
// already received a complete copy before the CPU staging buffer is reused.
// Video interrupts only update the swap state. They never touch the decoder.
struct AfterCopy {
    void *object;
    void (*run)(void*);
    template<class F> void set(F &f) {
        object=&f;
        run=[](void *p){(*static_cast<F*>(p))();};
    }
    void perform() {
        const auto work=*this;
        *this={};
        if(work.run)work.run(work.object);
    }
};
extern AfterCopy movie_work;
struct Cadence {
    std::uint32_t epoch;
    int correction=0;
    int balance=0;
    static constexpr std::uint32_t due(std::uint32_t picture) {
        return (picture*1001u+15u)/30u;
    }
    unsigned position(std::uint32_t now) const {
        return std::uint32_t(now-epoch)+correction;
    }
    bool ready(std::uint32_t now, std::uint32_t picture) const {
        constexpr unsigned lead=15;
        return position(now)+lead>=due(picture);
    }
    // Present once per pair of refresh intervals on 60 Hz output. Small
    // variations in decoder cost must not become alternating 1/3 holds.
    // Only move by one refresh when the previous confirmed flip was over
    // 12 ms off the common media clock. Apply no such assumption on PAL50.
    unsigned hold(std::uint32_t shown_at, unsigned picture) const {
        const int error=int(position(shown_at))-int(due(picture));
        return error>12?1u:error< -12?3u:2u;
    }
    void track(std::uint32_t now,unsigned submitted,unsigned queued) {
        // Follow device consumption gently. SDL advances by 1024 samples at a
        // time, so do not use an individual block boundary to schedule a flip.
        // The cursor includes the DMA lead. The next-picture deadline is also
        // one picture ahead of the timestamp of the current image.
        if(!queued || submitted<queued || now-epoch<250u)return;
        int error=int((submitted-queued)/48)-int(position(now));
        if(error>200 || error< -200)return;
        balance+=error;
        if(balance>=64){++correction;balance-=64;}
        else if(balance<=-64){--correction;balance+=64;}
    }
};
}

// Read-only to the external test harness. Retain the last movie measurements
// through the switch to the title so a capture needn't pause the guest.
extern "C" {
    extern volatile std::uint32_t frontiers_startup[32];
    extern volatile std::uint32_t frontiers_buffers[12];
    extern volatile std::uint32_t frontiers_fields[8];
    extern volatile std::uint32_t frontiers_deadlines[8];
}
namespace frontiers {
std::uint32_t count_blanks();
bool output_60hz();
enum Metric {
    Magic, Tick, Phase, Cycle, Copy, Wait, AudioQueued, AudioSubmitted, Dma,
    AudioLate, Render, Mix, MovieEpoch, MovieElapsed, MovieFrames, MovieDecode,
    MovieStage, MoviePresent, MovieQueued, MovieAudio, MovieEmpty, MoviePeak,
    MovieOverdue, MovieEnd, MovieAudioStart, MovieMaxDecode, MovieMaxStage,
    MovieMaxPresent, MovieMaxDelay, MovieCopy, MovieWait, ClockCorrection
};
inline void buffer(std::uint32_t address) {
    auto b=frontiers_buffers;
    const unsigned slot=(b[1]%3)*2+2;
    b[slot]=0;
    b[slot+1]=b[0];
    b[slot]=address;
    ++b[1];
}
inline void high(Metric key, unsigned value) {
    if(value>frontiers_startup[key])frontiers_startup[key]=value;
}
inline void displayed(std::uint32_t blank) {
    // Count complete scanout intervals between visible movie frames.
    // Bucket 4 includes all holds of at least four refresh intervals.
    if(!frontiers_buffers[0])return;
    auto s=frontiers_fields;
    if(s[0]){
        unsigned elapsed=blank-s[1];
        if(elapsed>s[2])s[2]=elapsed;
        ++s[3+(elapsed<4?elapsed:4)];
    }
    s[1]=blank;
    ++s[0];
}
}
