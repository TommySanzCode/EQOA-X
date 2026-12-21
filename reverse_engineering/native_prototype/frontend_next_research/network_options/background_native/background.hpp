#pragma once
#include <cstddef>
#include <cstdint>

namespace eqoa_frontend { namespace ntgui_background {
enum class Result { Ok, InvalidBuffer, SourceSize, DestinationSize, Overlap };
constexpr std::size_t width=640,height=448,pixels=width*height;
// Original NTGUI2 0x118350 equal-size, rotation0 path into0x1196d0.
// Source BG.RGB is retained in its original R,G,B byte order. Output words use
// low-byte R/G/B/A (GS PSMCT32 representation), with alpha255. No GS draw,
// widget opacity, placement, upload bank or presentation is performed here.
Result convert(const std::uint8_t* source,std::size_t source_bytes,
               std::uint32_t* destination,std::size_t destination_pixels);
}}
