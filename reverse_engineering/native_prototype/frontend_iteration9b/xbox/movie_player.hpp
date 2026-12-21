#pragma once
#include "../native/movie_stream.hpp"
#include <cstdint>
namespace eqoa_runtime_xbox {
enum MovieSkip : std::uint32_t {MovieEscape=1,MovieStart=2,MovieCross=4};
enum class MovieQueue {Accepted,Full,Failed};
struct MovieAudioStatus {bool open,paused;unsigned queued,capacity;};
struct MovieSource {
    eqoa_movie::StreamResult(*step)(void*,unsigned);
    const eqoa_movie::YuvFrame&(*frame)(void*);
    bool(*consume_frame)(void*);
    unsigned(*audio_peek)(void*,const std::int16_t*&);
    bool(*audio_consume)(void*,unsigned);
    void(*close)(void*);
    void* context;
    // May read compressed packets ahead without changing the held decoded frame.
    // EOF here is not playback completion; step() must drain queued pictures.
    eqoa_movie::StreamResult(*read_ahead)(void*,unsigned)=nullptr;
};
template<class Stream> MovieSource movie_source(Stream& s){
    return {[](void*p,unsigned n){return static_cast<Stream*>(p)->step(n);},
        [](void*p)->const eqoa_movie::YuvFrame&{return static_cast<Stream*>(p)->frame();},
        [](void*p){return static_cast<Stream*>(p)->consume_frame();},
        [](void*p,const std::int16_t*& pcm){return static_cast<Stream*>(p)->audio_peek(pcm);},
        [](void*p,unsigned n){return static_cast<Stream*>(p)->audio_consume(n);},
        [](void*p){static_cast<Stream*>(p)->close();},&s,
        [](void*p,unsigned n){return static_cast<Stream*>(p)->prefetch(n);}};
}
struct MovieHost {
    bool(*audio_open)(void*,unsigned capacity); // exact48k/S16LE/stereo, paused
    MovieAudioStatus(*audio_status)(void*);
    MovieQueue(*audio_queue)(void*,const std::int16_t*,unsigned frames);
    bool(*audio_start)(void*);
    void(*audio_close)(void*); // stop old PCM through hardware completion; FRT3 retains the device
    bool(*blank_video)(void*);
    bool(*stage_video)(void*,const eqoa_movie::YuvFrame&);
    bool(*present_video)(void*,bool visible); // black for first8 pictures
    std::uint32_t(*skip_keys)(void*); // original level semantics, only three bits used
    std::uint32_t(*now_ms)(void*);
    void(*idle)(void*);
    void* context;
};
struct MoviePolicy {
    unsigned queue_capacity_frames=6144;
    unsigned queue_chunk_frames=1024;
    unsigned packet_budget=64;
    // Xbox adaptation of500 HBlank counts followed by the original even-field
    // wait.32ms plus actual pbkit flip is provisional, not PS2 clock parity.
    std::uint32_t minimum_frame_ms=32;
};
enum class MovieEnd {Completed,Skipped,SourceError,TransportError,InvalidArgument};
struct MovieReport {
    MovieEnd end=MovieEnd::InvalidArgument;
    const char* detail="invalid callbacks or policy";
    std::uint32_t frames=0,visible_frames=0,max_decode_ms=0,max_stage_ms=0,max_cycle_ms=0;
    std::uint64_t audio_frames=0,total_cycle_ms=0;
    bool audio_started=false;
};
// Source must already be open. Valid calls own audio for the duration and close
// both audio and source on every terminal path. No title mixer is advanced.
// Decoded PCM is passed unchanged; original gain belongs in the output callback
// once its recovered transform is selected, never an invented coordinator gain.
MovieReport movie_play(const MovieSource&,const MovieHost&,const MoviePolicy&);
}
