#pragma once
#include <cstddef>
#include <cstdint>

// Original zero-border gPane geometry plus an explicitly model-derived CPU
// raster. Not a complete widget engine, rounded cursor renderer or GS emulator.
namespace eqoa::network_pane {
enum class Status : std::uint32_t { Ok, InvalidOwnedInput, BufferTooSmall, UnsupportedPane, UnsupportedContext, UnsupportedGeometry };
struct Color { std::uint8_t c[4]{}; };
struct Input {
    std::int32_t x16=0,y16=0,width16=0,height16=0,bias16=0;
    std::uint32_t origin_x16=0x6c00,origin_y16=0x7200,opacity=255;
    std::int32_t margins16[4]{},edge_width16=0,corner_shape[4]{};
    Color corners[4]{};
};
struct Vertex { std::uint16_t x16=0,y16=0; Color color{}; };
struct Fan { Vertex vertex[14]{}; };
struct Context {
    std::uint32_t origin_x16=0x6c00,origin_y16=0x7200;
    std::uint32_t left=0,top=0,right=639,bottom=447; // inclusive GS scissor
    std::uint32_t frame_psm=0,frame_mask=0,primitive=0x14d,colclamp=1,pabe=0,fba=0,dthe=0;
    std::uint64_t test=0x0d,alpha=0x8000000044ULL;
};
struct Target { std::uint8_t* data=nullptr;std::size_t bytes=0;std::uint32_t width=0,height=0,stride_bytes=0; };
struct Result { Status status=Status::InvalidOwnedInput;std::uint32_t triangles=0,degenerate_triangles=0,clipped_triangles=0;std::uint64_t pixels_written=0; };
// Caller-owned output, untouched on failure. Nonzero border/corner shapes are
// rejected explicitly. The frozen original-word proof establishes this domain.
Status generate(const Input&,Fan&) noexcept;
// Original untextured ALPHA0x44 arithmetic, with8-bit PSMCT32 output alpha.
Color blend(Color source,Color destination) noexcept;
// No allocation, retained pointers or framebuffer scratch. Borrowed objects
// must not alias target storage. Raster coverage/Gouraud rounding remain models.
Result draw(const Fan&,const Context&,const Target&) noexcept;
}
