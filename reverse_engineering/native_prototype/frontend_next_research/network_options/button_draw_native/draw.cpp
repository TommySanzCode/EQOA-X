#include "draw.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_button_draw {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);}
bool owned(State&s,Scratch&t,const Services&a,Object o){
 if(!o.id||o.id>=0x80000000u||o.bytes<0xa30||o.bytes>1048576||o.bytes>0x80000000u-o.id)return false;
 const void*p[]={&s,&t,&a,o.data};const std::size_t n[]={sizeof s,sizeof t,sizeof a,o.bytes};
 for(unsigned i=0;i<4;++i){if(!span(p[i],n[i]))return false;for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;}return true;
}
template<class T>T get(Object o,Word at){T v;std::memcpy(&v,o.data+at,sizeof v);return v;}
template<class T>void put(Object o,Word at,T v){std::memcpy(o.data+at,&v,sizeof v);}
std::int32_t integer(Word v){std::int32_t i;std::memcpy(&i,&v,4);return i;}
std::int64_t floor16(std::int64_t v){return v>=0?v/65536:-((-v+65535)/65536);}
Word mix(Word from,Word to,std::int64_t fraction){return from+Word(floor16(std::int64_t(integer(to-from))*fraction));}
void colors(std::uint8_t(&out)[16],Object o,Word from,Word to,std::int64_t fraction){for(unsigned i=0;i<16;++i)out[i]=std::uint8_t(mix(get<std::uint8_t>(o,from+i),get<std::uint8_t>(o,to+i),fraction));}
bool fail(State&s,Status status,Word at){if(s.status==Status::Ok){s.status=status;s.failed_at=at;}return false;}
bool accepted(State&s,bool result,Word at){if(s.status!=Status::Ok)return false;if(!result)return fail(s,Status::ServiceFailure,at);++s.completed_services;return true;}
bool call(State&s,const Services&a,Word entry,Id object){if(!entry||!a.invoke)return fail(s,Status::MissingService,entry);return accepted(s,a.invoke(a.user,entry,object),entry);}
bool properties(State&s,const Services&a,Id object,const Property*p,std::size_t count){if(!a.properties)return fail(s,Status::MissingService,0x14c93c);return accepted(s,a.properties(a.user,object,p,count),0x14c93c);}
}
Status run(State&s,Scratch&t,const Services&a,Object o) noexcept {
 if(!owned(s,t,a,o))return Status::InvalidOwnership;
 if(s.busy){fail(s,Status::Reentrant,0x1621bc);return s.status;}if(s.status!=Status::Ok)return s.status;
 s.busy=true;struct Guard{State&s;~Guard(){s.busy=false;}}guard{s};
 if(get<Word>(o,0x920)){
  auto current=get<std::int64_t>(o,0x928);const auto goal=get<std::int64_t>(o,0x930),divisor=get<std::int64_t>(o,0x938),oldFraction=get<std::int64_t>(o,0x940);
  if(goal<1||goal>1000000||divisor<1||divisor>1024||current<0||current>goal||oldFraction<0||oldFraction>65536){fail(s,Status::UnsupportedDescriptor,0x16f870);return s.status;}
  // Banks and scalar endpoints are selected before advancement, as in source.
  const bool selected=get<Word>(o,0x91c)!=0;const Word from=selected?0x990:0x950,to=selected?0x950:0x990;
  const Word fromStyle=get<Word>(o,from+0x20),toStyle=get<Word>(o,to+0x20);
  if(current==goal)put<Word>(o,0x920,0);
  else {
   current+=(goal-current+divisor-1)/divisor;if(current>goal)current=goal;const std::int64_t fraction=(current*65536)/goal;
   put<std::int64_t>(o,0x928,current);put<std::int64_t>(o,0x940,fraction);
   colors(t.primary,o,from,to,fraction);colors(t.secondary,o,from+0x10,to+0x10,fraction);
   const auto style=integer(mix(fromStyle,toStyle,fraction));colors(t.text,o,from+0x30,to+0x30,fraction);
   t.pane[0]={0x12,0,t.primary,16};t.pane[1]={0x39,0,t.secondary,16};t.pane[2]={0x48,Value(std::int64_t(style)),nullptr,0};t.label[0]={0xc8,0,t.text,16};
   if(!properties(s,a,get<Word>(o,0x910),t.pane,3))return s.status;
   if(!properties(s,a,get<Word>(o,0x914),t.label,1))return s.status;
  }
 }
 if(!a.method){fail(s,Status::MissingService,0x1c4280);return s.status;}Word parent=0;
 if(!a.method(a.user,0x1c4208,0x78,parent)){fail(s,Status::ServiceFailure,0x1c4280);return s.status;}if(s.status!=Status::Ok)return s.status;
 if(!call(s,a,parent,o.id))return s.status;
 if(!call(s,a,0x14c778,get<Word>(o,0x910)))return s.status;
 call(s,a,0x14c778,get<Word>(o,0x914));return s.status;
}
}
