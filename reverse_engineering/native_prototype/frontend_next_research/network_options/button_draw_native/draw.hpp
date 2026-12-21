#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_button_draw {
using Word=std::uint32_t;using Id=Word;using Value=std::uint64_t;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
struct Property {Word key=0;Value value=0;const std::uint8_t*color=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnership,UnsupportedDescriptor,MissingService,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0;bool busy=false;};
struct Scratch {std::uint8_t primary[16]{},secondary[16]{},text[16]{};Property pane[3]{},label[1]{};};
struct Services {
 void*user=nullptr;
 // Read-only live initialized class lookup. May not mutate/reenter this owner.
 bool(*method)(void*,Id klass,Word slot,Word&entry)=nullptr;
 // Synchronous borrowed requests, already precomputed before either call.
 // Values for color properties are represented by their exact sixteen bytes;
 // the platform adapter owns their original-address/resource adaptation.
 bool(*properties)(void*,Id,const Property*,std::size_t)=nullptr;
 // Real inherited +78 or14c778(child). No successful missing implementation.
 bool(*invoke)(void*,Word entry,Id object)=nullptr;
};
// Original Button1621bc. Source object fields remain canonical across callbacks.
// State, scratch, services and object must be valid, disjoint borrowed storage.
// Callbacks may change object/class bytes, but not control/scratch/descriptors,
// and may not retain requests. Failure retains every completed original effect.
// Active descriptor domain is explicit; inactive draws do not inspect it.
Status run(State&,Scratch&,const Services&,Object) noexcept;
}
