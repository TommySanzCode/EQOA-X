#pragma once
#include <cstddef>
#include <cstdint>
#include "../font_geometry/geometry.hpp"

// Isolated native model, not a GS emulator or a PS2 framebuffer-parity claim.
namespace eqoa::network_font_raster {
enum class Status : uint32_t {
    Ok, InvalidOwnedInput, BufferTooSmall, InvalidCell,
    UnsupportedContext, UnsupportedGeometry
};
struct Color { uint8_t c[4]{128,128,128,128}; };
// Bytes use the original little-endian R,G,B,A order, including stored alpha.
struct Target {
    uint8_t* data=nullptr;
    size_t bytes=0;
    uint32_t width=0,height=0,stride_bytes=0;
};
struct Cell {
    const uint8_t* packed=nullptr;
    size_t packed_bytes=0;
    const uint8_t* palette=nullptr;
    size_t palette_bytes=0;
    uint32_t width=0,height=0,glyph_width=0,glyph_height=0;
    uint32_t atlas_x=0,atlas_y=0;
};
struct Context {
    uint32_t origin_x16=0x6c00,origin_y16=0x7200;
    uint32_t left=0,top=0,right=639,bottom=447; // inclusive GS scissor
    Color current{}; // already includes the caller's opacity, exactly once
    uint32_t frame_psm=0,frame_mask=0,texture_psm=0x14,palette_psm=0;
    uint32_t atlas_width=128,atlas_height=128;
    uint32_t primitive=0x5d,tfx=0,tcc=1,colclamp=1,pabe=0,fba=0,dthe=0;
    uint64_t tex1=0x60,test=0,alpha=0x44;
};
struct Sample { Status status=Status::InvalidCell; Color color{}; };
struct Result {
    Status status=Status::InvalidOwnedInput;
    uint32_t triangles=0,degenerate_triangles=0,clipped_triangles=0;
    uint64_t pixels_written=0;
};
// Coordinates are atlas texels in signed 16.16 before the linear half-texel
// offset. This stage implements the pinned reference's four-bit filtering.
Sample sample(const Cell&,int32_t u16,int32_t v16) noexcept;
// TFX0 RGBA modulation, then ALPHA0x44 RGB blending, COLCLAMP1/FBA0.
Color shade(Color texture,Color current,Color destination) noexcept;
// No allocation, retained pointers, frame scratch, or target modification on
// a rejected input. Target storage must not alias any borrowed input object.
Result draw(const network_font::Output&,const Cell&,const Context&,const Target&) noexcept;
}
