#pragma once
#include "movie_decoder.hpp"
#include "../movie_source/pss_packet.hpp"
namespace eqoa_movie {
struct ReadCallback {
    // Positive bytes read, zero EOF, negative error; short reads are supported.
    int(*read)(void*,std::uint8_t*,unsigned)=nullptr;
    void* context=nullptr;
};
enum class StreamResult {Progress,Frame,AudioFull,End,Error};
struct StreamStats {std::uint32_t decoded_frames=0,audio_frames_produced=0,packets=0;std::uint64_t bytes=0;};
class Stream {
public:
    Stream()=default;
    ~Stream(){close();}
    Stream(const Stream&)=delete;Stream&operator=(const Stream&)=delete;
    bool open(const ReadCallback&);
    void close();
    StreamResult step(unsigned packet_budget=64);
    // Demux ahead without touching the borrowed decoded frame. Source playPss
    // feeds its compressed-video ring during each picture's timing wait.
    StreamResult prefetch(unsigned packet_budget=64);
    // Borrowed decoded pixels stay valid until consume_frame()/close().
    const YuvFrame& frame()const{return frame_;}
    bool consume_frame();
    // Peek a contiguous span; commit only after the audio device accepts it.
    unsigned audio_peek(const std::int16_t*&)const;
    bool audio_consume(unsigned frames);
    unsigned audio_frames()const{return audio_count_;}
    const StreamStats& stats()const{return stats_;}
    const char* error()const{return error_;}
private:
    bool fail(const char*);
    bool read_packet();
    bool enqueue_video();
    bool feed_video();
    StreamResult consume_audio();
    Decoder decoder_;
    ReadCallback reader_{};
    StreamStats stats_{};
    YuvFrame frame_{};
    std::uint8_t packet_[65541]{},header_[40]{},block_[1024]{};
    // Original VIMovieStartup compressed-input capacity. PES descriptors are
    // bounded adapter bookkeeping; they retain the original timestamp tags.
    static constexpr unsigned video_capacity=0x30000,video_packet_capacity=512;
    struct VideoPacket {unsigned bytes=0;bool has_pts=false;std::uint64_t pts=0;};
    std::uint8_t video_[video_capacity]{},feed_[65536]{};
    VideoPacket video_packets_[video_packet_capacity]{};
    unsigned video_head_=0,video_bytes_=0,video_packet_head_=0,video_packet_count_=0;
    Packet pending_video_{};bool have_pending_video_=false,program_end_=false;
    std::size_t audio_offset_=0,audio_left_=0;
    unsigned header_bytes_=0,block_bytes_=0;
    AudioHeader audio_header_{};
    std::uint32_t audio_data_bytes_=0;
    static constexpr unsigned audio_capacity=8192;
    alignas(16) std::int16_t pcm_[audio_capacity*2]{};
    unsigned audio_head_=0,audio_count_=0;
    bool open_=false,pending_frame_=false,finishing_=false,ended_=false;
    const char* error_="";
};
}
