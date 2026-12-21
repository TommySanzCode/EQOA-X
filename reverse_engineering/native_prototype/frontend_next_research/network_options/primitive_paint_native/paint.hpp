#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_primitive_paint {
using Word=std::uint32_t;using Id=Word;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnership,UnsupportedDescriptor,UnsupportedBank,MissingService,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0;bool busy=false;};
struct Services {
 void*user=nullptr;
 // Read-only initialized Core+74 lookup, after original restart stores.
 bool(*method)(void*,Id klass,Word slot,Word&entry)=nullptr;
 // Real inherited paint,1569f4 color writer,171828 packet enqueue. Source
 // object remains canonical across calls; controls/descriptors stay borrowed.
 bool(*invoke)(void*,Word entry,Id object)=nullptr;
};
// Original1564e4,16f854,16f930 and16f870 ordering. No assumed frame cadence.
Status run(State&,const Services&,Object) noexcept;
}
