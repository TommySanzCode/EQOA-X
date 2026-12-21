// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstdint>
namespace eqoa_frontend { namespace movie_color {
// Same packed ARGB word as the pinned scalar IPU model. Exposed for exhaustive
// byte-domain validation; the frame path shares chroma work over each2x2 block.
std::uint32_t ipu_csc_argb(std::uint8_t y,std::uint8_t cb,std::uint8_t cr);
// Fixed original movie layout:640x448 Y,320x224 Cb/Cr,640x448 output words.
// Buffers must have those extents and output must not alias any source plane.
// A null pointer fails before any output write. No allocation or mutable cache.
bool ipu_csc_frame_640x448(const std::uint8_t* y,const std::uint8_t* cb,
                         const std::uint8_t* cr,std::uint32_t* argb);
}}
