#include "children.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_bitmap_factory {
namespace {
bool valid(const void* p,size_t n){return !n||(p&&reinterpret_cast<uintptr_t>(p)<=std::numeric_limits<uintptr_t>::max()-(n-1));}
bool overlap(const void*a,size_t an,const void*b,size_t bn){if(!an||!bn)return false;auto x=reinterpret_cast<uintptr_t>(a),y=reinterpret_cast<uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
uint32_t get(Object o,size_t n){uint32_t x;std::memcpy(&x,o.data+n,4);return x;}
void put(Object o,size_t n,uint32_t x){std::memcpy(o.data+n,&x,4);}
uint64_t sign(uint32_t x){return uint64_t(x)|((x&0x80000000u)?0xffffffff00000000ull:0);}
void scalar(Property& p,uint32_t key,uint64_t x){p={key,x,nullptr,0};}
void field(Property& p,uint32_t key,Object o,size_t at){scalar(p,key,sign(get(o,at)));}
void color(Property& p,uint32_t key,Object o,size_t at){p={key,uint64_t(o.id)+at,o.data+at,16};}
void descriptor(Object o,size_t at){const uint64_t words[]={0,1000,8,0};std::memcpy(o.data+at,words,sizeof(words));}
}
Fault Children::fail(Fault f) noexcept {if(fault_==Fault::Ok)fault_=f;return fault_;}
Fault Children::bind(ChildStorage& s,const ChildServices& services) noexcept {
    if(active_)return fail(Fault::Reentrant);
    if(storage_)return fail(Fault::AlreadyBound);
    if(!valid(&s,sizeof(s))||!valid(&services,sizeof(services))||overlap(&s,sizeof(s),this,sizeof(*this))||
       overlap(&services,sizeof(services),&s,sizeof(s))||overlap(&services,sizeof(services),this,sizeof(*this)))return fail(Fault::InvalidOwnedInput);
    if(fault_!=Fault::Ok)return fault_;
    storage_=&s;services_=services;storage_->depth=0;return fault_;
}
bool Children::create(ChildFrame& frame,uint32_t cls,size_t count,size_t result_offset) noexcept {
    if(!services_.create)return fail(Fault::MissingService),false;
    uint32_t child=0;Request r{cls,0,{frame.object.data+0x58,64},frame.properties,count};
    nested_allowed_=true;bool ok=services_.create(services_.user,r,child);nested_allowed_=false;
    if(!ok)fail(Fault::ServiceFailure);
    if(fault_!=Fault::Ok)return false;
    // Zero is the original nested allocator failure result; later original
    // child requests still occur. It is never converted into a successful ID.
    put(frame.object,result_offset,child);return true;
}
bool Children::core(ChildFrame& frame,uint32_t width,uint32_t height) noexcept {
    auto o=frame.object;auto& p=frame.properties;
    put(o,0x4dc,(0x800u-((width>>1)|(width&0x80000000u)))*16u);
    put(o,0x4e0,(0x800u-((height>>1)|(height&0x80000000u)))*16u);
    put(o,0x4e8,height);put(o,0x4d8,get(o,0x5b0));put(o,0xa4,1);put(o,0x50c,255);put(o,0x4e4,width);put(o,0x4d4,get(o,0x5a4));
    constexpr uint16_t zero[]={0xac,0xb0,0x4d0,0x9c,0xa0,0x508,0x514,0x504,0x510,0x50,0x54};for(auto at:zero)put(o,at,0);
    descriptor(o,0x518);put(o,0x53c,0);descriptor(o,0x540);put(o,0x560,0);put(o,0x564,0);
    if(!services_.packet)return fail(Fault::MissingService),false;
    if(!services_.packet(services_.user,0x14d998,o))fail(Fault::ServiceFailure);
    if(fault_!=Fault::Ok)return false;
    put(o,0x98,2);
    if(!get(o,8)){put(o,0,0);return true;}
    constexpr uint32_t keys[]={0x21,9,0xb,0xe,0x10,0x14,0xc6,0xd4,0x13};
    for(size_t i=0;i<9;++i)scalar(p[i],keys[i],0);
    p[5].bits=1;p[6].bits=sign(o.id+0x58);p[8].bits=1;
    return create(frame,0x1c37d8,9,0);
}
bool Children::button(ChildFrame& frame) noexcept {
    auto o=frame.object;auto& p=frame.properties;
    put(o,0x4d0,2);put(o,0x920,0);descriptor(o,0x928);
    scalar(p[0],9,sign(get(o,0x5a0)+get(o,0x5d4)));scalar(p[1],0xb,sign(get(o,0x5a4)+get(o,0x5d4)));scalar(p[2],0x15,0);
    constexpr uint16_t keys[]={0x3a,0xe,0x10,0x1a,0x49,0x48,0x43,0x44,0x45,0x46,0x3c,0x3e,0x40,0x42,0x4a,0x4b,0x4c,0x4d};
    constexpr uint16_t fields[]={0x9d0,0x5ac,0x5b0,0x5dc,0x9f4,0x9b0,0x9e4,0x9e8,0x9ec,0x9f0,0x9d4,0x9d8,0x9dc,0x9e0,0xa14,0xa18,0xa1c,0xa20};
    for(size_t i=0;i<18;++i)field(p[i+3],keys[i],o,fields[i]);
    bool selected=get(o,0x91c)!=0;color(p[21],0x39,o,selected?0x960:0x9a0);color(p[22],0x12,o,selected?0x950:0x990);
    if(!create(frame,0x1c7478,23,0x910))return false;
    scalar(p[0],0xc6,sign(get(o,0x9f8)?get(o,0x9f8):o.id+0x58));field(p[1],0xd6,o,0x9fc);
    constexpr uint32_t zero_keys[]={9,0xb,0xe,0x10,0x29,0x13};for(size_t i=0;i<6;++i)scalar(p[i+2],zero_keys[i],0);
    scalar(p[8],0xd4,1);field(p[9],0x3c,o,0x9d4);field(p[10],0x3e,o,0x9d8);
    field(p[11],0xca,o,0xa0c);field(p[12],0xcc,o,0xa10);scalar(p[13],0x40,0);scalar(p[14],0x42,0);
    // Original SW updates only the low half of reused stack value15. The high
    // half survives from the pane's signed +9dc value; preserve it exactly.
    scalar(p[15],0xc7,(p[15].bits&0xffffffff00000000ull)|get(o,0xa00));
    field(p[16],0xcd,o,0xa04);field(p[17],0xce,o,0xa08);field(p[18],0xd0,o,0xa24);field(p[19],0xd2,o,0xa28);
    color(p[20],0xc8,o,get(o,0x91c)?0x980:0x9c0);
    if(!create(frame,0x1c37d8,21,0x914))return false;
    put(o,0x9fc,0);put(o,0x9f8,0);return true;
}
Fault Children::run(uint32_t entry,Object object,uint32_t width,uint32_t height) noexcept {
    if(active_&&!nested_allowed_)return fail(Fault::Reentrant);
    if(fault_!=Fault::Ok)return fault_;
    if(!storage_||(entry!=0x14d3a4 && entry!=0x161dbc)||!object.id||!object.data||
       object.bytes<(entry==0x14d3a4?0x620u:0xa30u)||object.bytes>0xffffffffu||object.id>0xffffffffu-(object.bytes-1)||
       !valid(object.data,object.bytes)||overlap(object.data,object.bytes,this,sizeof(*this))||overlap(object.data,object.bytes,storage_,sizeof(*storage_)))return fail(Fault::InvalidOwnedInput);
    for(size_t i=0;i<storage_->depth;++i)if(overlap(object.data,object.bytes,storage_->frames[i].object.data,storage_->frames[i].object.bytes))return fail(Fault::InvalidOwnedInput);
    // The owning factory has already stored a terminated64-byte name.
    bool terminated=false;for(size_t i=0;i<64;++i)if(!object.data[0x58+i]){terminated=true;break;}
    if(!terminated)return fail(Fault::InvalidOwnedInput);
    if(storage_->depth==depth_capacity)return fail(Fault::DepthLimit);
    bool previous_active=active_,previous_allowed=nested_allowed_;active_=true;nested_allowed_=false;
    auto& frame=storage_->frames[storage_->depth++];frame.object=object;
    if(entry==0x14d3a4)core(frame,width,height);else button(frame);
    --storage_->depth;active_=previous_active;nested_allowed_=previous_allowed;return fault_;
}
}
