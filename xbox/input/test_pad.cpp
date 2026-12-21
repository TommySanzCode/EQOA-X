/* Host exercise of the Xbox adapter and the existing native camera-relative path. */
#include "eqoa_pad.h"
#include "../../reverse_engineering/native_prototype/player_input/input.hpp"
#include "../../reverse_engineering/native_prototype/view_relative/relative.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>

namespace pad = eqoa_player_input;
namespace rel = eqoa_view_relative;

static uint32_t reference(int value, int paired)
{
    /* Independent double-precision geometric model, in normalized coordinates. */
    if (std::hypot(double(value), double(paired)) < 32768.0 * 0.30) return 128;
    const double t = std::fmax(-1.0, std::fmin(1.0, (value / 32768.0) * 1.33));
    return uint32_t(std::lround(255.0 * (1.0 + t) * 0.5));
}

static void check_report(int lx, int ly, int rx, int ry, int button)
{
    const auto v = eqoa_pad_map_sdl(lx, ly, rx, ry, button);
    const auto wire = eqoa_pad_map(lx, -1 - ly, rx, -1 - ry, button);
    assert(v.forward == reference(-ly, lx) && v.side == reference(lx, ly));
    assert(v.orbit == reference(-rx, ry) && v.pitch == reference(ry, rx));
    assert(v.walk_only == (button != 0));
    assert(wire.forward == v.forward && wire.side == v.side);
    assert(wire.orbit == v.orbit && wire.pitch == v.pitch && wire.walk_only == v.walk_only);
}

static pad::Vec3 move(EqoaPadBytes b, unsigned flags = 1)
{
    pad::Walk w{};
    w.set(0xf8, flags);
    w.setf(0x58, 0.01f);
    w.setf(0x5c, 0.7f);
    w.setf(0x11c, 3.0f); /* Different test gains identify the selected gait. */
    w.setf(0x120, 9.0f);
    auto heading = [](const pad::Vec3&, rel::HPR& h) {h = {}; return true;};
    const auto result = rel::apply(w, b.walk_only != 0, {0,0,-1},
                      pad::scale_stick(b.forward), pad::scale_stick(b.side), heading);
    assert(result == rel::Completion::Complete);
    return w.v(0xe0);
}

int main()
{
    for (int i=-32768; i<=32767; ++i) {
        check_report(i, 0, 0, i, 0);
        check_report(0, i, i, 0, 2);
        check_report(i, -1-i, -1-i, i, -1);
        check_report(i, 32767, -32768, i, 0);
    }
    assert(move(eqoa_pad_map_sdl(0, -9830, 0, 0, 0)).z == 0);
    assert(move(eqoa_pad_map_sdl(0, -9831, 0, 0, 0)).z == -3);
    assert(move(eqoa_pad_map_sdl(0, -16384, 0, 0, 0)).z == -3);
    assert(move(eqoa_pad_map_sdl(0, -32768, 0, 0, 0)).z == -9);
    assert(move(eqoa_pad_map_sdl(0, -32768, 0, 0, 1)).z == -3);
    assert(move(eqoa_pad_map_sdl(0, 32767, 0, 0, 0)).z == 9);
    assert(move(eqoa_pad_map_sdl(32767, 0, 0, 0, 0)).x == 9);
    assert(move(eqoa_pad_map_sdl(-32768, 0, 0, 0, 0)).x == -9);
    assert(move(eqoa_pad_map_sdl(0, -32768, 0, 0, 0), 0x2001).z == -3);
    const auto diagonal = move(eqoa_pad_map_sdl(23170, -23170, 0, 0, 0));
    assert(diagonal.x == -diagonal.z && std::abs(std::hypot(diagonal.x, diagonal.z)-9.f) < .0001f);
    for (unsigned i=0; i<256; ++i) {
        uint32_t word;
        const float f=pad::scale_stick(i);
        std::memcpy(&word, &f, 4);
        std::printf("%08x\n", static_cast<unsigned>(word));
    }
}
