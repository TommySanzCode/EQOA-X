#include "paint.hpp"
#include <cstring>
namespace eqoa::ntgui_label_paint {namespace {
bool span(const void*p,std::size_t n){return p&&n&&n<=UINTPTR_MAX-reinterpret_cast<std::uintptr_t>(p);}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool owned(State&s,Scratch&t,const Services&a,Object o){
 if(!o.id||o.id>=0x80000000u||o.bytes<2528||o.bytes>1048576||o.bytes>0x80000000u-o.id)return false;
 const void*p[]={&s,&t,&a,o.data};const std::size_t n[]={sizeof s,sizeof t,sizeof a,o.bytes};
 for(unsigned i=0;i<4;++i){if(!span(p[i],n[i]))return false;for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;}return true;
}
Word get(Object o,Word at){Word v;std::memcpy(&v,o.data+at,4);return v;}
std::int32_t integer(Word v){std::int32_t i;std::memcpy(&i,&v,4);return i;}
bool fail(State&s,Status v,Word at){if(s.status==Status::Ok){s.status=v;s.failed_at=at;}return false;}
bool accept(State&s,bool okay,Word at){if(s.status!=Status::Ok)return false;if(!okay)return fail(s,Status::ServiceFailure,at);++s.completed_services;return true;}
bool invoke(State&s,const Services&a,Word at,Id object){if(!at||!a.invoke)return fail(s,Status::MissingService,at);return accept(s,a.invoke(a.user,at,object),at);}
}
Status run(State&s,Scratch&t,const Services&a,Word entry,Object o) noexcept {
 if(!owned(s,t,a,o))return Status::InvalidOwnership;
 if(s.busy){fail(s,Status::Reentrant,entry);return s.status;}if(s.status!=Status::Ok)return s.status;
 if(entry!=0x154590&&entry!=0x154660){fail(s,Status::UnknownEntry,entry);return s.status;}
 s.busy=true;struct Guard{State&s;~Guard(){s.busy=false;}}guard{s};
 if(entry==0x154590){
  const Word opacity=get(o,0x618);
  for(unsigned i=0;i<4;++i){const auto*p=o.data+0x9c0+i*4;auto*q=t.colors+i*4;std::memcpy(q,p,3);
   // MULT retains/sign-extends the low32 bits; signed DIV truncates to zero.
   // The final SB retains the low byte even for wrapped or negative opacity.
   q[3]=std::uint8_t(integer(opacity*Word(p[3]))/255);
  }
  if(!a.color){fail(s,Status::MissingService,0x1529ac);return s.status;}
  if(!accept(s,a.color(a.user,t.colors,16),0x1529ac))return s.status;
 }
 const Word slot=entry==0x154590?0x74:0x78;Word parent=0;
 if(!a.method){fail(s,Status::MissingService,0x1c4208+slot);return s.status;}
 if(!a.method(a.user,0x1c4208,slot,parent)){fail(s,Status::ServiceFailure,0x1c4208+slot);return s.status;}if(s.status!=Status::Ok)return s.status;
 if(!invoke(s,a,parent,o.id)||entry==0x154660)return s.status;
 invoke(s,a,get(o,0x9d0)?0x1546b4:0x154768,o.id);return s.status;
}
}
