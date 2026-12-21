#pragma once
#include "../live_geometry_native/geometry.hpp"
namespace eqoa::ntgui_widget_draw {
using Word=std::uint32_t;using Id=Word;using Value=std::uint64_t;
using Region=ntgui_live_geometry::Region;using World=ntgui_live_geometry::World;
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnmappedField,MissingService,ServiceFailure,Reentrant,TraversalLimit,UnsupportedBank};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0,depth=0;bool busy=false;};
class Engine;
struct Services {
 void*user=nullptr;
 // Real virtual paint, child traversal or packet submission. Args exclude object.
 // May mutate mapped bytes. Use borrowed Engine.execute for nested drawing.
 bool(*invoke)(void*,Engine&,Word entry,Id object,const Value*,std::size_t)=nullptr;
 // Original151524 with exactly one initialized payload word. The original
 // remaining stack bytes are unspecified and are not manufactured as zeroes.
 bool(*callbacks)(void*,Engine&,Id head,Id object,Word payload)=nullptr;
};
class Engine {
public:
 bool execute(Word entry,Id object) noexcept;
private:
 State&s_;const World&w_;const Services&a_;
 Engine(State&s,const World&w,const Services&a):s_(s),w_(w),a_(a){}
 friend Status run(State&,const World&,const Services&,Word,Id) noexcept;
 bool okay()const noexcept;bool fail(Status,Word) noexcept;
 template<class T>T get(Id) noexcept;
 template<class T>bool put(Id,T) noexcept;
 bool external(Word,Id,const Value*,std::size_t) noexcept;
 bool callback(Id,Id,Word) noexcept;
 bool context(Id) noexcept;bool core(Id,bool) noexcept;bool composite(Id,bool) noexcept;
};
// Source14d5bc/14d678 Core,14fcfc/14fd98 Composite and1507ec active context.
// Complete actual service implementations are mandatory when reached. No
// renderer, callback, child frame or successful packet submission is fabricated.
Status run(State&,const World&,const Services&,Word entry,Id object) noexcept;
}
