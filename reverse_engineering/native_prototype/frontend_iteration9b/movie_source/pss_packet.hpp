#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa_movie {
enum class Parse {Ready,NeedMore,Invalid,Unsupported};
struct Packet {
    std::uint8_t stream=0;
    std::size_t bytes=0,payload_offset=0,payload_bytes=0;
    bool has_pts=false,has_dts=false;
    std::uint64_t pts90k=0,dts90k=0;
};
// Incremental framing: NeedMore never publishes a partial Packet. Caller retains
// bytes and appends input; Ready consumes exactly Packet.bytes. No allocation.
// This deliberately bounded parser accepts the MPEG2 packet forms in EQOA.PSS.
Parse parse_packet(const std::uint8_t*,std::size_t,Packet&);
struct AudioHeader {std::uint32_t sample_rate,channels,interleave_bytes,data_bytes,loop_start,loop_end;};
Parse parse_audio_header(const std::uint8_t*,std::size_t,AudioHeader&);
// One512-byte left block followed by512-byte right:256 stereo sample frames.
// Result is1024 little-endian bytes; no gain, resampling, filtering or DSP.
bool reorder_pcm_block(const std::uint8_t* planar,std::size_t bytes,
                       std::uint8_t* interleaved,std::size_t capacity);
}
