#include "animation.hpp"
#include <cstring>
namespace eqoa::ntgui_animation {
namespace {
using U=std::uint32_t;using I=std::int32_t;
I signed_bits(U value) noexcept {I result;std::memcpy(&result,&value,4);return result;}
U bits(I value) noexcept {return static_cast<U>(value);}
I add(I a,I b) noexcept {return signed_bits(bits(a)+bits(b));}
I sub(I a,I b) noexcept {return signed_bits(bits(a)-bits(b));}
I interpolate(U start,U end,I elapsed,I duration) noexcept {
    // R5900 MULT/ADDU retain low 32 product/sum bits before signed division.
    const I numerator=signed_bits(end*bits(elapsed)+start*bits(sub(duration,elapsed)));
    return numerator/duration; // duration is validated positive at enqueue/start.
}
bool arithmetic(const Record& r) noexcept {
    if(r.words[1]&3)return true;
    for(U i=17;i<22;++i)if(r.words[i])return true;
    return false;
}
bool valid(const Record& r) noexcept {
    return r.words[0]&&signed_bits(r.words[2])>=0&&signed_bits(r.words[3])>=0&&
        (!arithmetic(r)||r.words[3]!=0);
}
}
bool Pool::fail(Status status) noexcept {fault_=status;return false;}
Status Pool::bind(Storage& storage,Services services,void* user) noexcept {
    if(ticking_)return Status::ReentrantTick;
    if(storage_)return Status::AlreadyBound;
    if(!services.geometry||!services.properties||!services.callback||
        !services.release_root_capture||!services.root_enabled)return Status::InvalidServices;
    storage_=&storage;services_=services;user_=user;fault_=Status::Ok;
    // Source initialization clears active targets and the input-lock array.
    for(auto& r:storage.records)r.words[0]=0;
    for(auto& l:storage.locks)l=0;
    storage.blocked=0;return fault_;
}
bool Pool::block() noexcept {
    if(!storage_->blocked) {
        if(!services_.release_root_capture(user_)||!services_.root_enabled(user_,false))return fail(Status::ServiceFailure);
        storage_->blocked=1;
    }
    return true;
}
Status Pool::enqueue(const Record& input,I& index) noexcept {
    if(!storage_)return Status::Unbound;
    if(fault_!=Status::Ok)return fault_;
    if(!valid(input))return Status::InvalidRecord;
    U slot=capacity;
    for(U i=0;i<capacity;++i)if(!storage_->records[i].words[0]){slot=i;break;}
    if(slot==capacity)return Status::Full;
    Record copy=input;auto* w=copy.words;
    if(w[1]&4) {
        Geometry g;
        if(!services_.geometry(user_,w[0],g)){fail(Status::ServiceFailure);return fault_;}
        w[13]+=bits(g.x);w[14]+=bits(g.y);w[15]+=bits(add(g.x,g.width));w[16]+=bits(add(g.y,g.height));
    }
    w[6]=w[7]=0;w[12]=0xffffffffu;
    if(w[1]&8) {
        U lock=capacity;for(U i=0;i<capacity;++i)if(!storage_->locks[i]){lock=i;break;}
        if(lock==capacity)return Status::LockFull; // Source ambiguously returns 0; never reuse an owned lock.
        storage_->locks[lock]=1;w[12]=lock;
        if(!block())return fault_;
    }
    storage_->records[slot]=copy;index=static_cast<I>(slot);return Status::Ok;
}
bool Pool::callback(U id,U target,Record& r) noexcept {
    if(id&&!services_.callback(user_,id,target,r))return fail(Status::ServiceFailure);
    return fault_==Status::Ok;
}
bool Pool::finish(U index) noexcept {
    auto& r=storage_->records[index];auto* w=r.words;
    if(!callback(w[44],w[0],r))return false;
    if(signed_bits(w[12])>=0) {
        if(w[12]>=capacity)return fail(Status::InvalidState);
        storage_->locks[w[12]]=0;w[12]=0xffffffffu;
    }
    w[0]=0;return true;
}
bool Pool::preempt(U target,U skip,I priority,bool& proceed) noexcept {
    proceed=true;
    for(U i=0;i<capacity;++i) {
        const auto* w=storage_->records[i].words;
        if(w[0]!=target||i==skip||signed_bits(w[2])>signed_bits(w[6]))continue;
        if(signed_bits(w[4])<priority){proceed=false;return true;}
        if(!finish(i))return false;
    }
    return true;
}
bool Pool::step(U index) noexcept {
    auto& r=storage_->records[index];auto* w=r.words;const U target=w[0];
    const I clock=signed_bits(w[6]),delay=signed_bits(w[2]);
    if(clock<delay){++w[6];return true;}
    if(clock==delay) {
        Geometry g;if(!services_.geometry(user_,target,g))return fail(Status::ServiceFailure);
        w[8]=bits(g.x);w[9]=bits(g.y);w[10]=bits(add(g.x,g.width));w[11]=bits(add(g.y,g.height));
        bool proceed;
        if(!preempt(target,index,signed_bits(w[4]),proceed))return false;
        if(!proceed)return finish(index);
        if(!callback(w[42],w[0],r))return false;
        ++w[6];
    }
    const I t=signed_bits(w[7]),d=signed_bits(w[3]);
    if(t>d)return finish(index);
    if(t<0||d<0||(arithmetic(r)&&!d))return fail(Status::InvalidState);
    Property properties[9];U count=0;
    if(w[1]&1) {
        properties[count++]={9,interpolate(w[8],w[13],t,d)};
        properties[count++]={11,interpolate(w[9],w[14],t,d)};
    }
    if(w[1]&2) {
        properties[count++]={14,sub(interpolate(w[10],w[15],t,d),interpolate(w[8],w[13],t,d))};
        properties[count++]={16,sub(interpolate(w[11],w[16],t,d),interpolate(w[9],w[14],t,d))};
    }
    for(U j=0;j<5;++j)if(w[17+j])properties[count++]={w[17+j],interpolate(w[22+j],w[27+j],t,d)};
    if(count&&!services_.properties(user_,target,properties,count))return fail(Status::ServiceFailure);
    if(!callback(w[43],target,r))return false;
    ++w[7];
    return signed_bits(w[7])<=signed_bits(w[3])||finish(index);
}
Status Pool::tick() noexcept {
    if(!storage_)return Status::Unbound;
    if(ticking_)return Status::ReentrantTick;
    if(fault_!=Status::Ok)return fault_;
    ticking_=true;
    for(U i=0;i<capacity;++i)if(storage_->records[i].words[0]&&!step(i)){ticking_=false;return fault_;}
    bool active=false;for(auto l:storage_->locks)if(l==1)active=true;
    if(active)block();
    else if(storage_->blocked) {
        if(!services_.root_enabled(user_,true))fail(Status::ServiceFailure);
        else storage_->blocked=0;
    }
    ticking_=false;return fault_;
}
Record make_record(U target,U flags,I delay,I duration,I priority,I x,I y,I right,I bottom) noexcept {
    Record r;auto* w=r.words;w[0]=target;w[1]=flags;w[2]=bits(delay);w[3]=bits(duration);w[4]=bits(priority);
    w[13]=bits(x)<<4;w[14]=bits(y)<<4;w[15]=bits(right)<<4;w[16]=bits(bottom)<<4;return r;
}
bool fade(I elapsed,I duration,I& screen,I& shared) noexcept {
    if(duration<=0||elapsed<0||elapsed>duration||elapsed>0x00ffffff)return false;
    const I a=(elapsed*127)/duration+128,b=(elapsed*128)/duration;
    screen=a;shared=b;return true;
}
}
