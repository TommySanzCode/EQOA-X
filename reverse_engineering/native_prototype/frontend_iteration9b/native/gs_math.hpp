#ifndef EQOA_FRONTEND_GS_MATH_HPP
#define EQOA_FRONTEND_GS_MATH_HPP
#include <stdint.h>

namespace eqoa_frontend { namespace gs_math {

struct Rgba8 { uint8_t r,g,b,a; };
struct RgbaF { float r,g,b,a; };
struct LinearFootprint { int32_t x0,y0; uint8_t fx,fy; };
struct Fragment { bool write; Rgba8 color; };
struct Axis {
    bool valid;
    int32_t start4,end4;  // GS XYZ minus XYOFFSET, in sixteenths of a pixel
    int first,last;      // covered integer samples [first,last)
    int32_t source_start16,source_end16; // signed 16.16 texel endpoints
};

// Finite vertex components [0,1], blend 0 or 3. Host binary32 arithmetic;
// not a complete VU floating-point/pipeline emulator. Layer bytes are exact.
Rgba8 vertex_rgba(RgbaF vertex,Rgba8 layer,unsigned blend);
Rgba8 modulate(Rgba8 texture,Rgba8 vertex);
// Original SETUP black fade: untextured InitSolidFill white layer, blend3.
// Finite opacity [0,1]. Host binary32 material/VU multiplication followed by
// truncation. Feed {0,0,0,result} directly to shade_fragment(blend3,dither=true).
// There is no texture-function stage on this path.
uint8_t solid_black_alpha(float opacity);
// Untextured InitSolidFill white layer: material channels scale by255 rather
// than the textured MODULATE path's128. Blend3 halves material alpha.
Rgba8 solid_rgba(RgbaF vertex,unsigned blend);

// Scalar GS integer stages. 'source' is post-TFX; destination RGB is the
// prior 16-bit framebuffer expanded by <<3, and alpha expanded by <<7.
// No Z, scissor, DATE, FBA, PABE, fog, AA, or write masks are implemented.
// Blend 0 uses original GREATER/64 alpha test; blend 3 uses ALWAYS.
Fragment shade_fragment(Rgba8 source,Rgba8 destination,unsigned blend,
                        int x,int y,bool material_dither);
int blend3_channel(int source,int destination,uint8_t alpha);
int dither_value(int x,int y,bool material_dither);
Rgba8 quantize16(int r,int g,int b,uint8_t alpha,int x,int y,bool material_dither);

// Input coordinates are GS ST/Q texture coordinates in signed 16.16 texels.
// Coordinates must allow subtraction of 32768 without int32 overflow.
// This models the established 4-bit fractional bilinear stage, not the
// GS ST/Q reciprocal/interpolation precision that produces these inputs.
LinearFootprint linear_footprint(int32_t u16,int32_t v16);
Rgba8 bilinear4(Rgba8 c00,Rgba8 c10,Rgba8 c01,Rgba8 c11,uint8_t fx,uint8_t fy);
int repeat_index(int coordinate,int extent);
int clamp_index(int coordinate,int extent);

// Full original 640x448 viewport. Replays recovered scalar normalization,
// clip-to-screen and FTOI4 using HOST binary32, with separate operations.
// This is explicitly a host projection model, not a VU precision emulator.
// Finite position and position+extent [-1024,2047], extent (0,3071], source_start [-8192,8192],
// source_extent [1,8192]. vertical selects the source's negative Y scales.
Axis host_binary32_axis(float position,float extent,bool vertical,
                       int source_start,int source_extent,bool flipped);
// GS reference top/left inclusion and bottom/right exclusion for a rectangle
// after projection. This stage needs no floating-point arithmetic.
int coverage_first(int32_t coordinate4);
// Ideal affine interpolation at an integer sample, truncated to signed16.16.
// Pixel must be in [axis.first,axis.last). This does not emulate the GS's
// hidden STQ interpolator/reciprocal precision. Axis must be valid.
int32_t affine_texel16(const Axis& axis,int pixel);

} }
#endif
