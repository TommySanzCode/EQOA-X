#include "upload.hpp"
#include <cstring>
namespace eqoa::ntgui_bitmap_upload {namespace {
template<class T>T get(Object o,Word at){T v;std::memcpy(&v,o.data+at,sizeof v);return v;}
void put(State&s,Object o,Word at,Word v){std::memcpy(o.data+at,&v,4);++s.writes;}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
}
Status run(State&s,Word entry,Object o) noexcept {
 if(!o.id||o.id>=0x80000000u||o.bytes<0xec0||o.bytes>1048576||o.bytes>0x80000000u-o.id||!o.data||o.bytes>UINTPTR_MAX-reinterpret_cast<std::uintptr_t>(o.data)||overlap(&s,sizeof s,o.data,o.bytes))return Status::InvalidOwnership;
 if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 if(entry!=0x15e030&&entry!=0x15e110){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 const Word bank=get<Word>(o,0x4ec);if(bank>1){s.status=Status::UnsupportedBank;s.failed_at=entry;return s.status;}
 s.busy=true;struct Guard{State&s;~Guard(){s.busy=false;}}guard{s};
 const bool image=entry==0x15e030;const Word address=get<Word>(o,image?0xe90:0xe94),qwords=image?(get<Word>(o,0xe78)*get<Word>(o,0xe7c)*get<Word>(o,0xe74))>>4:0x40u,base=(image?0x990u:0xad0u)+bank*0xa0;
 // Original705dc fixed type50: high command byte plus low16 count. The DMA
 // count word independently retains the full wrapped logical right-shift result.
 put(s,o,base,qwords|0x30000000u);put(s,o,base+4,address&0x0fffffffu);put(s,o,base+8,0);put(s,o,base+12,0x50000000u|(qwords&0xffffu));return s.status;
}
}
