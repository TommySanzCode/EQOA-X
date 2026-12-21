#include "ipu_color.hpp"
#include <cmath>
#include <cstdio>
#include <cstdlib>
using eqoa_frontend::movie_color::Rgba8;
using eqoa_frontend::movie_color::ipu_csc_rgb32;
static unsigned long long checks = 0;
static void check(bool yes) { ++checks; if (!yes) { std::fprintf(stderr, "failure at check %llu\n", checks); std::exit(1); } }
static int clamp(double value) { return value < 0 ? 0 : value > 255 ? 255 : static_cast<int>(value); }
int main() {
    // Independent floating floor specification: all products are exact binary64.
    for (int y = 0; y < 256; ++y) for (int u = 0; u < 256; ++u) for (int v = 0; v < 256; ++v) {
        const double l = std::floor(149.0 * (y < 16 ? 0 : y - 16) / 64.0);
        const double r = std::floor(204.0 * (v - 128) / 64.0);
        const double g0 = std::floor(-104.0 * (v - 128) / 64.0);
        const double g1 = std::floor(-50.0 * (u - 128) / 64.0);
        const double b = std::floor(258.0 * (u - 128) / 64.0);
        const Rgba8 p = ipu_csc_rgb32(static_cast<unsigned char>(y), static_cast<unsigned char>(u), static_cast<unsigned char>(v));
        check(p.r == clamp(std::floor((l + r + 1) / 2)));
        check(p.g == clamp(std::floor((l + g0 + g1 + 1) / 2)));
        check(p.b == clamp(std::floor((l + b + 1) / 2)));
        check(p.a == 128);
    }
    const Rgba8 black = ipu_csc_rgb32(16,128,128), white = ipu_csc_rgb32(235,128,128);
    check(black.r == 0 && black.g == 0 && black.b == 0);
    check(white.r == 255 && white.g == 255 && white.b == 255);
    for (int y = 0; y <= 16; ++y) {
        const Rgba8 p = ipu_csc_rgb32(static_cast<unsigned char>(y),128,128);
        check(p.r == 0 && p.g == 0 && p.b == 0);
    }
    // Chroma product rounding is separate, before the final rounded divide.
    const Rgba8 p = ipu_csc_rgb32(17,127,129);
    check(p.r == 3 && p.g == 0 && p.b == 0 && p.a == 128);
    std::printf("{\"status\":\"PASS\",\"triplets\":16777216,\"checks\":%llu}\n",checks);
}
