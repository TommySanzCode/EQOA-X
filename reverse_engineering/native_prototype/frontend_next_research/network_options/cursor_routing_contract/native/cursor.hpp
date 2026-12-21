#pragma once
#include <cstdint>
// Bounded source-backed arithmetic/phase adapter only. No focus or hit-test API.
namespace eqoa::ntgui_cursor {
using Word=std::uint32_t;using Signed=std::int32_t;
struct Geometry {Word x,y,width,height;}; // Original 12.4 coordinate words.
struct State {Word deferred=0,pending=0,target_x=0,target_y=0;};
struct Motion {Word dx=0,dy=0,wheel=0,primary=0;};
enum class Result:Word {NoRequest=0,Blocked=1,Suppressed=2,Scheduled=3,MissingGeometry=4};
inline Signed signed_word(Word value) noexcept {
    return value<=0x7fffffffu?static_cast<Signed>(value):-1-static_cast<Signed>(~value);
}
inline Word half(Word value) noexcept {
    // Explicit sign extension; avoids implementation-defined signed right shift.
    return (value>>1)|(value&0x80000000u);
}
inline Result consume(State&state,bool blocked,bool eligible,const Geometry*geometry) noexcept {
    if(blocked)return Result::Blocked;
    if(!state.deferred)return Result::NoRequest;
    if(!eligible){state.deferred=0;return Result::Suppressed;}
    // Authored native service boundary: preserve state if required geometry is
    // absent. Original valid-widget fixtures do not define pointer failure.
    if(!geometry)return Result::MissingGeometry;
    state.target_x=geometry->x+half(geometry->width);
    state.target_y=geometry->y+half(geometry->height);
    state.pending=1;state.deferred=0;return Result::Scheduled;
}
inline bool motion(State&state,Word current_x,Word current_y,bool primary,Motion&out) noexcept {
    if(!state.pending)return false;
    if(current_x-state.target_x+1u<3u&&current_y-state.target_y+1u<3u)state.pending=0;
    out={state.target_x-current_x,state.target_y-current_y,0,primary?1u:0u};
    return true;
}
// Caller order is critical: submit this frame's motion first, then consume its
// deferred widget. Only the later original widget/event path decides focus.
}
