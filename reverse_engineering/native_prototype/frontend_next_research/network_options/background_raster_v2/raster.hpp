#pragma once
#include <cstddef>
#include <cstdint>

// Synchronous, allocation-free model of the recovered initial NTGUI bitmap
// material. It is not a GS emulator or a complete Network Settings screen.
namespace eqoa::network_background_raster_v2 {
enum class Status : uint32_t {
    Ok, InvalidOwnedInput, BufferTooSmall, UnsupportedContext,
    UnsupportedPhase, InvalidStrip, UnresidentTextureTap
};
enum class Phase : uint32_t { Constructed, Updated };
struct Color { uint8_t c[4]{}; };
struct Source {
    const uint8_t* data=nullptr; // low byte R,G,B,A; exact640x448 conversion
    size_t bytes=0;
};
struct Target {
    uint8_t* data=nullptr;
    size_t bytes=0;
    uint32_t width=0,height=0,stride_bytes=0;
};
struct Context {
    // The original initial root is untranslated. The independently recovered
    // bitmap base and active XYOFFSET coincide; mode2's field offset is0.
    uint32_t origin_x16=0x6c00,origin_y16=0x7200;
    uint32_t bitmap_origin_x16=0x6c00,bitmap_origin_y16=0x7200;
    uint32_t field_offset=0;
    uint32_t left=0,top=0,right=639,bottom=447; // inclusive scissor
    uint32_t opacity=255,background_alpha=0;
    Phase phase=Phase::Updated;
    uint32_t frame_psm=0,frame_mask=0,colclamp=1,dthe=0,pabe=0,fba=0;
    uint32_t primitive=0x15c;
    uint64_t texture0=0x20061405a802b000ULL,texture1=0x1000000061ULL;
    uint64_t clamp=0x3fc003fc005ULL,test=0xd,alpha=0x8000000044ULL;
};
struct Sample { Status status=Status::InvalidOwnedInput; Color color{}; };
struct Result {
    Status status=Status::InvalidOwnedInput;
    uint32_t strips_considered=0,clipped_strips=0,triangles=0;
    uint64_t pixels_written=0;
};
constexpr uint32_t Width=640,Height=448,StripHeight=56,StripCount=8;
constexpr size_t SourceBytes=size_t(Width)*Height*4;

// Signed16.16 coordinates within one uploaded strip, before linear's half-
// texel offset. CLAMP uses exponent1024x64, not the uploaded640x56. If any
// clamped tap is outside the upload, return UnresidentTextureTap; do not invent
// texture padding or silently read the next strip. No bytes are retained.
Sample sample(const Source&,uint32_t strip,int32_t u16,int32_t v16) noexcept;
// Complete TFX0/TCC1 modulation, TEST0x0d GREATER0/KEEP, and ALPHA0x44/COLCLAMP1/FBA0 stages, using
// full8-bit RGBA including alpha values above128. No RGB5 conversion.
Color shade(Color texture,Color current,Color destination) noexcept;
// Validate all inputs and all visible strip sampling footprints before writing
// any destination byte. Two source triangles have exact integral rectangular
// coverage in this supported domain; each alpha-passing covered pixel is written once; failed alpha preserves RGBA.
Result draw(const Source&,const Context&,const Target&) noexcept;
}
