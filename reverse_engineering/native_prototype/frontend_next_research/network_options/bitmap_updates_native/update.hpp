#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_bitmap_updates {
using Word=std::uint32_t;using Id=Word;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnsupportedBank,ArithmeticBoundary,MissingService,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0,color_writes=0,coordinate_writes=0,uv_writes=0;bool busy=false;};
struct Services {
 void*user=nullptr;
 // Read-only initialized Primitive+80 lookup. No control/object mutation.
 bool(*method)(void*,Id klass,Word slot,Word&entry)=nullptr;
 // Actual inherited Primitive update. Canonical object/class may change;
 // services/control storage may not change or be retained.
 bool(*invoke)(void*,Word entry,Id object)=nullptr;
};
// Original15dbbc,15e7cc,15e870/15e884 and15eaf4 on the full banked object.
// Does not submit packets, allocate/upload textures or invent completed drawing.
Status run(State&,const Services&,Word entry,Object) noexcept;
}
