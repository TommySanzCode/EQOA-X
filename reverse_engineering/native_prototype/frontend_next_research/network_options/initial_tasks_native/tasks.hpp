#pragma once
#include "../animation_native/animation.hpp"
#include <cstdint>

namespace eqoa::ntgui_tasks {
using Word=std::uint32_t;
constexpr Word capacity=256,record_words=8;
struct Record { Word words[record_words]{}; };
// Caller owns all storage. Initialize once, before registering tasks. Binding
// deliberately leaves inactive record payloads and shared animation locks intact.
struct Storage {
    Record parallel[capacity]{};
    Word count=0,current_serial=0xffffffffu,next_serial=0,pause=0;
};
enum class Status : Word { Ok,Unbound,InvalidServices,InvalidStorage,AlreadyBound,
    ParallelFull,QueueFull,LockFull,InvalidIndex,InvalidLock,ServiceFailure,
    ReentrantDispatch,CallbackDepth,InvalidState };
struct Services {
    // IDs represent original callback addresses. A true service result means the
    // call ran; its signed 64-bit result is separately compared with exactly 1.
    bool (*callback)(void*,Word,Record&,std::int64_t&)=nullptr;
    bool (*release_root_capture)(void*)=nullptr;
    bool (*root_enabled)(void*,bool)=nullptr;
};
void construct(Record&,Word flags,Word initialize,Word update,Word complete) noexcept;
class Scheduler {
public:
    Scheduler()=default;
    Scheduler(const Scheduler&)=delete;
    Scheduler& operator=(const Scheduler&)=delete;
    Status bind(Storage&,eqoa::ntgui_animation::Storage&,Record* queue,
                Word queue_capacity,Services,void*) noexcept;
    Status register_parallel(const Record&,std::int32_t& index) noexcept;
    Status enqueue(const Record&) noexcept; // Original queue 0 only.
    Status finish_parallel(Word index) noexcept;
    Status finish_sequential() noexcept;
    Status tick() noexcept; // Call after the animation pass/reconciliation.
    Status status() const noexcept {return fault_;}
    const Storage* storage() const noexcept {return state_;}
private:
    Storage* state_=nullptr;eqoa::ntgui_animation::Storage* shared_=nullptr;
    Record* queue_=nullptr;Word queue_capacity_=0;Services services_{};void* user_=nullptr;
    Status fault_=Status::Unbound;bool dispatching_=false;Word callback_depth_=0;
    bool fail(Status) noexcept;
    bool accept(bool) noexcept;
    bool acquire(Word&) noexcept;
    bool release(Record&) noexcept;
    bool call(Word,Record&,std::int64_t&) noexcept;
    bool finish_p(Word) noexcept;
    bool finish_q() noexcept;
    bool step_p(Word) noexcept;
    bool step_q() noexcept;
};
}
