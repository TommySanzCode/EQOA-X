#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_bitmap_draw {
using Word=std::uint32_t;using Id=Word;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnership,UnsupportedBank,MissingService,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0;bool busy=false;};
struct Services {
 void*user=nullptr;
 // Read-only initialized Primitive+78 lookup after upload/count effects.
 bool(*method)(void*,Id klass,Word slot,Word&entry)=nullptr;
 // Real15e030/15e110 material/upload setup,15eaf4 UV, inherited alternate
 // drawing and171828 submission. Canonical object/class may change; service
 // descriptors/controls may not change or be retained.
 bool(*invoke)(void*,Word entry,Id object)=nullptr;
};
// Original15dac4 outer draw. Resource, upload, UV, inherited and packet owners
// must be provided; no successful texture/rendering substitute is supplied.
Status run(State&,const Services&,Object) noexcept;
}
