#include "background.hpp"
#include <limits>
namespace eqoa_frontend { namespace ntgui_background {
Result convert(const std::uint8_t* source,std::size_t source_bytes,
               std::uint32_t* destination,std::size_t destination_pixels) {
    if(!source||!destination)return Result::InvalidBuffer;
    if(source_bytes!=pixels*3)return Result::SourceSize;
    if(destination_pixels<pixels)return Result::DestinationSize;
    const auto a=reinterpret_cast<std::uintptr_t>(source);
    const auto b=reinterpret_cast<std::uintptr_t>(destination);
    if(b%alignof(std::uint32_t))return Result::InvalidBuffer;
    constexpr auto max=std::numeric_limits<std::uintptr_t>::max();
    if(a>max-source_bytes||b>max-pixels*4)return Result::InvalidBuffer;
    if(a<b+pixels*4&&b<a+source_bytes)return Result::Overlap;
    for(std::size_t i=0;i<pixels;++i) {
        destination[i]=std::uint32_t(source[i*3])|(std::uint32_t(source[i*3+1])<<8)|
            (std::uint32_t(source[i*3+2])<<16)|0xff000000u;
    }
    return Result::Ok;
}
}}
