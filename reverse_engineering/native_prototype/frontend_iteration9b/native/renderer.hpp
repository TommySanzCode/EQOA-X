#ifndef EQOA_FRONTEND_RENDERER_HPP
#define EQOA_FRONTEND_RENDERER_HPP
#include <cstdint>
#include "../assets/assets.hpp"
#include "gs_math.hpp"
namespace eqoa_frontend {
// Portable bounded GS integer color backend. Source geometry is retained;
// raster edge/interpolation and scanout mapping still need original captures.
struct Renderer {
    std::uint32_t* pixels; unsigned stride,width,height;
    std::uint32_t commands,missing;
    Renderer(std::uint32_t* p,unsigned s,unsigned w=640,unsigned h=448)
      :pixels(p),stride(s),width(w),height(h),commands(0),missing(0){}
    void clear(std::uint32_t color=0xff000000u);
    void blit(std::uint32_t hash,float x,float y,int sx,int sy,int sw,int sh,
              float opacity=1,unsigned flags=0,int dw=0,int dh=0,unsigned blend=3);
    void ui(unsigned id,int x,int y,float opacity=1,unsigned flags=0,int w=0,int h=0);
    int text_width(const char*) const;
    void text(const char*,int x,int y,std::uint32_t rgb,float opacity=1,bool shadow=false);
    void fade(float opacity); // Original untextured black strip, separate material path.
    // Bounded untextured rectangle path, including original progress fill.
    // Degenerate rectangles cover no samples; reversed extents remain outside
    // this sink's verified domain and are reported rather than silently flipped.
    void solid_rectangle(int left,int top,int right,int bottom,gs_math::RgbaF,unsigned blend,bool dither);
    // Authored Xbox A/B adaptation, using original footer slot (18-pixel advance).
    // These are drawn Xbox-style glyphs, not recovered Microsoft bitmap assets.
    void xbox_button(char button,int x,int y,float opacity=1);
};
}
#endif
