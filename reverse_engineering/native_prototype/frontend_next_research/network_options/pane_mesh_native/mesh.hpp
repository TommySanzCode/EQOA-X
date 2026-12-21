#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_pane_mesh {
using Word=std::uint32_t;using Value=std::uint64_t;
struct Object {Word id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
struct Resources {const Word*angle_table=nullptr;std::size_t words=0;};
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnsupportedBank,UnsupportedDomain,MissingAngleTable,UnsupportedAngleValue,UnsupportedShape,UnsupportedMode};
struct State {Status status=Status::Ok;Word failed_at=0,color_writes=0,coordinate_writes=0,copied_bytes=0;};
// Actual canonical packet mutation, not a generated replacement mesh.
// Colors167e6c/167ecc/169d18/16831c/1692e0; geometry169950/169988/16a868/
//16b420/16c904. Colors include all four inner shapes. Geometry admits0/1;
// modes/shapes still missing stop explicitly at their original entry.
// Source/table/state/resource descriptors must be valid disjoint owned spans.
// Table is the actual initialized original quarter-wave resource, immutable
// throughout synchronous execution. No allocation, callbacks or pointer retention.
Status run(State&,const Resources&,Word entry,Object) noexcept;
}
