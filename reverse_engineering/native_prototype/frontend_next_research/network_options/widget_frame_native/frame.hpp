#pragma once
#include "../live_geometry_native/geometry.hpp"
namespace eqoa::ntgui_widget_frame {
using Word=std::uint32_t;using Id=Word;using Value=std::uint64_t;
using Region=ntgui_live_geometry::Region;using World=ntgui_live_geometry::World;
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnmappedField,MissingService,ServiceFailure,Reentrant,TraversalLimit};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0,depth=0;bool busy=false;};
class Engine;
struct Services {
 void* user=nullptr;
 // Real synchronous virtual method, refresh/deletion or packet submission.
 // Args exclude object. Services may change mapped image bytes but never
 // descriptors/controls. Engine is borrowed only until this callback returns.
 // Calling execute permits bounded nested source dispatch without public-run
 // reentry. A successful callback never substitutes for an unimplemented draw.
 bool(*invoke)(void*,Engine&,Word entry,Id object,const Value*,std::size_t count)=nullptr;
};
class Engine {
public:
 bool execute(Word entry,Id object,Value argument=0) noexcept;
 const State& state()const noexcept{return state_;}
private:
 State& state_;const World& world_;const Services& services_;
 Engine(State&s,const World&w,const Services&a):state_(s),world_(w),services_(a){}
 friend Status run(State&,const World&,const Services&,Word,Id,Value) noexcept;
 bool okay()const noexcept;bool fail(Status,Word) noexcept;
 Word read(Id) noexcept;bool write(Id,Word) noexcept;
 bool external(Word,Id,const Value*,std::size_t) noexcept;
 bool member(Id,Id,bool&) noexcept;
 bool process(Id) noexcept;bool update(Id) noexcept;bool children(Id) noexcept;
 bool shown(Id,bool) noexcept;
};
// Original14c778 process/deferred delete,14c900 dirty dispatch,150054 child
// draw/packet order,14cf88/14cfb8 shown and137320 current-screen visibility.
// Void source calls publish no invented return value. Regions/controls are
// disjoint; unknown fields stop at their first use, retaining completed effects.
// An acyclic traversal must fit64 nested dispatches/256 live list steps and64
// class links. Bounds and native failures are adaptations, not PS2 error codes.
// No virtual paint/update/deletion/refresh or GPU submission is manufactured.
Status run(State&,const World&,const Services&,Word entry,Id object,Value argument=0) noexcept;
}
