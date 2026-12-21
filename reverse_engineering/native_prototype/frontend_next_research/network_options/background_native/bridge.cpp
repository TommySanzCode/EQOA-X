#include "background.hpp"
extern "C" int native_background(const std::uint8_t* source,std::size_t source_bytes,
    std::uint32_t* destination,std::size_t destination_pixels) {
    return int(eqoa_frontend::ntgui_background::convert(source,source_bytes,destination,destination_pixels));
}
