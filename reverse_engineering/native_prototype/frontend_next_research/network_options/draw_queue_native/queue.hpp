#pragma once
#include "../live_geometry_native/geometry.hpp"
namespace eqoa::ntgui_draw_queue {
using Word=std::uint32_t;using Id=Word;using World=ntgui_live_geometry::World;using Region=ntgui_live_geometry::Region;
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnmappedField};
struct State {Status status=Status::Ok;Word failed_at=0;};
// Native observations, not invented return values for original void methods.
struct Observation {Word remaining=0,appended=0;};
// Original178a68 remaining bytes,178ac0 append CALL/END,171828 trampoline.
// Keeps original pointer masking and capacity behavior. Borrowed command bytes
// remain alive until a separate renderer consumes them. This never renders,
// submits Xbox GPU work, or makes a full queue appear to accept a command.
Status run(State&,const World&,Word entry,Word argument,Observation&) noexcept;
}
