#include "paint.hpp"
#include <cstring>
namespace eqoa::ntgui_primitive_paint {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&n<=UINTPTR_MAX-reinterpret_cast<std::uintptr_t>(p);}
template<class T>T get(Object o,Word at){T v;std::memcpy(&v,o.data+at,sizeof v);return v;}
template<class T>void put(Object o,Word at,T v){std::memcpy(o.data+at,&v,sizeof v);}
bool fail(State&s,Status v,Word at){if(s.status==Status::Ok){s.status=v;s.failed_at=at;}return false;}
bool call(State&s,const Services&a,Word at,Id object){if(!at||!a.invoke)return fail(s,Status::MissingService,at);const bool okay=a.invoke(a.user,at,object);if(s.status!=Status::Ok)return false;if(!okay)return fail(s,Status::ServiceFailure,at);++s.completed_services;return true;}
bool descriptor(State&s,Object o,Word at){const auto current=get<std::int64_t>(o,0x880),goal=get<std::int64_t>(o,0x888),divisor=get<std::int64_t>(o,0x890),fraction=get<std::int64_t>(o,0x898);return(goal>=1&&goal<=1000000&&divisor>=1&&divisor<=1024&&current>=0&&current<=goal&&fraction>=0&&fraction<=65536)||fail(s,Status::UnsupportedDescriptor,at);}
std::int64_t floor16(std::int64_t v){return v>=0?v/65536:-((-v+65535)/65536);}
}
Status run(State&s,const Services&a,Object o) noexcept {
 if(!o.id||o.id>=0x80000000u||o.bytes<0x908||o.bytes>1048576||o.bytes>0x80000000u-o.id||!span(o.data,o.bytes)||!span(&s,sizeof s)||!span(&a,sizeof a)||overlap(&s,sizeof s,&a,sizeof a)||overlap(&s,sizeof s,o.data,o.bytes)||overlap(&a,sizeof a,o.data,o.bytes))return Status::InvalidOwnership;
 if(s.busy){fail(s,Status::Reentrant,0x1564e4);return s.status;}if(s.status!=Status::Ok)return s.status;
 s.busy=true;struct Guard{State&s;~Guard(){s.busy=false;}}guard{s};
 if(get<Word>(o,0xa0)!=get<Word>(o,0x9c)){put<std::int64_t>(o,0x898,0);put<std::int64_t>(o,0x880,0);put<Word>(o,0x8a0,1);}
 Word parent=0;if(!a.method){fail(s,Status::MissingService,0x1c2924);return s.status;}
 if(!a.method(a.user,0x1c28b0,0x74,parent)){fail(s,Status::ServiceFailure,0x1c2924);return s.status;}if(s.status!=Status::Ok||!call(s,a,parent,o.id))return s.status;
 if(get<Word>(o,0x8a0)){
  if(!descriptor(s,o,0x16f930))return s.status;
  const bool selected=get<Word>(o,0x5f8)&&get<Word>(o,0x9c);const Word from=selected?0x8c0:0x8d0,to=selected?0x8d0:0x8c0;
  const auto fraction=get<std::int64_t>(o,0x898);
  for(unsigned i=0;i<4;++i){const auto v=get<std::uint8_t>(o,from+i);const auto delta=std::int64_t(get<std::uint8_t>(o,to+i))-v;put<std::uint8_t>(o,0x8b0+i,std::uint8_t(v+floor16(delta*fraction)));}
  if(!call(s,a,0x1569f4,o.id))return s.status;
  if(get<Word>(o,0x8a0)){
   if(!descriptor(s,o,0x16f870))return s.status;
   auto current=get<std::int64_t>(o,0x880);const auto goal=get<std::int64_t>(o,0x888),divisor=get<std::int64_t>(o,0x890);
   if(current==goal)put<Word>(o,0x8a0,0);
   else{current+=(goal-current+divisor-1)/divisor;if(current>goal)current=goal;put<std::int64_t>(o,0x880,current);put<std::int64_t>(o,0x898,current*65536/goal);}
  }
 }
 if(get<Word>(o,0x8a0)||(get<Word>(o,0x5f8)&&get<Word>(o,0x9c))){const Word bank=get<Word>(o,0x4ec);if(bank>1){fail(s,Status::UnsupportedBank,0x171828);return s.status;}call(s,a,0x171828,o.id+(bank^1)*0x130+0x620);}
 return s.status;
}
}
