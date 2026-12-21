#include "upload.hpp"
#include <cstring>
namespace b=eqoa::ntgui_bitmap_upload;
extern "C" unsigned bitmap_upload_run(const std::uint8_t*input,std::uint8_t*output){std::uint8_t image[0xec0];b::Word entry;std::memcpy(&entry,input,4);std::memcpy(image,input+4,sizeof image);b::State state;const auto result=b::run(state,entry,{0x60000,image,sizeof image});const b::Word header[]={b::Word(result),state.failed_at,state.writes,b::Word(state.busy)};std::memcpy(output,header,16);std::memcpy(output+16,image,sizeof image);return b::Word(result);}
