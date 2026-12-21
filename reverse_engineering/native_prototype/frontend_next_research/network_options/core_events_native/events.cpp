#include "events.hpp"
#include <cstring>
namespace eqoa::ntgui_core_events {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
bool owned(State&s,const World&w,const Services&a,Result&r){
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;
 const void*p[]={&s,&w,&a,&r,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof a,sizeof r,w.count*sizeof(Region)};
 for(unsigned i=0;i<5;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&q=w.regions[i];if(!span(q.data,q.bytes)||q.bytes>1048576||!q.address||(q.address&3)||q.address>=0x80000000u||q.bytes>0x80000000u-q.address)return false;
  for(unsigned k=0;k<5;++k)if(overlap(q.data,q.bytes,p[k],n[k]))return false;
  for(std::size_t j=0;j<i;++j){const auto&t=w.regions[j];if(overlap(q.data,q.bytes,t.data,t.bytes)||(q.address<=t.address?t.address-q.address<q.bytes:q.address-t.address<t.bytes))return false;}
 }return true;
}
Value sx(Word value){return value&0x80000000u?0xffffffff00000000ull|value:value;}
struct Work {
 State&s;const World&w;const Services&a;Id object,event;Value x,y;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Status status,Word at){if(okay()){s.status=status;s.failed_at=at;}return false;}
 std::uint8_t*field(Id at,std::size_t bytes){if(!okay())return nullptr;if((at&(bytes-1))||at>0x7fffffffu||bytes>0x80000000u-at){fail(Status::UnmappedField,at);return nullptr;}
  for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&bytes<=r.bytes-(at-r.address))return r.data+at-r.address;}fail(Status::UnmappedField,at);return nullptr;
 }
 template<class T>T read(Id at){T v=0;if(auto*p=field(at,sizeof v))std::memcpy(&v,p,sizeof v);return v;}
 template<class T>bool write(Id at,T v){if(auto*p=field(at,sizeof v)){std::memcpy(p,&v,sizeof v);return true;}return false;}
 bool invoke(Word entry,Value obj,const Value*args,std::size_t count,Value&result){if(!okay())return false;if(!entry||!a.invoke)return fail(Status::MissingService,entry);if(!a.invoke(a.user,entry,obj,args,count,result))return fail(Status::ServiceFailure,entry);if(!okay())return false;++s.completed_services;return true;}
 bool callback(Id head,const Word*payload,std::size_t count){if(!okay())return false;if(!a.callbacks)return fail(Status::MissingService,0x151524);if(!a.callbacks(a.user,head,object,payload,count))return fail(Status::ServiceFailure,0x151524);if(!okay())return false;++s.completed_services;return true;}
 bool lookup(Value&root){return invoke(0x14cfe4,object,nullptr,0,root);}
 bool cancel(Value root,Word offset){const Value timer=sx(read<Word>(object+offset));Value ignored=0;return okay()&&invoke(0x14efd0,root,&timer,1,ignored);}
 bool schedule(Value root,Word offset,Word function,Value&result){const Value args[]={read<Word>(object+offset),object,function};return okay()&&invoke(0x14ef48,root,args,3,result);}
 bool relative(){const Word px=read<Word>(event+0x14),localX=read<Word>(object+0x5a0),localY=read<Word>(object+0x5a4);if(!write<Word>(object+0x4f4,px-Word(x)-localX))return false;const Word py=read<Word>(event+0x18);return write<Word>(object+0x4f8,py-Word(y)-localY);}
 bool tail(){if(!relative())return false;const Word px=read<Word>(event+0x14);if(!write<Word>(object+0x4fc,px))return false;const Word py=read<Word>(event+0x18);return write<Word>(object+0x500,py);}
 Word button(Word type,Word first){return type==first?1:type==first+1?2:3;}
 bool coordinates(Id head,Word code,Word type,Word first,bool liveType){const Word px=read<Word>(event+0x14),py=read<Word>(event+0x18);if(liveType)type=read<std::uint16_t>(event);const Word payload[]={code,px,py,button(type,first)};return okay()&&callback(head,payload,4);}
 bool core(Value&result){const Word initial=read<std::uint16_t>(event);if(!write<Word>(object+0x4f0,initial))return false;const Word type=read<std::uint16_t>(event);if(!okay())return false;
  if(type==1){const Id head=read<Word>(object+0x594);if(!okay())return false;if(head){const Word px=read<Word>(event+0x14),py=read<Word>(event+0x18);const Word payload[]={6,px,py};if(!callback(head,payload,3))return false;}if(!relative())return false;result=1;return true;}
  if(type>=2&&type<=4){const Id head=read<Word>(object+0x598);if(!okay()||(head&&!coordinates(head,7,type,2,false))||!tail())return false;result=1;return true;}
  if(type>=5&&type<=7){Value root=0,timer=0;const Word firstTimer=read<Word>(object+0xc8);if(!okay())return false;if(firstTimer&&(!lookup(root)||!cancel(root,0xc8)))return false;
   const Word delay=read<Word>(object+0x600);if(!okay())return false;if(delay){if(!lookup(root)||!schedule(root,0x600,0x14ee3c,timer)||!write<Word>(object+0xc8,Word(timer)))return false;}
   const Word repeated=read<Word>(object+0x608);if(!okay())return false;if(repeated){const Word counter=read<Word>(object+0x564),divisor=read<Word>(object+0x60c);if(!okay())return false;if(!divisor)return fail(Status::OriginalDivideByZero,0x14e5b4);if(!write<Word>(object+0x564,counter%divisor+1u))return false;}
   const Word secondTimer=read<Word>(object+0x560);if(!okay())return false;if(secondTimer&&(!lookup(root)||!cancel(root,0x560)))return false;
   if(!lookup(root)||!schedule(root,0x608,0x14eed4,timer))return false;const Id head=read<Word>(object+0x588);if(!write<Word>(object+0x560,Word(timer)))return false;
   if((head&&!coordinates(head,8,type,5,true))||!tail())return false;result=1;return true;
  }
  if(type>=8&&type<=10){Value root=0;if(!lookup(root)||!cancel(root,0xc8)||!write<Word>(object+0xc8,0))return false;
   const Id head=read<Word>(object+0x58c);if(!okay()||(head&&!coordinates(head,10,type,8,true)))return false;
   const Word px=read<Word>(event+0x14),localX=read<Word>(object+0x5a0),localY=read<Word>(object+0x5a4),klass=read<Word>(object+0x4c);if(!write<Word>(object+0x4f4,px-Word(x)-localX))return false;
   const Word method=read<Word>(klass+0xd8),py=read<Word>(event+0x18);if(!write<Word>(object+0x4f8,py-Word(y)-localY))return false;
   const Value ey=sx(read<Word>(event+0x18)),ex=sx(read<Word>(event+0x14));const Value args[]={x,y,ex,ey};Value hit=0;if(!okay()||!invoke(method,object,args,4,hit))return false;
   if(hit){const Id click=read<Word>(object+0x59c);if(!okay())return false;if(click){const Word payload[]={12};if(!callback(click,payload,1))return false;}}result=1;return true;
  }
  if(type==11){const Id head=read<Word>(object+0x590);if(!okay())return false;if(head){const Word wheel=read<Word>(event+0x20),px=read<Word>(event+0x14),py=read<Word>(event+0x18);const Word payload[]={11,px,py,wheel};if(!callback(head,payload,4))return false;}result=1;return true;}
  result=0;return true;
 }
 bool buttonEvent(Value&result){const Word parent=read<Word>(0x1c42c4);if(!okay())return false;
  if(parent==0x14e434){if(!core(result))return false;}else {const Value args[]={event,x,y};if(!invoke(parent,object,args,3,result))return false;}
  const Word type=read<std::uint16_t>(event);if(!okay())return false;if(type<5||type>=11)return true;
  if(type<8){if(!write<Word>(object+0x920,1)||!write<Word>(object+0x91c,1))return false;}
  else if(!write<Word>(object+0x91c,0)||!write<Word>(object+0x920,1))return false;
  return write<Value>(object+0x940,0)&&write<Value>(object+0x928,0);
 }
};
}
Status run(State&s,const World&w,const Services&a,Word entry,Id object,Id event,Value x,Value y,Result&r) noexcept {
 if(!owned(s,w,a,r))return Status::InvalidOwnership;if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 if(entry!=0x14e434&&entry!=0x162960){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 s.busy=true;Work work{s,w,a,object,event,x,y};Value value=0;const bool success=entry==0x14e434?work.core(value):work.buttonEvent(value);if(success&&s.status==Status::Ok)r.value=value;s.busy=false;return s.status;
}
}
