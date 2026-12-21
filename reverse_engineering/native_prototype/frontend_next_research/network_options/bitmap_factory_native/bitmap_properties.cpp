#include "bitmap_properties.hpp"
namespace eqoa::ntgui_bitmap_factory_properties {
enum class Kind:uint32_t { Copy4,Shift4,Copy8,Indirect4,Indirect16,Callback };
struct Entry {uint32_t key;Kind kind;uint32_t offset,has_default;uint64_t default_bits;uint8_t default_indirect[16];};
struct Class {uint32_t id,parent,bytes;const Entry*entries;uint32_t count;};
}
#include "bitmap_metadata.inc"
namespace eqoa::ntgui_bitmap_factory_properties {
namespace {
const Class* type(uint32_t id){for(const auto&c:classes)if(c.id==id)return &c;return nullptr;}
bool span(const void*p,size_t n){return p&&n&&uintptr_t(p)<=UINTPTR_MAX-n;}
bool overlap(const void*a,size_t an,const void*b,size_t bn){return uintptr_t(a)<uintptr_t(b)+bn&&uintptr_t(b)<uintptr_t(a)+an;}
const Entry* find(const Class&c,uint32_t key){uint32_t lo=0,hi=c.count;while(lo<hi){const uint32_t mid=(lo+hi)/2,diff=key-c.entries[mid].key;if(!diff)return &c.entries[mid];if(diff&0x80000000)hi=mid;else lo=mid+1;}return nullptr;}
uint32_t width(Kind k){return k==Kind::Copy8?8:(k==Kind::Indirect16?16:4);}
Status valid(const Object&o,const Entry&e,uint64_t bits,const uint8_t*p,size_t n){
    if(e.offset>o.bytes||width(e.kind)>o.bytes-e.offset)return Status::InvalidOwnedInput;
    if(e.kind==Kind::Callback&&uint32_t(bits))return Status::UnsupportedCallback;
    if(e.kind==Kind::Indirect4||e.kind==Kind::Indirect16){if(!span(p,n)||n<width(e.kind)||overlap(o.data,o.bytes,p,n))return Status::InvalidOwnedInput;}
    return Status::Ok;
}
void write(const Object&o,const Entry&e,uint64_t bits,const uint8_t*p){
    auto*to=o.data+e.offset;const auto n=width(e.kind);
    if(e.kind==Kind::Indirect4||e.kind==Kind::Indirect16){for(uint32_t i=0;i<n;++i)to[i]=p[i];}
    else{if(e.kind==Kind::Shift4)bits=uint32_t(bits)<<4;for(uint32_t i=0;i<n;++i)to[i]=uint8_t(bits>>(i*8));}
}
Status visit(const Object&o,const Class&c,const Property*p,size_t count,bool chain,bool default_values,bool commit){
    if(chain&&c.parent){const auto status=visit(o,*type(c.parent),p,count,true,default_values,commit);if(status!=Status::Ok)return status;}
    if(default_values){for(uint32_t i=0;i<c.count;++i){const auto&e=c.entries[i];if(!e.has_default)continue;
        if(commit)write(o,e,e.default_bits,e.default_indirect);else{const auto s=valid(o,e,e.default_bits,e.default_indirect,16);if(s!=Status::Ok)return s;}}}
    else{for(size_t i=0;i<count;++i){const auto*e=find(c,p[i].key);if(!e)continue;
        if(commit)write(o,*e,p[i].bits,p[i].indirect);else{const auto s=valid(o,*e,p[i].bits,p[i].indirect,p[i].indirect_bytes);if(s!=Status::Ok)return s;}}}
    return Status::Ok;
}
Status dispatch(Object o,uint32_t id,const Property*p,size_t count,bool chain,bool default_values){
    const auto*c=type(id);if(!c)return Status::UnknownClass;
    if(!span(o.data,o.bytes)||o.bytes<c->bytes||o.bytes>65536||overlap(o.data,o.bytes,classes,sizeof classes))return Status::InvalidOwnedInput;
    for(const auto&cl:classes)if(overlap(o.data,o.bytes,cl.entries,cl.count*sizeof(Entry)))return Status::InvalidOwnedInput;
    if(!default_values){if(count>1024||(!p&&count))return Status::InvalidOwnedInput;
        if(count&&(!span(p,count*sizeof(Property))||overlap(o.data,o.bytes,p,count*sizeof(Property))))return Status::InvalidOwnedInput;}
    const auto status=visit(o,*c,p,count,chain,default_values,false);if(status!=Status::Ok)return status;
    return visit(o,*c,p,count,chain,default_values,true);
}
}
uint32_t object_bytes(uint32_t id) noexcept{const auto*c=type(id);return c?c->bytes:0;}
Status defaults(Object o,uint32_t id,bool chain) noexcept{return dispatch(o,id,nullptr,0,chain,true);}
Status apply(Object o,uint32_t id,const Property*p,size_t count,bool chain) noexcept{return dispatch(o,id,p,count,chain,false);}
}
