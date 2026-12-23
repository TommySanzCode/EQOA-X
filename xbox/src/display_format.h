#pragma once

// Both Xbox programs send a full-width 4:3 frame. The original game's
// 448-line drawing area is centered inside it. Its camera needs the shape
// of that drawing area so that a world-space circle stays round on a CRT.
enum {
    EQOAX_TV_WIDTH = 640,
    EQOAX_TV_HEIGHT = 480,
    EQOAX_TV_BITS = 32,
    EQOAX_FIELD_LINES = 448,
    EQOAX_TOP_LINE = (EQOAX_TV_HEIGHT - EQOAX_FIELD_LINES) / 2
};
#define EQOAX_FIELD_ASPECT ((float)EQOAX_TV_WIDTH/(float)EQOAX_FIELD_LINES)
#if defined(__cplusplus)
static_assert(EQOAX_TV_WIDTH*3==EQOAX_TV_HEIGHT*4,"native 4:3 output");
#else
_Static_assert(EQOAX_TV_WIDTH*3==EQOAX_TV_HEIGHT*4,"native 4:3 output");
#endif
