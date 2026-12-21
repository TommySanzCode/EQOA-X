#include "root_properties.hpp"
#include <cstring>
namespace eqoa::ntgui_bitmap_root_properties {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){if(!an||!bn)return false;const auto x=std::uintptr_t(a),y=std::uintptr_t(b);return x<=y?y-x<an:x-y<bn;}
Status check(Object o,const Property*p,std::size_t count){
 if(!o.data||o.bytes<0x19c0||o.bytes>65536||std::uintptr_t(o.data)>UINTPTR_MAX-o.bytes||count>1024||(count&&!p))return Status::InvalidOwnedInput;
 if(count&&(std::uintptr_t(p)>UINTPTR_MAX-count*sizeof(Property)||overlap(o.data,o.bytes,p,count*sizeof(Property))))return Status::InvalidOwnedInput;
 for(std::size_t i=0;i<count;++i)if((p[i].key==0x180||p[i].key==0x181)&&std::uint32_t(p[i].bits))return Status::UnsupportedCallback;
 return Status::Ok;
}
void store(Object o,std::size_t at,std::uint64_t bits,std::size_t bytes){for(std::size_t i=0;i<bytes;++i)o.data[at+i]=std::uint8_t(bits>>(8*i));}
}
Status defaults(Object o,std::uint32_t klass,bool chain) noexcept{
 if(klass!=0x1c2a20)return ntgui_bitmap_factory_properties::defaults(o,klass,chain);auto status=check(o,nullptr,0);if(status!=Status::Ok)return status;
 if(chain){status=ntgui_bitmap_factory_properties::defaults(o,0x1c2d08,true);if(status!=Status::Ok)return status;}
 store(o,0x9ac,0,4);store(o,0x9b0,0,4);store(o,0x980,0,4);store(o,0x988,0x2435607135247160ull,8);return Status::Ok;
}
Status apply(Object o,std::uint32_t klass,const Property*p,std::size_t count,bool chain) noexcept{
 if(klass!=0x1c2a20)return ntgui_bitmap_factory_properties::apply(o,klass,p,count,chain);auto status=check(o,p,count);if(status!=Status::Ok)return status;
 if(chain){status=ntgui_bitmap_factory_properties::apply(o,0x1c2d08,p,count,true);if(status!=Status::Ok)return status;}
 for(std::size_t i=0;i<count;++i){const auto&v=p[i];if(v.key==0x180)store(o,0x9ac,v.bits,4);else if(v.key==0x181)store(o,0x9b0,v.bits,4);else if(v.key==0x183)store(o,0x980,v.bits,4);else if(v.key==0x184)store(o,0x988,v.bits,8);}return Status::Ok;
}
}
