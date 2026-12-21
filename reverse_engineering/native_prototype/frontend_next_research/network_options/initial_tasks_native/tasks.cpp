#include "tasks.hpp"
#include <cstddef>

namespace eqoa::ntgui_tasks {
void construct(Record& r,Word flags,Word initialize,Word update,Word complete) noexcept {
    r.words[7]=complete;r.words[0]=flags;r.words[5]=initialize;r.words[6]=update;
    r.words[2]=0;r.words[4]=0; // Original leaves words 1 and 3 untouched.
}
bool Scheduler::fail(Status s) noexcept {
    if(fault_==Status::Ok)fault_=s;
    return false;
}
bool Scheduler::accept(bool result) noexcept {
    if(fault_!=Status::Ok)return false;
    return result||fail(Status::ServiceFailure);
}
Status Scheduler::bind(Storage& state,eqoa::ntgui_animation::Storage& shared,
        Record* queue,Word queue_capacity,Services services,void* user) noexcept {
    if(state_){fail(Status::AlreadyBound);return fault_;}
    if(!queue||queue_capacity<10||queue_capacity>0x03ffffffu){fault_=Status::InvalidStorage;return fault_;}
    if(!services.callback||!services.release_root_capture||!services.root_enabled){
        fault_=Status::InvalidServices;return fault_;
    }
    // An overlapping queue would make source copies/removal undefined.
    const auto q=reinterpret_cast<std::uintptr_t>(queue);
    const auto n=std::size_t(queue_capacity)*sizeof(Record);
    const auto a=reinterpret_cast<std::uintptr_t>(&state),b=reinterpret_cast<std::uintptr_t>(&shared);
    if(q+n<q||(q<a+sizeof(state)&&a<q+n)||(q<b+sizeof(shared)&&b<q+n)){
        fault_=Status::InvalidStorage;return fault_;
    }
    state_=&state;shared_=&shared;queue_=queue;queue_capacity_=queue_capacity;
    services_=services;user_=user;fault_=Status::Ok;
    for(Word i=capacity;i>0;--i)state.parallel[i-1].words[6]=0;
    state.count=0;state.current_serial=0xffffffffu;state.next_serial=0;state.pause=0;
    return fault_;
}
bool Scheduler::acquire(Word& lock) noexcept {
    lock=0xffffffffu;
    for(Word i=0;i<capacity;++i)if(shared_->locks[i]==0){
        shared_->locks[i]=1;lock=i;
        if(!shared_->blocked){
            if(callback_depth_==8)return fail(Status::CallbackDepth);
            ++callback_depth_;
            const bool captured=services_.release_root_capture(user_);
            --callback_depth_;
            if(!accept(captured))return false;
            ++callback_depth_;
            const bool enabled=services_.root_enabled(user_,false);
            --callback_depth_;
            if(!accept(enabled))return false;
            shared_->blocked=1;
        }
        return true;
    }
    // Original returns ambiguous index 0 when full. No fabricated ownership.
    return fail(Status::LockFull);
}
bool Scheduler::call(Word id,Record& record,std::int64_t& result) noexcept {
    if(!id)return true;
    if(callback_depth_==8)return fail(Status::CallbackDepth);
    ++callback_depth_;
    const bool ok=services_.callback(user_,id,record,result);
    --callback_depth_;
    return accept(ok);
}
Status Scheduler::register_parallel(const Record& record,std::int32_t& index) noexcept {
    index=-1;if(fault_!=Status::Ok)return fault_;
    Word chosen=capacity;
    for(Word i=0;i<capacity;++i)if(!state_->parallel[i].words[6]){chosen=i;break;}
    if(chosen==capacity){fail(Status::ParallelFull);return fault_;}
    Record copy=record;copy.words[1]=0xffffffffu;
    if((copy.words[0]&1)&&!acquire(copy.words[1]))return fault_;
    state_->parallel[chosen]=copy;
    std::int64_t ignored=0;
    if(call(state_->parallel[chosen].words[5],state_->parallel[chosen],ignored))index=static_cast<std::int32_t>(chosen);
    return fault_;
}
Status Scheduler::enqueue(const Record& record) noexcept {
    if(fault_!=Status::Ok)return fault_;
    if(state_->count>=queue_capacity_){fail(Status::QueueFull);return fault_;}
    if(state_->next_serial>999){fail(Status::InvalidState);return fault_;}
    Record copy=record;copy.words[1]=0xffffffffu;
    if((copy.words[0]&1)&&!acquire(copy.words[1]))return fault_;
    // Acquiring can invoke root hooks that legitimately enqueue another task.
    // Preserve those real effects but never write past borrowed queue storage.
    if(state_->count>=queue_capacity_){fail(Status::QueueFull);return fault_;}
    if(state_->next_serial>999){fail(Status::InvalidState);return fault_;}
    copy.words[3]=state_->next_serial;
    if(++state_->next_serial>999)state_->next_serial=0;
    queue_[state_->count++]=copy;
    return fault_;
}
bool Scheduler::release(Record& record) noexcept {
    const Word lock=record.words[1];
    if(!(lock&0x80000000u)){
        if(lock>=capacity)return fail(Status::InvalidLock);
        shared_->locks[lock]=0;record.words[1]=0xffffffffu;
    }
    return true;
}
bool Scheduler::finish_p(Word index) noexcept {
    Record& r=state_->parallel[index];std::int64_t ignored=0;
    if(!call(r.words[7],r,ignored)||!release(r))return false;
    r.words[6]=0;return true;
}
bool Scheduler::finish_q() noexcept {
    Record& r=queue_[0];std::int64_t ignored=0;
    if(!call(r.words[7],r,ignored)||!release(r))return false;
    for(Word i=1;i<state_->count;++i)queue_[i-1]=queue_[i];
    --state_->count;return true;
}
Status Scheduler::finish_parallel(Word index) noexcept {
    if(fault_!=Status::Ok)return fault_;
    if(dispatching_||callback_depth_){fail(Status::ReentrantDispatch);return fault_;}
    if(index>=capacity){fail(Status::InvalidIndex);return fault_;}
    finish_p(index);return fault_;
}
Status Scheduler::finish_sequential() noexcept {
    if(fault_!=Status::Ok)return fault_;
    if(dispatching_||callback_depth_){fail(Status::ReentrantDispatch);return fault_;}
    if(!state_->count){fail(Status::InvalidIndex);return fault_;}
    finish_q();return fault_;
}
bool Scheduler::step_p(Word index) noexcept {
    Record& r=state_->parallel[index];const Word update=r.words[6];++r.words[4];
    std::int64_t result=0;
    if(update&&!call(update,r,result))return false;
    return !update||result!=1||finish_p(index);
}
bool Scheduler::step_q() noexcept {
    if(!state_->count){state_->current_serial=0xffffffffu;return true;}
    Record& r=queue_[0];++r.words[4];std::int64_t result=0;
    if(r.words[3]!=state_->current_serial){
        const Word initialize=r.words[5];state_->current_serial=r.words[3];
        if(!call(initialize,r,result))return false;
    }
    const Word update=r.words[6];result=0;
    if(update&&!call(update,r,result))return false;
    return !update||result!=1||finish_q();
}
Status Scheduler::tick() noexcept {
    if(fault_!=Status::Ok)return fault_;
    if(dispatching_||callback_depth_){fail(Status::ReentrantDispatch);return fault_;}
    if(state_->count>queue_capacity_){fail(Status::InvalidState);return fault_;}
    if(state_->pause)return fault_;
    dispatching_=true;
    for(Word i=0;i<capacity&&fault_==Status::Ok;++i)if(state_->parallel[i].words[6])step_p(i);
    if(fault_==Status::Ok)step_q();
    dispatching_=false;return fault_;
}
}
