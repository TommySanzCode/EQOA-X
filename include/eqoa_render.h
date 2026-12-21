#ifndef EQOA_RENDER_H
#define EQOA_RENDER_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Scalar reconstruction. Matrices and light vectors use VU upload order. */
typedef struct { float lane[4]; } EqoaVec;
typedef struct { EqoaVec row[21]; } EqoaGlobals;
typedef struct { EqoaVec position, uv, normal, color; } EqoaInput;
typedef struct { EqoaVec clip, uv, color, screen; } EqoaProjected;

int eqoa_transform_vertex(const EqoaGlobals *g, const EqoaInput *v, EqoaProjected *out);
int eqoa_clip_triangle(const EqoaGlobals *g, const EqoaProjected in[3], EqoaProjected out[10]);

/* Diagnostic triangle renderer. Inputs use decoded XYZF2, STQ and RGBA lanes.
   Caller owns RGBA8 and 32-bit depth buffers, initialized before drawing. */
typedef struct {
    int32_t x, y;
    uint32_t z, fog;
    float s,t,q;
    uint32_t color[4];
} EqoaGSVertex;
typedef struct {
    uint32_t width,height;
    uint8_t *rgba;
    uint32_t *depth;
    uint32_t tw,th;
    const uint8_t *texels;
    uint32_t prim, test, zmask, clamp, alpha, fog_color, alpha_fix;
} EqoaGS;
int eqoa_triangle(EqoaGS *g, const EqoaGSVertex v[3]);
int eqoa_wire_segment(EqoaGS *g, const EqoaGSVertex v[2]);

#ifdef __cplusplus
}
#endif
#endif
