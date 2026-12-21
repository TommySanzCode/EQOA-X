#pragma once
#include <cstdint>
namespace eqoa::ntgui_hit {
using Word=std::uint32_t;using Id=Word;
struct Point {std::int32_t x=0,y=0;};
struct Bounds {std::int32_t left=0,top=0,right=0,bottom=0;};
struct Geometry {std::int32_t x=0,y=0,width=0,height=0,bias=0;};
struct Event {std::uint16_t type=0;Point pointer{};};
struct Eligibility {Word shown=0,enabled=0,on_screen=0,deleting=0;std::uint64_t mask=0;};
Bounds bounds(const Geometry&) noexcept;
bool contains(const Bounds&,Word bypass,Point parent_translation,Point pointer) noexcept;
std::int32_t event_mask(std::uint16_t type,std::uint64_t mask) noexcept;
bool pointer_event(std::uint16_t type) noexcept;
bool eligible(const Eligibility&,std::uint16_t type) noexcept;
enum class Status:Word {Ok,InvalidServices,ServiceFailure,ReentrantDispatch};
struct State {Id focused_child=0;Status status=Status::Ok;bool busy=false;};
struct Output {std::int64_t result=0;std::int32_t hit=0;Word released_outside=0;};
// Caller owns widget/capture storage and real event/timer/FIFO services. These
// callbacks are synchronous; no object pointer or callback argument is retained.
// A true callback result means the service ran, not that capture/hit succeeded.
struct Services {
 bool (*hit)(void*,Id,Point,Point,std::int64_t&)=nullptr;
 bool (*is_captured)(void*,Id,std::int64_t&)=nullptr;
 bool (*capture)(void*,Id,std::int64_t&)=nullptr;
 bool (*release)(void*,Id,std::int64_t&)=nullptr;
 bool (*redraw_widget)(void*,Id)=nullptr;
 bool (*redraw_owner)(void*,Id)=nullptr;
 bool (*queue_leave)(void*,Id,Id)=nullptr;
 bool (*dispatch_event)(void*,Id,const Event&,Point,std::int64_t&)=nullptr;
};
// Original151110 leaf route after the parent's eligibility checks. capture_any
// is the parent's source snapshot, not inferred from a hit or a held button.
// Earlier real side effects remain on failure; fault is sticky and output is
// untouched. Reentrant use of this same state is an explicit native boundary.
Status dispatch_leaf(State&,const Services&,void*,Id owner,Id widget,const Event&,
                     Point translation,bool capture_any,Output&) noexcept;
}
