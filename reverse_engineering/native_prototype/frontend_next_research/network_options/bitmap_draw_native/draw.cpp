#include "draw.hpp"
#include <cstring>
namespace eqoa::ntgui_bitmap_draw {namespace {
bool span(const void*p,std::size_t n){return p&&n&&n<=UINTPTR_MAX-reinterpret_cast<std::uintptr_t>(p);}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
template<class T>T get(Object o,Word at){T v;std::memcpy(&v,o.data+at,sizeof v);return v;}
template<class T>void put(Object o,Word at,T v){std::memcpy(o.data+at,&v,sizeof v);}
bool fail(State&s,Status v,Word at){if(s.status==Status::Ok){s.status=v;s.failed_at=at;}return false;}
bool call(State&s,const Services&a,Word entry,Id object){if(!entry||!a.invoke)return fail(s,Status::MissingService,entry);const bool okay=a.invoke(a.user,entry,object);if(s.status!=Status::Ok)return false;if(!okay)return fail(s,Status::ServiceFailure,entry);++s.completed_services;return true;}
bool packet(State&s,const Services&a,Object o,Word base,Word stride){const Word bank=get<Word>(o,0x4ec);if(bank>1)return fail(s,Status::UnsupportedBank,0x171828);return call(s,a,0x171828,o.id+(bank^1)*stride+base);}
}
Status run(State&s,const Services&a,Object o) noexcept {
 if(!o.id||o.id>=0x80000000u||o.bytes<0xec0||o.bytes>1048576||o.bytes>0x80000000u-o.id||!span(o.data,o.bytes)||overlap(&s,sizeof s,&a,sizeof a)||overlap(&s,sizeof s,o.data,o.bytes)||overlap(&a,sizeof a,o.data,o.bytes))return Status::InvalidOwnership;
 if(s.busy){fail(s,Status::Reentrant,0x15dac4);return s.status;}if(s.status!=Status::Ok)return s.status;
 s.busy=true;struct Guard{State&s;~Guard(){s.busy=false;}}guard{s};
 if(!get<Word>(o,0xea8))put<std::uint64_t>(o,0xeb0,0);
 else{
  if(get<std::uint64_t>(o,0xeb0)&0x1e){if(!call(s,a,0x15e030,o.id)||!call(s,a,0x15e110,o.id))return s.status;}
  if((get<std::uint64_t>(o,0xeb0)&1)&&!call(s,a,0x15eaf4,o.id))return s.status;
  put<Word>(o,0xea8,get<Word>(o,0xea8)-1);
 }
 Word parent=0;if(!a.method){fail(s,Status::MissingService,0x1c4280);return s.status;}
 if(!a.method(a.user,0x1c4208,0x78,parent)){fail(s,Status::ServiceFailure,0x1c4280);return s.status;}if(s.status!=Status::Ok)return s.status;if(!parent){fail(s,Status::MissingService,0x1c4280);return s.status;}if(!call(s,a,parent,o.id))return s.status;
 if(!packet(s,a,o,0x910,0xa0))return s.status;
 if(get<Word>(o,0xe84)==0x13&&!packet(s,a,o,0xa50,0xa0))return s.status;
 packet(s,a,o,0xb90,0x170);return s.status;
}
}
