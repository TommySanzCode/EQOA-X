#include "transition.hpp"
#include <cstring>
using namespace eqoa::ntgui_core_transition;
extern "C" unsigned core_transition(Word entry,const std::uint8_t*in,std::uint8_t*out){std::memcpy(out+4,in,0x620);const auto status=run(entry,{0x2100000,out+4,0x620});const Word v=Word(status);std::memcpy(out,&v,4);return v;}
