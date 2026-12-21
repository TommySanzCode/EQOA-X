#include "draw.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_widget_draw {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){const auto x=reinterpret_cast<std::uintptr_t>(p);return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-x;}
Word sar(Word v,unsigned n){return(v>>n)|((v&0x80000000u)?~(0xffffffffu>>n):0u);}
Value sx(Word v){return(v&0x80000000u)?(0xffffffff00000000ull|v):v;}
bool known(Word e){return e==0x14d5bc||e==0x14d678||e==0x14fcfc||e==0x14fd98||e==0x1507ec;}
bool owned(State&s,const World&w,const Services&a){
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;
 const void*p[]={&s,&w,&a,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof a,w.count*sizeof(Region)};
 for(unsigned i=0;i<4;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];
  if(!span(r.data,r.bytes)||r.bytes>1048576||!r.address||(r.address&3)||r.address>=0x80000000u||r.bytes>0x80000000u-r.address)return false;
  for(unsigned k=0;k<4;++k)if(overlap(p[k],n[k],r.data,r.bytes))return false;
  for(std::size_t j=0;j<i;++j){const auto&q=w.regions[j];if(overlap(r.data,r.bytes,q.data,q.bytes)||(r.address<=q.address?q.address-r.address<r.bytes:r.address-q.address<q.bytes))return false;}
 }return true;
}
}
bool Engine::okay()const noexcept{return s_.status==Status::Ok;}
bool Engine::fail(Status v,Word at) noexcept{if(okay()){s_.status=v;s_.failed_at=at;}return false;}
template<class T>T Engine::get(Id at) noexcept{
 T value{};if(!okay())return value;
 if(at&(sizeof(T)-1)){fail(Status::UnmappedField,at);return value;}
 for(std::size_t i=0;i<w_.count;++i){const auto&r=w_.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&sizeof(T)<=r.bytes-(at-r.address)){std::memcpy(&value,r.data+at-r.address,sizeof(T));return value;}}
 fail(Status::UnmappedField,at);return value;
}
template<class T>bool Engine::put(Id at,T value) noexcept{
 if(!okay())return false;if(at&(sizeof(T)-1))return fail(Status::UnmappedField,at);
 for(std::size_t i=0;i<w_.count;++i){const auto&r=w_.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&sizeof(T)<=r.bytes-(at-r.address)){std::memcpy(r.data+at-r.address,&value,sizeof(T));return true;}}
 return fail(Status::UnmappedField,at);
}
bool Engine::external(Word entry,Id object,const Value*args,std::size_t n) noexcept{
 if(!okay())return false;if(known(entry)&&n==0)return execute(entry,object);
 if(!a_.invoke)return fail(Status::MissingService,entry);
 if(!a_.invoke(a_.user,*this,entry,object,args,n))return fail(Status::ServiceFailure,entry);
 if(!okay())return false;++s_.completed_services;return true;
}
bool Engine::callback(Id head,Id object,Word payload) noexcept{
 if(!okay())return false;if(!head)return true;if(!a_.callbacks)return fail(Status::MissingService,0x151524);
 if(!a_.callbacks(a_.user,*this,head,object,payload))return fail(Status::ServiceFailure,0x151524);
 if(!okay())return false;++s_.completed_services;return true;
}
bool Engine::context(Id object) noexcept{
 const Word height=get<Word>(0x502f14),bank=get<Word>(object+0x4ec);if(!okay())return false;
 if(bank>1)return fail(Status::UnsupportedBank,0x1507ec);
 const Word y=get<Word>(object+0x82c),field=get<Word>(0x502f28),odd=get<Word>(0x502f00);
 const Id packet=object+bank*0xa0+(field?0x640u:0x690u);
 const Word origin=((2048u-sar(height,1))<<4)-y+(odd?8u:0u);
 const Word bottom=get<Word>(object+0x83c);if(!okay()||!put<std::uint16_t>(packet+0x14,std::uint16_t(origin)))return false;
 const Word top=get<Word>(object+0x834);if(!okay()||!put<std::uint16_t>(object+bank*0x50+0x794,std::uint16_t(origin)))return false;
 auto scissor=get<Value>(packet+0x20);const auto x=get<std::uint16_t>(packet+0x10),activeY=get<std::uint16_t>(packet+0x14);
 const Word previousX=get<Word>(0x502f18),previousY=get<Word>(0x502f1c);if(!okay())return false;
 scissor=(scissor&0xf800f800ffffffffull)|(Value(sar(top+(odd<<3),4)&2047u)<<32)|(Value((sar(bottom+(odd<<3)+7,4)-1)&2047u)<<48);
 return put<Word>(object+0x85c,previousX)&&put<Word>(object+0x860,previousY)&&put<Word>(0x502f18,x)&&put<Word>(0x502f1c,activeY)&&put<Value>(packet+0x20,scissor);
}
bool Engine::core(Id object,bool alternate) noexcept{
 const Word dirty=get<Word>(object+0x98);if(!okay())return false;
 if(dirty){const Word klass=get<Word>(object+0x4c),method=get<Word>(klass+0xe0);if(!okay()||(method&&!external(method,object,nullptr,0)))return false;}
 const Id head=get<Word>(object+(alternate?0x574u:0x570u));if(!callback(head,object,alternate?3:2))return false;
 if(!alternate){const Word submit=get<Word>(object+0x5b4);if(!okay())return false;
  if(submit){const Word bank=get<Word>(object+0x4ec);if(!okay()||!external(0x171828,object+bank*0x200+0xd0,nullptr,0))return false;}
  const Word paint=get<Word>(object+0x5e8);if(!okay())return false;
  if(paint){const Value args[]={sx(get<Word>(object+0x5a0)),sx(get<Word>(object+0x5a4)),sx(get<Word>(object+0x5e4)),sx(get<Word>(object+0x5e0)),0};if(!okay()||!external(paint,object,args,5))return false;}
 }
 const Word bank=get<Word>(object+0x4ec),current=get<Word>(object+0x9c);return okay()&&put<Word>(object+0xa0,current)&&put<Word>(object+0x4ec,bank^1u);
}
bool Engine::composite(Id object,bool alternate) noexcept{
 if(!context(object))return false;Word slot=0x78;
 if(!alternate){const Word normal=get<Word>(object+0x868);if(!okay())return false;if(normal)slot=0x74;}
 const Word base=get<Word>(0x1c28b0+slot);if(!okay()||!external(base,object,nullptr,0))return false;
 if(!alternate){const Id head=get<Word>(object+0x620);if(!callback(head,object,0x18))return false;
  const Word visible=get<Word>(object+0x858);if(!okay()||(visible&&!external(0x150054,object,nullptr,0)))return false;
 }
 // Read both saved words before either store, preserving source reload order.
 const Word x=get<Word>(object+0x85c),y=get<Word>(object+0x860);if(!okay())return false;
 if(alternate)return put<Word>(0x502f18,x)&&put<Word>(0x502f1c,y);
 return put<Word>(0x502f1c,y)&&put<Word>(0x502f18,x);
}
bool Engine::execute(Word entry,Id object) noexcept{
 if(!okay())return false;if(!s_.busy)return fail(Status::InvalidOwnership,entry);if(s_.depth>=64)return fail(Status::TraversalLimit,entry);
 ++s_.depth;struct Guard{Word&depth;~Guard(){--depth;}}guard{s_.depth};
 switch(entry){case 0x1507ec:return context(object);case 0x14d5bc:return core(object,false);case 0x14d678:return core(object,true);case 0x14fcfc:return composite(object,false);case 0x14fd98:return composite(object,true);default:return fail(Status::UnknownEntry,entry);}
}
Status run(State&s,const World&w,const Services&a,Word entry,Id object) noexcept{
 if(!owned(s,w,a))return Status::InvalidOwnership;
 if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 if(!known(entry)){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 s.busy=true;Engine engine{s,w,a};engine.execute(entry,object);s.busy=false;return s.status;
}
}
