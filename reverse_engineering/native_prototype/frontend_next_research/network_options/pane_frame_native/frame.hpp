#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_pane_frame {
using Word=std::uint32_t;using Id=Word;using Value=std::uint64_t;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnsupportedBank,MissingService,ServiceFailure,Reentrant,TraversalLimit};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0,depth=0;bool busy=false;};
class Engine;
struct Services {
 void*user=nullptr;
 // Read-only class lookup; cannot mutate/reenter owner.
 bool(*method)(void*,Id klass,Word slot,Word&entry)=nullptr;
 // Actual inherited owner,167e6c colors,169950 geometry or171828 submission.
 // Image/class bytes may change. Controls/descriptors stay fixed. No retained
 // object pointers or async use of borrowed packet storage is allowed here.
 bool(*invoke)(void*,Engine&,Word entry,Id object)=nullptr;
};
class Engine {
public:bool execute(Word entry) noexcept;
private:
 State&s_;const Services&a_;Object o_;
 Engine(State&s,const Services&a,Object o):s_(s),a_(a),o_(o){}
 friend Status run(State&,const Services&,Word,Object) noexcept;
 bool okay()const noexcept;bool fail(Status,Word) noexcept;
 template<class T>T get(Word)const noexcept;template<class T>void put(Word,T) noexcept;
 bool bank(Word,Word&) noexcept;bool inherited(Word) noexcept;bool external(Word,Id) noexcept;
 bool draw() noexcept;bool blend(Word) noexcept;
};
//1669c8 draw,166bac dirty pipeline,167ba0 and four blend writers. Does not
// implement color/geometry leaves or invent their successful completion.
Status run(State&,const Services&,Word entry,Object) noexcept;
}
