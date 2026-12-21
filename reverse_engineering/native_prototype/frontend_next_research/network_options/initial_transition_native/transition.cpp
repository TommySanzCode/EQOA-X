#include "transition.hpp"
namespace eqoa::ntgui_initial_transition {
namespace a=ntgui_animation;
namespace {struct Updating {bool& flag;explicit Updating(bool& f):flag(f){flag=true;}~Updating(){flag=false;}};}
bool Transition::fail(Status s) noexcept {if(status_==Status::Ok)status_=s;return false;}
bool Transition::accept(bool success) noexcept {return status_==Status::Ok&&(success||fail(Status::ServiceFailure));}
Status Transition::bind(a::Pool& pool,Ids ids,Services services,void* user,U flags) noexcept {
    if(pool_)return Status::AlreadyBound;
    U unique[10]={ids.screen,ids.sidebar,ids.labels[0],ids.labels[1],ids.labels[2],ids.labels[3],ids.rows[0],ids.rows[1],ids.rows[2],ids.rows[3]};
    for(U i=0;i<10;++i){if(!unique[i])return Status::InvalidBinding;for(U j=0;j<i;++j)if(unique[i]==unique[j])return Status::InvalidBinding;}
    if(pool.status()!=a::Status::Ok||!services.reset_controls||!services.shared_fade||!services.opacity||!services.show||
       !services.config||!services.audio||!services.task||!services.device||!services.erase_setting||!services.footer||
       !services.selection)return Status::InvalidBinding;
    pool_=&pool;ids_=ids;services_=services;user_=user;flags_=flags;status_=Status::Ok;return status_;
}
bool Transition::emit(const a::Record& record) noexcept {
    I index=-1;
    if(pool_->enqueue(record,index)!=a::Status::Ok)return fail(Status::AnimationFailure);
    return true;
}
bool Transition::rectangle(U target,U flags,I delay,I duration,I x,I y,I right,I bottom) noexcept {
    const auto record=a::make_record(target,flags,delay,duration,0,x,y,right,bottom);
    return emit(record);
}
Status Transition::begin() noexcept {
    if(!pool_)return Status::Unbound;
    if(status_!=Status::Ok)return status_;
    if(started_)return Status::AlreadyStarted;
    const auto* storage=pool_->storage();
    if(!storage||storage->blocked)return Status::UnsupportedPool;
    for(const auto& r:storage->records)if(r.words[0])return Status::UnsupportedPool;
    for(auto lock:storage->locks)if(lock)return Status::UnsupportedPool;
    started_=true;
    Updating operation(updating_);
    if(!accept(services_.reset_controls(user_))||!accept(services_.shared_fade(user_,0,0)))return status_;
    if(!rectangle(ids_.screen,9,0,1,0,75,0,0))return status_;
    auto fade=a::make_record(ids_.screen,8,2,30,0,0,0,0,0);
    fade.words[32]=1;fade.words[33]=0;fade.words[42]=0x104dd8;fade.words[43]=0x11c7c8;fade.words[44]=0x11c788;
    if(!emit(fade))return status_;
    if(!accept(services_.opacity(user_,ids_.screen,0)))return status_;
    state_.selected=0;
    if(!rectangle(ids_.sidebar,11,20,10,10,85,10,111))return status_;
    for(U i=0;i<4;++i)if(!rectangle(ids_.labels[i],11,0,1,16,20,336,20))return status_;
    I first=0,second=0;
    if(!accept(services_.config(user_,2,first))||!accept(services_.config(user_,3,second))||!accept(services_.audio(user_,0,first,second,0)))return status_;
    return status_;
}
Status Transition::tick() noexcept {
    if(status_!=Status::Ok)return status_;
    if(!started_)return Status::NotStarted;
    if(updating_){fail(Status::ReentrantTick);return status_;}
    updating_=true;const auto result=pool_->tick();updating_=false;
    if(result!=a::Status::Ok)fail(Status::AnimationFailure);
    return status_;
}
bool Transition::row(U index) noexcept {
    if(index>=4)return fail(Status::InvalidCallback);
    auto r=a::make_record(ids_.labels[index],11,2,6,0,16,6,336,34);
    if(index<3){r.words[32]=index+1;r.words[43]=0x136fe0;}
    else r.words[44]=0x137030;
    return emit(r);
}
bool Transition::complete_fade() noexcept {
    U task=0;
    if(!accept(services_.task(user_,0x137530,task)))return false;
    state_.task=task;
    if(!row(0))return false;
    I device=0;
    if(!accept(services_.device(user_,device)))return false;
    state_.allow=device>=0||!(flags_&2)?1:0;
    if((flags_&6)==6&&!accept(services_.erase_setting(user_,0x4fc748)))return false;
    state_.busy=0;
    if(!accept(services_.show(user_,ids_.sidebar)))return false;
    for(auto footer:ids_.footer)if(footer&&!accept(services_.footer(user_,footer)))return false;
    return true;
}
bool Transition::callback(U id,U target,a::Record& r) noexcept {
    if(status_!=Status::Ok)return false;
    if(dispatching_)return fail(Status::InvalidCallback);
    dispatching_=true;const bool result=dispatch(id,target,r);dispatching_=false;
    return result&&status_==Status::Ok;
}
bool Transition::dispatch(U id,U target,a::Record& r) noexcept {
    if(!pool_||!started_)return fail(Status::InvalidCallback);
    if(id==0x104dd8) {
        if(target!=ids_.screen)return fail(Status::InvalidCallback);
        return accept(services_.show(user_,target));
    }
    if(id==0x11c7c8) {
        I screen=0,shared=0;
        if(target!=ids_.screen||r.words[33]!=0||!a::fade(static_cast<I>(r.words[7]),static_cast<I>(r.words[3]),screen,shared))return fail(Status::InvalidCallback);
        // State0 has no opacity callback; begin clears both shared fade targets.
        return accept(services_.opacity(user_,target,screen));
    }
    if(id==0x11c788) {
        if(target!=ids_.screen)return fail(Status::InvalidCallback);
        return complete_fade();
    }
    if(id==0x136fe0) {
        if(r.words[32]<1||r.words[32]>3||target!=ids_.labels[r.words[32]-1])return fail(Status::InvalidCallback);
        if(r.words[7]>2){if(!row(r.words[32]))return false;r.words[43]=0;}
        return true;
    }
    if(id==0x137030) {
        if(target!=ids_.labels[3])return fail(Status::InvalidCallback);
        U selected=0;
        if(!accept(services_.selection(user_,selected)))return false;
        if(selected>=4)return fail(Status::InvalidSelection);
        state_.selected=state_.deferred=ids_.rows[selected];
        return true;
    }
    return fail(Status::InvalidCallback);
}
}
