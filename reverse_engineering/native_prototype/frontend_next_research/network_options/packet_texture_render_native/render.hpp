#pragma once
#include "../live_geometry_native/geometry.hpp"
#include "../pane_raster_native/pane.hpp"
namespace eqoa::ntgui_packet_texture_render {
using Word=std::uint32_t;using Id=Word;using Value=std::uint64_t;
using World=ntgui_live_geometry::World;using Region=ntgui_live_geometry::Region;
using Target=network_pane::Target;
constexpr std::size_t VramBytes=4194304,ResidentBytes=131072;
struct Memory {std::uint8_t* data=nullptr;std::size_t bytes=0;};
struct Source {Id address=0;const std::uint8_t* data=nullptr;std::size_t bytes=0;};
struct Images {const Source* regions=nullptr;std::size_t count=0;};
// All four memories are caller-owned and mutually disjoint. Residency is one
// bit per PSMCT32 word. Scratch is disposable; it is overwritten on each call.
struct Storage {Memory vram{},resident{},scratch_vram{},scratch_resident{};};
enum class Status:Word {Ok,InvalidOwnership,InvalidTarget,UnmappedPacket,UnmappedImage,
 UnsupportedDMA,UnsupportedGIF,UnsupportedRegister,UnsupportedPrimitive,
 UnsupportedContext,UnsupportedTransfer,IncompleteTransfer,UnsupportedTexture,
 UnresidentTextureTap,TraversalLimit,RasterFailure};
struct Vertex {network_pane::Vertex base{};Word u=0,v=0;};
struct State {
 Status status=Status::Ok;Word failed_at=0;
 // Explicit fixture context; not original GS startup evidence.
 network_pane::Context context{};
 Value clamp=0,rgbaq=0,uv=0,texture0=0,texture1=0;
 Value bitbltbuf=0,trxpos=0,trxreg=0;Word transfer_words=0,transfer_done=0;
 Word primitive=0,vertices=0;Vertex previous[2]{};
 Word calls=0,gif_tags=0,registers=0,triangles=0,degenerate=0,uploads=0;
 Value pixels=0,uploaded_pixels=0,texture_taps=0,covered_pixels=0;
};
// Independently implemented PSMCT32 page/block/column addressing. Arguments
// use GS units (base256 bytes, pitch64 pixels); returned offset is a32-bit word.
Word address32(Word base,Word pitch,Word x,Word y) noexcept;
// Synchronous two-pass CNT/REF/DIRECT/GIF consumer. Validates against scratch
// before committing live VRAM or framebuffer. Retains no borrowed pointers.
// Current textured domain: PSMCT32, TFX0/TCC1, fixed UV, clamp/repeat, linear
// no-mip filtering. Unsupported formats fail with the packet address.
// Coverage and interpolation remain the existing scalar model, not PS2 proof.
Status consume(State&,const World&,Id queue,const Images&,const Storage&,const Target&) noexcept;
}
