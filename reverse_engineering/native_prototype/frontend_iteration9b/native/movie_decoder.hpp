#pragma once
#include <cstddef>
#include <cstdint>
struct mpeg2dec_s;
namespace eqoa_movie {
enum class Decode {NeedInput,Frame,End,Error};
struct YuvFrame {
    const std::uint8_t* planes[3]{};
    unsigned width=0,height=0,chroma_width=0,chroma_height=0;
    unsigned period27m=0,fields=0;std::uint32_t flags=0;
    bool has_pts=false;std::uint64_t pts90k=0;
};
// Bounded original640x448 MPEG2/420 stream. The library reconstructs YUV;
// original PS2 IPU precision, RGB conversion and presentation are separate.
// One owner/thread. Frame pointers remain valid only until next() or close().
class Decoder {
public:
    Decoder()=default;~Decoder(){close();}
    Decoder(const Decoder&)=delete;Decoder& operator=(const Decoder&)=delete;
    bool open();void close();
    bool feed(const std::uint8_t*,std::size_t,bool has_pts=false,std::uint64_t pts90k=0);
    // At program-stream EOF, append a decoder sequence-end delimiter solely to
    // release any reordered final picture; original input files are unchanged.
    bool finish();
    Decode next(YuvFrame&);
    const char* error()const{return error_;}
    bool wants_input()const{return need_input_&&!finishing_&&decoder_&&!*error_;}
private:
    mpeg2dec_s* decoder_=nullptr;
    alignas(16) std::uint8_t input_[65536]{};
    bool need_input_=true,finishing_=false,finished_=false;
    const char* error_="";
};
}
