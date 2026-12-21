#pragma once
#include "../hit_dispatch_contract/native/hit.hpp"
namespace eqoa::ntgui_hierarchy {
using Word=std::uint32_t;using Id=Word;using Point=ntgui_hit::Point;using Event=ntgui_hit::Event;
enum class Status:Word {Ok,InvalidStorage,InvalidService,ServiceFailure,InvalidId,InvalidLink,InvalidRoot,DepthExceeded,Cycle,Reentrant,LeafFailure};
struct Widget {
 Id id=0,parent=0,cached_root=0;Word composite=0;
 ntgui_hit::Geometry geometry{};ntgui_hit::Bounds rectangle{};Word hit_bypass=0,external_hit=0;
 ntgui_hit::Eligibility eligibility{};Word non_pointer=0,suppress_base=0,first_link=0;
 ntgui_hit::State focus{};
};
// Link IDs are one-based array positions. Zero is the owner's list sentinel.
// IDs/lifetimes/class membership and storage remain fixed while callbacks may
// change live eligibility/geometry/focus fields and links. They must not mutate
// Storage, traversal/scratch, State
// status/busy, or the leaf adapter's busy/status words. Queue use is exclusive
// for this synchronous call; its later consumption does not simulate timers.
struct Link {Word active=0,next=0;Id widget=0;};
struct Record {Word words[10]{};};
struct Queue {Record records[100];Word head=0,tail=0,count=0,x=0,y=0,extra=0;};
struct State {Status status=Status::Ok;bool busy=false;Id capture=0;Word clock=0;};
struct Frame {Id owner=0;Point translation{};Word cursor=0,visited=0,phase=0;bool capture_any=false,pointer=false;};
struct Storage {
 Widget* widgets=nullptr;Word widget_count=0;Link* links=nullptr;Word link_count=0;
 Frame* frames=nullptr;Word frame_capacity=0;Id* focus_scratch=nullptr;Word focus_capacity=0;
 Queue* queue=nullptr;State* state=nullptr;Id root=0;
};
struct Services {
 void* user=nullptr;
 bool (*hit)(void*,Id,Point,Point,std::int64_t&)=nullptr; // Only external_hit widgets.
 bool (*redraw)(void*,Id)=nullptr;
 bool (*capture_notify)(void*,Id)=nullptr;
 bool (*release_notify)(void*,Id)=nullptr;
 bool (*leaf_event)(void*,Id,const Event&,Point,std::int64_t&)=nullptr;
 bool (*base_event)(void*,Id,const Event&,Point,std::int64_t&)=nullptr;
};
// Exact source150d78 composite traversal. Known class membership is supplied in
// Widget.composite; event overrides and core/button timers are real services.
// Tree/list/queue side effects survive a sticky native failure. Result is only
// published on success. Reentry is rejected; no hierarchy memory is allocated.
Status dispatch(Storage&,const Services&,Id composite,const Event&,Point,std::int64_t& result) noexcept;
// Original151c9c returns a borrowed slot and advances the finite FIFO. Its
// unused words and dequeued slot are retained. Full append drops are original.
Status pop(Storage&,const Record*& record) noexcept;
}
