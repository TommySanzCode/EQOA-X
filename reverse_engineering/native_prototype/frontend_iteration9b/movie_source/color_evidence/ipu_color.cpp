// SPDX-License-Identifier: GPL-3.0-or-later
// Mathematical conversion adapted from PCSX2 Dev Team's yuv2rgb.cpp (2002-2026).
// No SIMD implementation is copied. See reference.json and COLOR_CONTRACT.md.
#include "ipu_color.hpp"
namespace eqoa_frontend { namespace movie_color {
namespace {
// Explicit floor division avoids implementation-defined negative right shifts.
int floor_div(int value, int divisor) {
    return value >= 0 ? value / divisor : -((-value + divisor - 1) / divisor);
}
std::uint8_t byte_clamp(int value) {
    return static_cast<std::uint8_t>(value < 0 ? 0 : value > 255 ? 255 : value);
}
}
Rgba8 ipu_csc_rgb32(std::uint8_t y, std::uint8_t cb, std::uint8_t cr) {
    const int low_y = static_cast<int>(y) - 16;
    const int lum = floor_div(149 * (low_y < 0 ? 0 : low_y), 64);
    const int u = static_cast<int>(cb) - 128;
    const int v = static_cast<int>(cr) - 128;
    const int red = lum + floor_div(204 * v, 64);
    const int green = lum + floor_div(-104 * v, 64) + floor_div(-50 * u, 64);
    const int blue = lum + floor_div(258 * u, 64);
    return Rgba8{byte_clamp(floor_div(red + 1, 2)),
                 byte_clamp(floor_div(green + 1, 2)),
                 byte_clamp(floor_div(blue + 1, 2)), 128};
}
} }
