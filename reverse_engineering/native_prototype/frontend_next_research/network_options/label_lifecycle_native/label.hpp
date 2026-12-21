#pragma once
#include <cstddef>
#include <cstdint>
#include "../callback_lists_native/callbacks.hpp"
namespace eqoa::ntgui_label {
using Word=std::uint32_t;using Id=Word;
struct Object {Id id=0;std::uint8_t* data=nullptr;std::size_t bytes=0;};
struct String {Id id=0;std::uint8_t* data=nullptr;std::size_t bytes=0;};
struct Span {std::uint8_t* data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnedInput,MissingService,ServiceFailure,UnknownEntry,UnterminatedString,InvalidAllocation,MeasurementBoundary,CallbackFailure,Reentrant};
struct State {Status status=Status::Ok;bool busy=false;};
struct Services {
 void* user=nullptr;
 bool (*resolve)(void*,Id,String&)=nullptr;
 // Return id0 for original ordinary allocation failure; otherwise a fresh
 // owned region. Source bytes remain borrowed and live through allocation.
 bool (*allocate)(void*,Word bytes,String&)=nullptr;
 bool (*release)(void*,Id)=nullptr;
 // Optional original backend hooks152abc/152ae8. A missing token hook gives
 // zero; a missing context-info hook preserves the object's existing bytes.
 bool (*context_token)(void*,Word&)=nullptr;
 bool (*context_info)(void*,Span)=nullptr;
 // Original bounds order is top,bottom,left,right, as raw binary32 words.
 bool (*measure)(void*,Id text,Word scale,Word spacing,Word (&bounds)[4])=nullptr;
 ntgui_callbacks::Storage* callbacks=nullptr;
 const ntgui_callbacks::Services* callback_services=nullptr;
};
// Concrete154428 prehook,154464 middle,1544e0 ellipsis refresh,15453c destroy.
// The object is the original borrowed2528-byte-or-larger image. Source stores
// and resource effects survive a first sticky native error. Same-owner reentry
// is rejected; source allocation/font services do not recursively build labels.
Status run(State&,const Services&,Word entry,Object) noexcept;
}
