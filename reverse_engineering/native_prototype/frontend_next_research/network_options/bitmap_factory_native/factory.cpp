#include "factory.hpp"
#include "root_properties.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_bitmap_factory {
namespace {
struct Definition { uint32_t id; size_t first,count; ClassImage image; };
#include "metadata.inc"
constexpr size_t missing=class_count;
size_t index(uint32_t id) noexcept { for(size_t i=0;i<class_count;++i)if(definitions[i].id==id)return i;return missing; }
bool valid(const void* p,size_t n) noexcept {
    return !n || (p && reinterpret_cast<uintptr_t>(p)<=std::numeric_limits<uintptr_t>::max()-(n-1));
}
bool overlap(const void* a,size_t an,const void* b,size_t bn) noexcept {
    if(!an||!bn)return false;
    auto x=reinterpret_cast<uintptr_t>(a),y=reinterpret_cast<uintptr_t>(b);
    return x<=y ? y-x<an : x-y<bn;
}
uint32_t word(Object o,size_t at) noexcept { uint32_t v;std::memcpy(&v,o.data+at,4);return v; }
void put(Object o,size_t at,uint32_t v) noexcept { std::memcpy(o.data+at,&v,4); }
bool req_overlap(const void* p,size_t n,const Request& r) noexcept {
    if(overlap(p,n,&r,sizeof(r))||overlap(p,n,r.name.data,r.name.bytes)||
       overlap(p,n,r.properties,r.count*sizeof(Property)))return true;
    for(size_t i=0;i<r.count;++i)if(overlap(p,n,r.properties[i].indirect,r.properties[i].indirect_bytes))return true;
    return false;
}
}
Fault Factory::fail(Fault f) noexcept { if(fault_==Fault::Ok)fault_=f;return fault_; }
bool Factory::accept(bool ok) noexcept { if(!ok)fail(Fault::ServiceFailure);return fault_==Fault::Ok; }
bool Factory::protected_span(const void* p,size_t n,bool objects) const noexcept {
    if(!valid(p,n)||overlap(p,n,this,sizeof(*this)))return true;
    if(!storage_)return false;
    if(overlap(p,n,storage_,sizeof(*storage_)))return true;
    if(objects)for(size_t i=0;i<storage_->count;++i)
        if(overlap(p,n,storage_->objects[i].data,storage_->objects[i].bytes))return true;
    return false;
}
Fault Factory::bind(Storage& s,const Services& services) noexcept {
    if(active_)return fail(Fault::Reentrant);
    if(storage_)return fail(Fault::AlreadyBound);
    if(!valid(&s,sizeof(s))||overlap(this,sizeof(*this),&s,sizeof(s))||
       !valid(&services,sizeof(services))||overlap(&services,sizeof(services),&s,sizeof(s))||
       overlap(&services,sizeof(services),this,sizeof(*this)))return fail(Fault::InvalidOwnedInput);
    if(fault_!=Fault::Ok)return fault_;
    services_=services;storage_=&s;
    for(size_t i=0;i<class_count;++i)s.classes[i]=definitions[i].image;
    s.count=s.depth=0;
    return fault_;
}
Object Factory::find(uint32_t id) const noexcept {
    if(storage_ && id)for(size_t i=0;i<storage_->count;++i)if(storage_->objects[i].id==id)return storage_->objects[i];
    return {};
}
bool Factory::input(const Request& r,const uint32_t& result) noexcept {
    if(!storage_||protected_span(&r,sizeof(r),false)||protected_span(&result,sizeof(result))||
       r.count>256 || (r.count && (!r.properties||protected_span(r.properties,r.count*sizeof(Property),false)))||
       r.name.bytes>4096 || (r.name.bytes && (!r.name.data||protected_span(r.name.data,r.name.bytes,false)))||
       (!r.name.data && r.name.bytes))return fail(Fault::InvalidOwnedInput),false;
    for(size_t i=0;i<r.count;++i)if(protected_span(r.properties[i].indirect,r.properties[i].indirect_bytes,false))
        return fail(Fault::InvalidOwnedInput),false;
    if(req_overlap(&result,sizeof(result),r))return fail(Fault::InvalidOwnedInput),false;
    for(size_t i=0;i<storage_->depth;++i)
        if(req_overlap(&result,sizeof(result),storage_->frames[i].request))
            return fail(Fault::InvalidOwnedInput),false;
    if(r.name.data && r.name.bytes<63) {
        bool terminated=false;for(size_t i=0;i<r.name.bytes;++i)if(!r.name.data[i]){terminated=true;break;}
        if(!terminated)return fail(Fault::InvalidOwnedInput),false;
    }
    if(index(r.class_id)==missing)return fail(Fault::UnknownClass),false;
    return true;
}
bool Factory::allocation(const Object& o,const Request& r,const uint32_t& result) const noexcept {
    auto ci=index(r.class_id);uint32_t need=(definitions[ci].image.words[0x44/4]+15u)&~15u;
    if(!o.id||!o.data||o.bytes<need||o.bytes>0xffffffffu||o.id>0xffffffffu-(o.bytes-1)||
       (o.id&15u)||protected_span(o.data,o.bytes)||req_overlap(o.data,o.bytes,r)||
       overlap(o.data,o.bytes,&result,sizeof(result)))return false;
    for(size_t i=0;i<storage_->depth;++i)if(req_overlap(o.data,o.bytes,storage_->frames[i].request))return false;
    for(size_t i=0;i<storage_->count;++i) {
        auto p=storage_->objects[i];uint64_t a=o.id,b=p.id;
        if(a<=b ? b-a<o.bytes : a-b<p.bytes)return false;
    }
    return true;
}
bool Factory::inherit(size_t target,size_t callback_class) noexcept {
    auto& image=storage_->classes[target];auto& own=storage_->classes[callback_class];
    if(own.words[0]) {auto p=index(own.words[0]);if(p==missing)return fail(Fault::InvalidClassMetadata),false;if(!inherit(target,p))return false;}
    if(!image.words[0])return true;
    auto p=index(image.words[0]);if(p==missing)return fail(Fault::InvalidClassMetadata),false;
    const auto& def=definitions[callback_class];
    if(image.words[def.first+def.count-1]!=0xffffffffu)return fail(Fault::InvalidClassMetadata),false;
    for(size_t k=0;k+1<def.count;++k)if(image.words[def.first+k]==0x14b6c8u)
        image.words[def.first+k]=storage_->classes[p].words[def.first+k];
    return true;
}
bool Factory::initialize(size_t ci) noexcept {
    auto& image=storage_->classes[ci];if(image.words[0x50/4])return true;
    if(image.words[0]) {auto p=index(image.words[0]);if(p==missing)return fail(Fault::InvalidClassMetadata),false;if(!initialize(p))return false;}
    // Other eight original +48 functions consist solely of jr ra / delay nop.
    if(image.words[0x48/4]==0x14d314u) {
        if(!services_.resource)return fail(Fault::MissingService),false;
        if(!accept(services_.resource(services_.user,0x14d314)))return false;
    }
    if(!inherit(ci,ci))return false;
    // The immutable property engine has the exact source-sorted table already;
    // no PS2 address or global property table is dereferenced/mutated here.
    image.words[0x50/4]=1;
    return true;
}
bool Factory::call_hook(uint32_t entry,Frame& frame) noexcept {
    if(!entry)return true;
    if(!services_.hook)return fail(Fault::MissingService),false;
    bool prior=child_allowed_;child_allowed_=true;
    bool ok=services_.hook(services_.user,*this,entry,frame.object,frame.request);
    child_allowed_=prior;return accept(ok);
}
bool Factory::attach(Object object,uint32_t parent) noexcept {
    uint32_t old=word(object,0x50),method=0;
    if(old) {
        size_t ci=index(word(object,0x4c));if(ci==missing)return fail(Fault::UnknownClass),false;
        method=storage_->classes[ci].words[0xc4/4];
        if(method && method!=0x14b6c8u) {
            if(!services_.attach)return fail(Fault::MissingService),false;
            if(!accept(services_.attach(services_.user,method,old,object)))return false;
        }
    }
    put(object,0x50,parent);
    if(!parent)return true;
    Object local=find(parent);
    if(local.id) {
        auto ci=index(word(local,0x4c));if(ci==missing)return fail(Fault::UnknownClass),false;
        method=storage_->classes[ci].words[0xc0/4];
    } else {
        if(!services_.parent_method)return fail(Fault::MissingService),false;
        if(!accept(services_.parent_method(services_.user,parent,method)))return false;
    }
    if(!method||method==0x14b6c8u)return true;
    if(!services_.attach)return fail(Fault::MissingService),false;
    return accept(services_.attach(services_.user,method,parent,object));
}
bool Factory::run(const Request& request,uint32_t& result) noexcept {
    if(!input(request,result))return false;
    if(storage_->depth==depth_capacity)return fail(Fault::DepthLimit),false;
    if(storage_->count==object_capacity)return fail(Fault::RegistryFull),false;
    Frame& frame=storage_->frames[storage_->depth++];frame.request=request;frame.length=0;frame.object={};
    struct Pop { Storage* s;~Pop(){--s->depth;} } pop{storage_};
    size_t ci=index(request.class_id),next=ci;
    do { frame.chain[frame.length++]=next;uint32_t p=storage_->classes[next].words[0];next=p?index(p):missing; } while(next!=missing);
    if(!initialize(ci))return false;
    if(!services_.allocate)return fail(Fault::MissingService),false;
    uint32_t bytes=(storage_->classes[ci].words[0x44/4]+15u)&~15u;
    bool ok=services_.allocate(services_.user,bytes,frame.object);
    if(frame.object.id) {
        if(!allocation(frame.object,request,result))return fail(Fault::InvalidOwnedInput),false;
        storage_->objects[storage_->count++]=frame.object;
    } else if(frame.object.data||frame.object.bytes)return fail(Fault::InvalidOwnedInput),false;
    if(!accept(ok))return false;
    if(!frame.object.id) {
        if(!services_.allocation_error)return fail(Fault::MissingService),false;
        if(!accept(services_.allocation_error(services_.user,0x4fcc08)))return false;
        result=0;return true;
    }
    put(frame.object,0x4c,request.class_id);
    bool ended=!request.name.data;
    for(size_t i=0;i<63;++i) { uint8_t c=ended?0:request.name.data[i];frame.object.data[0x58+i]=c;if(!c)ended=true; }
    frame.object.data[0x97]=0;
    for(size_t k=frame.length;k;--k) {
        size_t c=frame.chain[k-1];uint32_t id=definitions[c].id;
        if(!call_hook(storage_->classes[c].words[0x54/4],frame))return false;
        auto image=ntgui_properties::Object{frame.object.data,frame.object.bytes};
        if(ntgui_bitmap_root_properties::defaults(image,id,false)!=ntgui_properties::Status::Ok ||
           ntgui_bitmap_root_properties::apply(image,id,request.properties,request.count,false)!=ntgui_properties::Status::Ok)
            return fail(Fault::UnsupportedProperty),false;
    }
    for(size_t k=frame.length;k;--k)if(!call_hook(storage_->classes[frame.chain[k-1]].words[0x5c/4],frame))return false;
    if(!attach(frame.object,request.parent))return false;
    for(size_t k=frame.length;k;--k)if(!call_hook(storage_->classes[frame.chain[k-1]].words[0x58/4],frame))return false;
    result=frame.object.id;return true;
}
Fault Factory::construct(const Request& request,uint32_t& result) noexcept {
    if(active_)return fail(Fault::Reentrant);
    if(fault_!=Fault::Ok)return fault_;
    active_=true;run(request,result);active_=false;return fault_;
}
Fault Factory::create_child(const Request& request,uint32_t& result) noexcept {
    if(!active_||!child_allowed_)return fail(Fault::Reentrant);
    if(fault_!=Fault::Ok)return fault_;
    child_allowed_=false;run(request,result);child_allowed_=true;return fault_;
}
}
