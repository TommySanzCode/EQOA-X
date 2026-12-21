// SPDX-License-Identifier: GPL-3.0-or-later
// Fixed-point IPU CSC reference adapted from PCSX2; see COLOR_CONTRACT.md.
#ifndef EQOA_MOVIE_IPU_COLOR_HPP
#define EQOA_MOVIE_IPU_COLOR_HPP
#include <cstdint>
namespace eqoa_frontend { namespace movie_color {
struct Rgba8 { std::uint8_t r, g, b, a; };
// Actual game CSC configuration: OFM=0, DTE=0, SGN=0, thresholds=0.
// Caller supplies one progressive 4:2:0 sample: chroma[x/2,y/2].
// This models the pinned PCSX2 integer CSC reference, not PS2 decode parity.
Rgba8 ipu_csc_rgb32(std::uint8_t y, std::uint8_t cb, std::uint8_t cr);
} }
#endif
