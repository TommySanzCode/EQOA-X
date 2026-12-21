#pragma once
#include <cstdint>

namespace eqoa::ntgui_animation {
constexpr std::uint32_t capacity=256,record_words=45;
struct Record { std::uint32_t words[record_words]{}; };
struct Geometry { std::int32_t x=0,y=0,width=0,height=0; }; // Original 12.4 units.
struct Property { std::uint32_t key=0; std::int32_t value=0; };
// Caller owns this 46KB object in static/heap storage, never on the Xbox stack.
struct Storage { Record records[capacity]{}; std::uint8_t locks[capacity]{}; std::uint32_t blocked=0; };
enum class Status : std::uint32_t { Ok,Unbound,InvalidServices,InvalidRecord,Full,LockFull,InvalidState,ServiceFailure,ReentrantTick,AlreadyBound };
struct Services {
    bool (*geometry)(void*,std::uint32_t,Geometry&)=nullptr;
    bool (*properties)(void*,std::uint32_t,const Property*,std::uint32_t)=nullptr;
    bool (*callback)(void*,std::uint32_t,std::uint32_t,Record&)=nullptr;
    bool (*release_root_capture)(void*)=nullptr;
    bool (*root_enabled)(void*,bool)=nullptr;
};
// Allocates nothing. Borrowed storage/services remain live until the last call.
// Callbacks may enqueue another record. They may not recursively tick/reset.
class Pool {
public:
    Pool()=default;
    Pool(const Pool&)=delete;
    Pool& operator=(const Pool&)=delete;
    Status bind(Storage&,Services,void*) noexcept;
    Status enqueue(const Record&,std::int32_t& index) noexcept;
    Status tick() noexcept;
    Status status() const noexcept {return fault_;}
    const Storage* storage() const noexcept {return storage_;}
private:
    Storage* storage_=nullptr;Services services_{};void* user_=nullptr;
    Status fault_=Status::Unbound;bool ticking_=false;
    bool fail(Status) noexcept;
    bool block() noexcept;
    bool callback(std::uint32_t,std::uint32_t,Record&) noexcept;
    bool finish(std::uint32_t) noexcept;
    bool preempt(std::uint32_t,std::uint32_t,std::int32_t,bool&) noexcept;
    bool step(std::uint32_t) noexcept;
};
// Caller supplies all opaque callback/payload IDs explicitly afterward.
Record make_record(std::uint32_t target,std::uint32_t flags,std::int32_t delay,
    std::int32_t duration,std::int32_t priority,std::int32_t x,std::int32_t y,
    std::int32_t right,std::int32_t bottom) noexcept;
// Bounded original 0x11c7c8 arithmetic; caller applies ordered widget/state effects.
bool fade(std::int32_t elapsed,std::int32_t duration,std::int32_t& screen,
    std::int32_t& shared) noexcept;
}
