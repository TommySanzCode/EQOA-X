#include "frame.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_pane_frame {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);}
bool known(Word e){return e==0x1669c8||e==0x166bac||e==0x167ba0||e==0x167bd8||e==0x167c1c||e==0x167c8c||e==0x167de0;}
bool owned(State&s,const Services&a,Object o){
 if(!o.id||o.id>=0x80000000u||o.bytes<0x5efc||o.bytes>1048576||o.bytes>0x80000000u-o.id)return false;
 const void*p[]={&s,&a,o.data};const std::size_t n[]={sizeof s,sizeof a,o.bytes};for(unsigned i=0;i<3;++i){if(!span(p[i],n[i]))return false;for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;}return true;
}
}
bool Engine::okay()const noexcept{return s_.status==Status::Ok;}
bool Engine::fail(Status status,Word at) noexcept{if(okay()){s_.status=status;s_.failed_at=at;}return false;}
template<class T>T Engine::get(Word at)const noexcept{T v;std::memcpy(&v,o_.data+at,sizeof v);return v;}
template<class T>void Engine::put(Word at,T v) noexcept{std::memcpy(o_.data+at,&v,sizeof v);}
bool Engine::bank(Word entry,Word&b) noexcept{b=get<Word>(0x4ec);return b<=1||fail(Status::UnsupportedBank,entry);}
bool Engine::external(Word entry,Id object) noexcept{
 if(!okay())return false;if(object==o_.id&&known(entry))return execute(entry);
 if(!entry||!a_.invoke)return fail(Status::MissingService,entry);if(!a_.invoke(a_.user,*this,entry,object))return fail(Status::ServiceFailure,entry);
 if(!okay())return false;++s_.completed_services;return true;
}
bool Engine::inherited(Word slot) noexcept{
 if(!a_.method)return fail(Status::MissingService,0x1c4208+slot);Word entry=0;
 if(!a_.method(a_.user,0x1c4208,slot,entry))return fail(Status::ServiceFailure,0x1c4208+slot);return okay()&&external(entry,o_.id);
}
bool Engine::draw() noexcept{
 if(!inherited(0x78))return false;
 const Word groups[][3]={{0x5ef8,0x910,0x8c0},{0x5ee8,0x1a90,0x740},{0x5eec,0x2910,0x740},{0x5ef0,0x3790,0x740},{0x5ef4,0x4610,0x740},{0x5ed4,0x5490,0x140},{0x5ed8,0x5710,0x140},{0x5edc,0x5990,0x140},{0x5ee0,0x5c10,0x140}};
 for(const auto&g:groups)if(get<Word>(g[0])){Word b;if(!bank(0x1669c8,b)||!external(0x171828,o_.id+g[1]+(b^1u)*g[2]))return false;}
 return true;
}
bool Engine::blend(Word entry) noexcept{
 Word b;if(!bank(entry,b))return false;
 const Value bit=Value(get<Word>(entry==0x167bd8||entry==0x167c1c?0x5dc:0x5ee4)&1u)<<6;
 if(entry==0x167bd8){const Word at=0x970+b*0x8c0;put<Value>(at,(get<Value>(at)&~Value(0x40))|bit);return true;}
 if(entry==0x167c1c){const Word offsets[]={0xb50,0x1030,0xcf0};for(auto off:offsets){const Word at=off+b*0x8c0;put<Value>(at,(get<Value>(at)&~Value(0x40))|bit);}return true;}
 if(entry==0x167c8c){const Word offsets[]={0x41e0,0x3f80,0x3d20,0x3360,0x3100,0x2ea0,0x24e0,0x2280,0x2020,0x1660,0x1400,0x11a0};for(auto off:offsets){const Word at=0x910+b*0x740+off;put<Value>(at,(get<Value>(at)&~Value(0x40))|bit);}return true;}
 const Word offsets[]={0x5320,0x50a0,0x4e20,0x4ba0};for(auto off:offsets){const Word at=0x910+b*0x140+off;put<Value>(at,(get<Value>(at)&~Value(0x40))|bit);}return true;
}
bool Engine::execute(Word entry) noexcept{
 if(!okay())return false;if(!s_.busy)return fail(Status::InvalidOwnership,entry);if(s_.depth>=32)return fail(Status::TraversalLimit,entry);++s_.depth;struct Guard{Word&d;~Guard(){--d;}}guard{s_.depth};
 switch(entry){case 0x1669c8:return draw();case 0x166bac:return inherited(0x80)&&external(0x167e6c,o_.id)&&external(0x169950,o_.id)&&execute(0x167ba0);case 0x167ba0:return execute(0x167bd8)&&execute(0x167c1c)&&execute(0x167c8c)&&execute(0x167de0);case 0x167bd8:case 0x167c1c:case 0x167c8c:case 0x167de0:return blend(entry);default:return fail(Status::UnknownEntry,entry);}
}
Status run(State&s,const Services&a,Word entry,Object o) noexcept{
 if(!owned(s,a,o))return Status::InvalidOwnership;if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 if(!known(entry)){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}s.busy=true;Engine engine{s,a,o};engine.execute(entry);s.busy=false;return s.status;
}
}
