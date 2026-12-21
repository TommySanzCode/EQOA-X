#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_primitive_updates {
using Word=std::uint32_t;using Id=Word;using Value=std::uint64_t;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnsupportedBank,MissingService,ServiceFailure,Reentrant,TraversalLimit};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0,depth=0;bool busy=false;};
class Engine;
struct Services {
 void*user=nullptr;
 // Read-only live class lookup, not the derived object's own table. The
 // resolver may not mutate any control/image bytes or reenter this owner.
 bool(*method)(void*,Id klass,Word slot,Word&entry)=nullptr;
 // Actual inherited Core update or child position/size wrapper. May change
 // image/class bytes; descriptors/controls stay fixed. Args exclude object,
 // preserving original sign-extended coordinate/size words in64-bit registers.
 bool(*invoke)(void*,Engine&,Word entry,Id object,const Value*,std::size_t)=nullptr;
};
class Engine {
public:bool execute(Word entry) noexcept;
private:
 State&s_;const Services&a_;Object o_;
 Engine(State&s,const Services&a,Object o):s_(s),a_(a),o_(o){}
 friend Status run(State&,const Services&,Word,Object) noexcept;
 bool okay()const noexcept;bool fail(Status,Word) noexcept;
 template<class T>T get(std::size_t)const noexcept;
 template<class T>void put(std::size_t,T) noexcept;
 bool bank(Word,Word&) noexcept;bool inherited(Id,Word) noexcept;
 bool external(Word,Id,const Value*,std::size_t) noexcept;
 bool color() noexcept;bool geometry() noexcept;bool children(bool) noexcept;
};
// Original1565f4 Primitive dirty wrapper,1569e0/1569f4 packet RGBA,
//156a58 geometry,1623b8 Button dirty wrapper,1629fc position and162a50 size.
// No frame scheduling, drawing, allocation or successful missing service.
Status run(State&,const Services&,Word entry,Object) noexcept;
}
