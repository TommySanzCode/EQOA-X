#pragma once
#include "../text_draw_native/draw.hpp"
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_label_layout {
using Word=std::uint32_t;using Bytes=network_font_native::Bytes;
struct Object {Word id=0;std::uint8_t* data=nullptr;std::size_t bytes=0;};
struct Text {Word id=0;Bytes bytes{};};
enum class Status:Word {Ok,InvalidOwnedInput,UnknownEntry,MissingService,ServiceFailure,Reentrant,TextBinding,MeasurementBoundary,LayoutBoundary,TruncationBoundary};
struct State {Status status=Status::Ok;bool busy=false;};
struct Result {Word has_value=0,value=0;};
struct Services {
 void* user=nullptr;
 // Real inherited1565f4 and primitive size method from1c4294. These may
 // update the supplied object; all other borrowed/control inputs stay fixed.
 bool (*inherited_layout)(void*,Object)=nullptr;
 bool (*resize)(void*,Object,std::int32_t width,std::int32_t height)=nullptr;
};
// Original154988 layout,154684 inherited+layout,15439c dirty getter.
// The owned image is at least2528 bytes. Font/body/cache are actual live
// backend resources. Layout consumes cached ellipsis width+930 unchanged.
// Completed getter returns the raw+97c word. Other entries have no value.
// Original stores/cache/service effects survive sticky native failures.
Status run(State&,const Services&,Word entry,Object,Bytes font,Text,
           ntgui_text_draw::State& cache,Result&) noexcept;
}
