#include "update.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_primitive_updates {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);}
bool known(Word e){return e==0x1565f4||e==0x1569e0||e==0x1569f4||e==0x156a58||e==0x1623b8||e==0x1629fc||e==0x162a50;}
bool button(Word e){return e==0x1623b8||e==0x1629fc||e==0x162a50;}
bool owned(State&s,const Services&a,Object o,Word entry){
 if(!o.id||o.id>=0x80000000u||o.bytes<(button(entry)?0xa30u:0x908u)||o.bytes>1048576||o.bytes>0x80000000u-o.id)return false;
 const void*p[]={&s,&a,o.data};const std::size_t n[]={sizeof s,sizeof a,o.bytes};for(unsigned i=0;i<3;++i){if(!span(p[i],n[i]))return false;for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;}return true;
}
std::int32_t integer(Word v){std::int32_t i;std::memcpy(&i,&v,4);return i;}
Value sx(Word v){return (v&0x80000000u)?(0xffffffff00000000ull|v):v;}
}
bool Engine::okay()const noexcept{return s_.status==Status::Ok;}
bool Engine::fail(Status status,Word at) noexcept{if(okay()){s_.status=status;s_.failed_at=at;}return false;}
template<class T>T Engine::get(std::size_t at)const noexcept{T v;std::memcpy(&v,o_.data+at,sizeof v);return v;}
template<class T>void Engine::put(std::size_t at,T v) noexcept{std::memcpy(o_.data+at,&v,sizeof v);}
bool Engine::bank(Word entry,Word&value) noexcept{value=get<Word>(0x4ec);return value<=1||fail(Status::UnsupportedBank,entry);}
bool Engine::external(Word entry,Id object,const Value*args,std::size_t count) noexcept{
 if(!okay())return false;if(known(entry)&&object==o_.id&&count==0)return execute(entry);
 if(!entry||!a_.invoke)return fail(Status::MissingService,entry);if(!a_.invoke(a_.user,*this,entry,object,args,count))return fail(Status::ServiceFailure,entry);
 if(!okay())return false;++s_.completed_services;return true;
}
bool Engine::inherited(Id klass,Word slot) noexcept{
 if(!a_.method)return fail(Status::MissingService,klass+slot);Word entry=0;if(!a_.method(a_.user,klass,slot,entry))return fail(Status::ServiceFailure,klass+slot);return okay()&&external(entry,o_.id,nullptr,0);
}
bool Engine::color() noexcept{
 Word b;if(!bank(0x1569f4,b))return false;const Word target=0x690+b*0x130;
 for(unsigned i=0;i<3;++i)put<std::uint8_t>(target+i,get<std::uint8_t>(0x8b0+i));
 const Word product=get<Word>(0x618)*get<std::uint8_t>(0x8b3);put<std::uint8_t>(target+3,std::uint8_t(integer(product)/255));return true;
}
bool Engine::geometry() noexcept{
 Word b;if(!bank(0x156a58,b))return false;const Word target=0x620+b*0x130;
 const Word bias=get<Word>(0x5d4),x=get<Word>(0x4dc)+get<Word>(0x5a0)+bias,y=get<Word>(0x4e0)+get<Word>(0x4d4)+bias;
 const Word right=x+get<Word>(0x5ac),bottom=y+get<Word>(0x4d8),margin=get<Word>(0x8d4),innerLeft=x+margin,innerRight=right-margin,innerTop=y+margin,innerBottom=bottom-margin;
 const Word values[][2]={{0x112,innerBottom},{0xc2,y},{0xd2,innerTop},{0xe0,right},{0xf0,innerRight},{0x100,x},{0x102,bottom},{0x110,innerLeft},{0x80,x},{0x82,bottom},{0x90,innerLeft},{0x92,innerBottom},{0xa0,x},{0xa2,y},{0xb0,innerLeft},{0xb2,innerTop},{0xc0,right},{0xd0,innerRight},{0xe2,bottom},{0xf2,innerBottom}};
 for(const auto&v:values)put<std::uint16_t>(target+v[0],std::uint16_t(v[1]));return true;
}
bool Engine::children(bool position) noexcept{
 for(unsigned i=0;i<2;++i){const Word child=get<Word>(0x910+i*4);Word x,y;
  if(position){const Word bias=get<Word>(0x5d4);x=get<Word>(0x5a0)+bias;y=get<Word>(0x5a4)+bias;}else{x=get<Word>(0x5ac);y=get<Word>(0x5b0);}
  const Value args[]={sx(x),sx(y)};if(!external(position?0x14cba8:0x14cc54,child,args,2))return false;
 }return true;
}
bool Engine::execute(Word entry) noexcept{
 if(!okay())return false;if(!s_.busy)return fail(Status::InvalidOwnership,entry);if(s_.depth>=32)return fail(Status::TraversalLimit,entry);if(o_.bytes<(button(entry)?0xa30u:0x908u))return fail(Status::InvalidOwnership,entry);
 ++s_.depth;struct Guard{Word&depth;~Guard(){--depth;}}guard{s_.depth};
 switch(entry){case 0x1565f4:return inherited(0x1c28b0,0x80)&&execute(0x1569e0)&&execute(0x156a58);case 0x1569e0:case 0x1569f4:return color();case 0x156a58:return geometry();case 0x1623b8:return inherited(0x1c4208,0x80)&&execute(0x1629fc)&&execute(0x162a50);case 0x1629fc:return children(true);case 0x162a50:return children(false);default:return fail(Status::UnknownEntry,entry);}
}
Status run(State&s,const Services&a,Word entry,Object o) noexcept{
 if(!owned(s,a,o,entry))return Status::InvalidOwnership;
 if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 if(!known(entry)){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 s.busy=true;Engine engine{s,a,o};engine.execute(entry);s.busy=false;return s.status;
}
}
