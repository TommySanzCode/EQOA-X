#ifndef EQOA_XBOX_PAD_H
#define EQOA_XBOX_PAD_H

#include <stdint.h>

/* Mode 3, no keyboard, assist or lock. Each byte goes through the existing
 * VIPad::ScaleStick once. The game applies camera inversion later. */
typedef struct EqoaPadBytes {
    uint32_t forward, side, orbit, pitch, walk_only;
} EqoaPadBytes;

/* Xbox adaptation: preserve the centre, saturate at the ends and let
 * circular gates reach the diagonal range of the original pad. This is
 * round(127.5 + value * 1.33 * 127.5 / 32768) on signed 16-bit travel.
 * Widening before inversion allows -32768 to become +32768. */
static inline uint32_t eqoa_pad_axis(int32_t value)
{
    const uint32_t magnitude = (uint32_t)(value < 0 ? -value : value);
    const uint32_t offset = magnitude * 33915u / 6553600u;
    const uint32_t step = offset > 127u ? 127u : offset;
    return value < 0 ? 127u - step : 128u + step;
}

/* Strictly within 30% of the stick radius. Squared sum fits uint32_t even
 * for (-32768, -32768). No rescaling outside the circular drift guard. */
static inline int eqoa_pad_idle(int16_t x, int16_t y)
{
    const int32_t a = x, b = y;
    return (uint32_t)(a * a) + (uint32_t)(b * b) <= 96636764u;
}

/* nxdk SDL_GameController axes, positive X right and positive Y down.
 * The outgoing bytes encode the signed intent (not a raw libpad packet).
 * Mode 3 routes pitch to zoom on land and swimming in liquid. */
static inline EqoaPadBytes eqoa_pad_map_sdl(int16_t lx, int16_t ly,
                                           int16_t rx, int16_t ry, int walk_only)
{
    EqoaPadBytes v = {128u, 128u, 128u, 128u, 0u};
    if (!eqoa_pad_idle(lx, ly)) {
        v.forward = eqoa_pad_axis(-(int32_t)ly);
        v.side = eqoa_pad_axis(lx);
    }
    if (!eqoa_pad_idle(rx, ry)) {
        v.orbit = eqoa_pad_axis(-(int32_t)rx);
        v.pitch = eqoa_pad_axis(ry);
    }
    v.walk_only = walk_only != 0;
    return v;
}

/* Raw XID orientation, positive Y up. Match nxdk's signed Y complement. */
static inline EqoaPadBytes eqoa_pad_map(int16_t lx, int16_t ly,
                                       int16_t rx, int16_t ry, int walk_only)
{
    return eqoa_pad_map_sdl(lx, (int16_t)(-1 - (int32_t)ly),
                            rx, (int16_t)(-1 - (int32_t)ry), walk_only);
}

#endif
