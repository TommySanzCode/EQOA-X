#pragma once
#include "../text_layout_native/text.hpp"
namespace eqoa::ntgui_text_draw {
using Bytes=network_font_native::Bytes;
enum class Status:uint32_t { Ok, NoDraw, InvalidOwnedInput, UnsupportedState,
    UnsupportedRequest, MeasurementBoundary };
// Explicit live owner state. Do not infer effective scale from cached scale:
// the original initial cached value and configured font scale can differ.
// x/y retain the last prepared integer request pen. Actual glyph drawing may
// subsequently advance a separate fractional font cursor, outside this slice.
struct State { float cached_scale=0,effective_scale=1;int32_t cached_spacing=0,pixel_spacing=0;int32_t x=0,y=0; };
struct Request { float scale=1;int32_t x=0,y=0,spacing=0;uint32_t begin=0,count=0x7fffffff; };
struct Plan {
    const uint8_t* data=nullptr;uint32_t bytes=0;
    float scale=1;int32_t pixel_spacing=0,x=0,y=0;
};
// Produces an immutable equivalent of the source's temporary byte terminator.
// It does not validate/normalize UTF8 or emit glyphs, packets or focus events.
// NoDraw and all failures leave state/output untouched. Source count0 and
// 7ffffffe/7fffffff mean no cut. Positive bounded cuts may split a UTF8 sequence.
Status prepare(State& state,Bytes text,const Request& request,Plan& output);
// Whole-string measurement with the shared live cache. This resolves the
// draw-floor versus measure-trunc spacing difference at negative odd values.
// Unsupported measurement input is an explicit boundary, with no state commit.
Status measure(State& state,Bytes font,Bytes text,float scale,int32_t spacing,ntgui_text::Measure& output);
}
