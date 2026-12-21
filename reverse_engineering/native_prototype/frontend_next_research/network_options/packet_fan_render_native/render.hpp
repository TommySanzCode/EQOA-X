#pragma once
#include "../live_geometry_native/geometry.hpp"
#include "../pane_raster_native/pane.hpp"
namespace eqoa::ntgui_packet_fan_render {
using Word=std::uint32_t;using Id=Word;using Value=std::uint64_t;
using World=ntgui_live_geometry::World;using Region=ntgui_live_geometry::Region;
using Target=network_pane::Target;
enum class Status:Word {Ok,InvalidOwnership,InvalidTarget,UnmappedPacket,UnsupportedDMA,UnsupportedGIF,UnsupportedRegister,UnsupportedPrimitive,UnsupportedContext,TraversalLimit,RasterFailure};
struct State {
 Status status=Status::Ok;Word failed_at=0;
 // Explicit initial GS context supplied by the application/platform owner.
 // These defaults describe the admitted NTGUI fixture, not game startup proof.
 network_pane::Context context{};
 Value clamp=0,rgbaq=0;Word primitive=0;
 network_pane::Vertex previous[2]{};Word vertices=0;
 Word calls=0,gif_tags=0,registers=0,triangles=0,degenerate=0;Value pixels=0;
};
// Consume actual CALL/END queue and CNT/DIRECT/A+D/RET packets. Current domain
// includes original Core strips, Pane fans/strips and Composite context packets.
// Unsupported formats fail by address before any target/state image changes,
// apart from the first status/location. Two synchronous passes retain no input
// pointers and allocate no frame scratch. The scalar raster's coverage/rounding
// is an explicit existing model, not observed PS2 pixel equivalence.
Status consume(State&,const World&,Id queue,const Target&) noexcept;
}
