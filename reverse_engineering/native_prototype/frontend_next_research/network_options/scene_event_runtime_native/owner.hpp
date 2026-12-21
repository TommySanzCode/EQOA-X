#pragma once
#include "callbacks.hpp"
#include "../scene_bitmap_runtime_native/runtime.hpp"
#include "../core_events_native/events.hpp"
#include "../canonical_timers_native/timers.hpp"
namespace eqoa::ntgui_scene_events {
namespace retained=ntgui_scene_bitmap;
enum class Status:Word {Ok,InvalidBinding,AlreadyBound,InvalidArgument,UnmappedField,UnknownObject,UnsupportedMethod,MissingService,ServiceFailure,GeometryFailure,CoreFailure,TimerFailure,CallbackFailure,DepthExceeded,Reentrant};
struct Payload {Word*data=nullptr;std::size_t words=0;};
struct Services {
 void*user=nullptr;
 // Actual shared allocator/ownership services. Returned32-byte allocations
 // reside in the same retained arena, with storage.arena_used kept current.
 // The complete11b6f0/11b728 wrappers retain shared accounting, not a fake
 // timer-local count. Real callback allocations are recognized by live too.
 bool(*live)(void*,Id,bool&)=nullptr;
 bool(*allocate)(void*,Word,Id&)=nullptr;
 bool(*release)(void*,Id)=nullptr;
 bool(*allocation_error)(void*,Id)=nullptr;
 // Execute a recovered registered application action. The finite known
 // payload remains shared across this list's callbacks and may be modified.
 // Unknown actions must fail; no uninitialized original stack bytes exist.
 bool(*action)(void*,Id function,Value widget,Value userdata,Payload)=nullptr;
};
class Owner {
public:
 Status bind(retained::Runtime&,retained::Storage&,const Services&) noexcept;
 // Original live class+bc on an actual widget, using a canonical40-byte FIFO
 // record ID. This is event delivery, not a fabricated hardware pad path.
 Status event(Id object,Id record,Value x,Value y,Value&source_result) noexcept;
 // Real151bd8 on an actual ApplicationShell's event queue. The caller owns
 // the real NTGUI clock at geometry_globals[10]; no units/cadence invented.
 Status advance(Id root) noexcept;
 // Actual151524 on canonical registered nodes, with precisely the initialized
 // payload words supplied by the recovered caller. No missing action succeeds.
 Status callbacks(Id head,Id object,const Word*known_payload,std::size_t words) noexcept;
 // Recovered service/hook entries; undefined original return registers are
 // not published. Unsupported handlers stop at their actual entry.
 Status execute(Word entry,Id object,const Value*args,std::size_t count,Value&source_result) noexcept;
 Status status()const noexcept{return status_;}
 Word failed_entry()const noexcept{return failed_entry_;}
 const ntgui_canonical_timers::State&timer_state()const noexcept{return timers_;}
 const CallbackState&callback_state()const noexcept{return callbacks_;}
private:
 retained::Runtime*runtime_=nullptr;retained::Storage*storage_=nullptr;Services services_{};
 Status status_=Status::Ok;Word failed_entry_=0,depth_=0,payload_depth_=0,resource_depth_=0;
 Region regions_[27]{};World world_{};
 ntgui_canonical_timers::State timers_{};CallbackState callbacks_{};
 struct PayloadFrame {Word data[4]{};std::size_t count=0;};PayloadFrame payloads_[16]{};
 bool fail(Status,Word);bool outside(const void*,std::size_t);void budget();std::uint8_t*field(Id,std::size_t);Word read(Id);bool write(Id,Word);bool wide(Id,Value);
 bool known(Id);bool geometry(Word,Id,Word,Word&);bool member(Id,Word,bool&);bool root(Id,Id&);
 bool dispatch(Word,Id,const Value*,std::size_t,Value&,bool&);
 bool list(Id,Id,const Word*,std::size_t);bool timer(Word,Id,const ntgui_canonical_timers::Arguments&,Word&);
 bool resource_live(Id,bool&);bool resource_allocate(Word,Id&);bool resource_release(Id);bool resource_error(Id);
 static bool core_invoke(void*,Word,Value,const Value*,std::size_t,Value&);
 static bool core_callbacks(void*,Id,Id,const Word*,std::size_t);
 static bool live_cb(void*,Id,bool&);static bool allocate_cb(void*,Word,Id&);static bool release_cb(void*,Id);static bool error_cb(void*,Id);
 static bool timer_call(void*,Id,Value,Value,Id);
 static bool callback_call(void*,Id,Value,Value,Value);
};
}
