#include "update.hpp"
#include <cstring>
namespace eqoa::ntgui_widget_updates {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
bool known(Word e){switch(e){case 0x14d6f0:case 0x14de58:case 0x14dea4:case 0x14decc:case 0x14df1c:case 0x14e008:case 0x14e038:case 0x14e0e4:case 0x14e15c:case 0x14fddc:case 0x150634:case 0x15065c:case 0x1506bc:return true;default:return false;}}
bool context(Word e){return e==0x14fddc||e==0x150634||e==0x15065c||e==0x1506bc;}
bool owned(State&s,const Services&a,Object o,Display&d,Word entry){
 const void*p[]={&s,&a,o.data,&d};const std::size_t n[]={sizeof s,sizeof a,o.bytes,sizeof d};
 if(!o.id||o.bytes<(context(entry)?0x870u:0x620u)||o.bytes>65536)return false;
 for(unsigned i=0;i<4;++i){if(!span(p[i],n[i]))return false;for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;}return true;
}
std::int32_t integer(Word v){std::int32_t i;std::memcpy(&i,&v,4);return i;}
Word sar(Word v,unsigned n){return(v>>n)|((v&0x80000000u)?~(0xffffffffu>>n):0u);}
struct Work {
 State&s;const Services&a;Object o;Display&d;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Status v,Word entry){if(okay()){s.status=v;s.failed_at=entry;}return false;}
 template<class T>T get(std::size_t at){T v;std::memcpy(&v,o.data+at,sizeof v);return v;}
 template<class T>void put(std::size_t at,T v){std::memcpy(o.data+at,&v,sizeof v);}
 bool bank(Word entry,Word&b){b=get<Word>(0x4ec);return b<=1||fail(Status::UnsupportedBank,entry);}
 bool invoke(Word entry,Id object,const Word*args,std::size_t count){if(!a.invoke)return fail(Status::MissingService,entry);if(!a.invoke(a.user,entry,object,args,count))return fail(Status::ServiceFailure,entry);if(!okay())return false;++s.completed_services;return true;}
 void color(Word source,Word target){
  for(unsigned i=0;i<3;++i)put<std::uint8_t>(target+i,get<std::uint8_t>(source+i));
  const Word product=get<Word>(0x618)*get<std::uint8_t>(source+3);put<std::uint8_t>(target+3,std::uint8_t(integer(product)/255));
 }
 bool colors(Word entry){Word b;if(!bank(entry,b))return false;const Word offset=b*0x200;
  if(entry==0x14decc)color(0x5d0,offset+0x140);else for(unsigned i=0;i<4;++i)color(0x5c0+i*4,offset+0x240+i*0x20);return true;
 }
 bool geometry(Word entry){Word b;if(!bank(entry,b))return false;const Word offset=b*0x200;
  const Word x=get<Word>(0x4dc)+get<Word>(0x5a0),y=get<Word>(0x4e0)+get<Word>(0x4d4),bias=get<Word>(0x5d4),width=get<Word>(0x5ac),height=get<Word>(0x4d8);
  if(entry==0x14e038){const Word right=x+width+bias*2,bottom=y+height+bias*2;const Word values[][2]={{0x1e2,bottom-bias},{0x192,y},{0x1a2,y+bias},{0x1b0,right},{0x1c0,right-bias},{0x1d0,x},{0x1d2,bottom},{0x1e0,x+bias},{0x150,x},{0x152,bottom},{0x160,x+bias},{0x162,bottom-bias},{0x170,x},{0x172,y},{0x180,x+bias},{0x182,y+bias},{0x190,right},{0x1a0,right-bias},{0x1b2,bottom},{0x1c2,bottom-bias}};for(const auto&v:values)put<std::uint16_t>(offset+v[0],std::uint16_t(v[1]));}
  else {const Word left=x+bias,top=y+bias,right=x+bias+width,bottom=y+bias+height;const Word values[][2]={{0x2b2,bottom},{0x272,top},{0x290,left},{0x2b0,right},{0x250,left},{0x252,top},{0x270,right},{0x292,bottom}};for(const auto&v:values)put<std::uint16_t>(offset+v[0],std::uint16_t(v[1]));}return true;
 }
 bool position(){if(!get<Word>(8))return true;const Id target=get<Word>(0);const Word args[]={get<Word>(0x5a0)+0x280u,get<Word>(0x5a4)+0x280u};return invoke(0x14cba8,target,args,2);}
 bool flags(){Word b;if(!bank(0x14de58,b))return false;const auto bits=std::uint64_t(get<Word>(0x5dc)&1u)<<6;const Word offset=b*0x200;put<std::uint64_t>(offset+0x130,(get<std::uint64_t>(offset+0x130)&~std::uint64_t(64))|bits);put<std::uint64_t>(offset+0x230,(get<std::uint64_t>(offset+0x230)&~std::uint64_t(64))|bits);return true;}
 bool origin(){Word b;if(!bank(0x15065c,b))return false;const Word offset=b*0xa0;const auto x=get<std::uint16_t>(0x828),y=get<std::uint16_t>(0x82c);const Word width=d.width,height=d.height;
  put<std::uint16_t>(offset+0x650,std::uint16_t(((2048u-sar(width,1))<<4)-x));put<std::uint16_t>(offset+0x654,std::uint16_t(((2048u-sar(height,1))<<4)-y));put<std::uint64_t>(offset+0x6a0,get<std::uint64_t>(offset+0x650));return true;
 }
 bool scissor(){Word b;if(!bank(0x1506bc,b))return false;const Word offset=b*0xa0;const Word visible=get<Word>(0x858);auto v=get<std::uint64_t>(offset+0x660)&0xf800f800f800f800ull;
  if(visible){const auto left=get<Word>(0x830),right=get<Word>(0x838),top=get<Word>(0x834),bottom=get<Word>(0x83c);v|=std::uint64_t(sar(left,4)&2047u)|std::uint64_t((sar(right,4)-1)&2047u)<<16|std::uint64_t(sar(top+7,4)&2047u)<<32|std::uint64_t((sar(bottom+15,4)-1)&2047u)<<48;}
  put<std::uint64_t>(offset+0x660,v);put<std::uint64_t>(offset+0x6b0,get<std::uint64_t>(offset+0x660));return true;
 }
 bool run(Word e){switch(e){
  case 0x14d6f0:put<Word>(0x98,get<Word>(0x98)-1);return run(0x14dea4)&&run(0x14e008)&&flags();
  case 0x14de58:return flags();case 0x14decc:case 0x14df1c:return colors(e);case 0x14dea4:return colors(0x14decc)&&colors(0x14df1c);
  case 0x14e038:case 0x14e0e4:return geometry(e);case 0x14e15c:return position();case 0x14e008:return geometry(0x14e038)&&geometry(0x14e0e4)&&position();
  case 0x15065c:return origin();case 0x1506bc:return scissor();case 0x150634:return origin()&&scissor();
  case 0x14fddc:{if(!a.method)return fail(Status::MissingService,0x14fddc);Word target=0;if(!a.method(a.user,0x1c28b0,0x80,target))return fail(Status::ServiceFailure,0x14fddc);if(!okay())return false;if(!target)return fail(Status::MissingService,0);if(target==0x14d6f0){if(!run(target))return false;}else if(!invoke(target,o.id,nullptr,0))return false;return run(0x150634);}
  default:return fail(Status::UnknownEntry,e);
 }};
};
}
Status run(State&s,const Services&a,Word entry,Object o,Display&d) noexcept {
 if(!owned(s,a,o,d,entry))return Status::InvalidOwnership;if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 if(!known(entry)){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 s.busy=true;Work w{s,a,o,d};w.run(entry);s.busy=false;return s.status;
}
}
